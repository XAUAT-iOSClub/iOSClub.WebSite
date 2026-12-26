#!/usr/bin/env bash
set -euo pipefail

CONTAINER_NAME="iosclub-webapi"
SERVICE_NAME="app"
DEFAULT_IMAGE="ghcr.io/${GITHUB_REPOSITORY:-xauat-iosclub/iosclub.website}-backend:latest"
IMAGE="${IMAGE:-${1:-$DEFAULT_IMAGE}}"
OCR_IMAGE="${OCR_IMAGE:-${2:-ghcr.io/xauat-iosclub/finance-ocr-aot:latest}}"
BACKUP_IMAGE="${BACKUP_IMAGE:-${3:-ghcr.io/xauat-iosclub/iosclub-backup:latest}}"
REGISTRY_HOST="${IMAGE%%/*}"
APP_PORT="${APP_PORT:-8080}"
READY_TIMEOUT="${READY_TIMEOUT:-60}"
COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-iosclub-webapi}"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

export IMAGE OCR_IMAGE BACKUP_IMAGE APP_PORT COMPOSE_PROJECT_NAME
command -v docker >/dev/null 2>&1 || { echo "错误：未找到 docker。" >&2; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "错误：需要 docker compose v2。" >&2; exit 1; }
[[ "$APP_PORT" =~ ^[0-9]+$ ]] && (( APP_PORT >= 1 && APP_PORT <= 65535 )) || {
  echo "错误：APP_PORT 必须是 1 到 65535 之间的端口号。" >&2; exit 1;
}
[[ -f .env ]] || { echo "错误：请先在 deploy 目录创建 .env。" >&2; exit 1; }

COMPOSE=(docker compose -f docker-compose.production.yml)

# 财务文件只有放在 app-data 卷（/app/data）里才能跨部署保留，并被备份容器读取。
FINANCE_ROOT="$("${COMPOSE[@]}" config | sed -n 's/^ *Finance__StorageRoot: *//p' | tr -d "\"'" | head -n 1)"
if [[ "$FINANCE_ROOT" != /app/data/?* || "$FINANCE_ROOT" == *..* ]]; then
  echo "错误：.env 中的 Finance__StorageRoot 必须在 /app/data/ 下，当前是 ${FINANCE_ROOT}。建议删除该项，使用默认值 /app/data/finance。" >&2
  exit 1
fi

# 旧版本默认把财务文件写在容器内的 /app/App_Data/finance，删除容器就会丢失。
# 替换旧容器前先复制到宿主机的 finance-rescue-<时间>，新容器启动后导入数据卷，
# 成功后改名为 finance-rescue-<时间>-imported。中途失败时重新运行本脚本会继续导入。
copy_finance_files() { # <容器内目录> <宿主机目录>；返回 2 表示容器内没有该目录
  local message
  message="$(docker cp "$CONTAINER_NAME:$1/." "$2" 2>&1 >/dev/null)" && return 0
  # 不同版本的 docker 对“路径不存在”的提示不同
  grep -qiE 'could not find|no such file|no such container:path' <<<"$message" && return 2
  echo "$message" >&2
  return 1
}

rescue_finance_files() {
  local root target status=0
  docker container inspect "$CONTAINER_NAME" >/dev/null 2>&1 || return 0
  root="$(docker container inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$CONTAINER_NAME" |
    sed -n 's/^Finance__StorageRoot=//p')"
  root="${root:-App_Data/finance}"
  [[ "$root" == /* ]] || root="/app/$root"
  # 已经在本项目的数据卷里，不需要迁移
  if (( ! TAKING_OVER )) && [[ "$root" == /app/data/* ]]; then return 0; fi

  target="$SCRIPT_DIR/finance-rescue-$(date +%Y%m%d-%H%M%S)"
  (umask 077; mkdir "$target")
  copy_finance_files "$root" "$target" || status=$?
  if (( status == 0 )) && [[ -n "$(find "$target" -type f -print -quit)" ]]; then
    # 停止旧容器后再复制一遍，避免漏掉复制期间上传的文件
    docker stop "$CONTAINER_NAME" >/dev/null
    copy_finance_files "$root" "$target" || status=1
    if (( status == 0 )); then
      echo "==> 已把旧容器内的财务文件复制到 $target"
      echo "    如果部署中断，重新运行本脚本会继续导入"
      return 0
    fi
    docker start "$CONTAINER_NAME" >/dev/null
  fi
  rm -rf "$target"
  if (( status == 1 )); then
    echo "错误：无法复制旧容器里的财务文件，已停止部署，旧容器仍在运行。" >&2
    exit 1
  fi
}

import_finance_files() {
  local source
  for source in "$SCRIPT_DIR"/finance-rescue-*[0-9]; do
    [[ -d "$source" ]] || continue
    if docker exec "$CONTAINER_NAME" mkdir -p "$FINANCE_ROOT" &&
       docker cp "$source/." "$CONTAINER_NAME:$FINANCE_ROOT" >/dev/null &&
       docker exec -u 0 "$CONTAINER_NAME" chown -R 1654:1654 "$FINANCE_ROOT"; then
      mv "$source" "$source-imported"
      echo "==> 财务文件已导入 ${FINANCE_ROOT}。确认网站能打开旧发票后，可删除 $source-imported"
    else
      echo "错误：财务文件没有导入，原文件保留在 ${source}。解决问题后重新运行本脚本。" >&2
      exit 1
    fi
  done
}

TAKING_OVER=0
if docker container inspect "$CONTAINER_NAME" >/dev/null 2>&1; then
  owner="$(docker container inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$CONTAINER_NAME" 2>/dev/null || true)"
  [[ "$owner" == "<no value>" ]] && owner=""
  if [[ -z "$owner" ]]; then
    if [[ "${TAKE_OVER:-0}" == "1" ]]; then
      TAKING_OVER=1
    else
      echo "错误：$CONTAINER_NAME 是非 Compose 容器。确认可删除后运行 TAKE_OVER=1 $0。" >&2
      exit 1
    fi
  elif [[ "$owner" != "$COMPOSE_PROJECT_NAME" ]]; then
    echo "错误：$CONTAINER_NAME 属于 Compose project '$owner'，请设置 COMPOSE_PROJECT_NAME=$owner 或先迁移容器。" >&2
    exit 1
  fi
fi

if [[ -n "${PULL_TOKEN:-}" ]]; then
  : "${PULL_USERNAME:?设置 PULL_TOKEN 时还必须设置 PULL_USERNAME}"
  trap 'docker logout "$REGISTRY_HOST" >/dev/null 2>&1 || true' EXIT
  printf '%s' "$PULL_TOKEN" | docker login "$REGISTRY_HOST" --username "$PULL_USERNAME" --password-stdin
fi

previous_image="$(docker container inspect -f '{{.Config.Image}}' "$CONTAINER_NAME" 2>/dev/null || true)"
previous_ocr_container="$("${COMPOSE[@]}" ps -aq finance-ocr)"
previous_ocr_image=""
if [[ -n "$previous_ocr_container" ]]; then
  previous_ocr_image="$(docker container inspect -f '{{.Config.Image}}' "$previous_ocr_container")"
fi
echo "==> 拉取 WebAPI 镜像 $IMAGE 和 OCR 镜像 $OCR_IMAGE"
"${COMPOSE[@]}" pull "$SERVICE_NAME" finance-ocr
echo "==> 启动 OCR 并等待健康检查"
"${COMPOSE[@]}" up -d --no-build --wait --wait-timeout "$READY_TIMEOUT" finance-ocr
rescue_finance_files
if (( TAKING_OVER )); then docker rm -f "$CONTAINER_NAME" >/dev/null; fi
echo "==> 启动服务"
"${COMPOSE[@]}" up -d --no-build --remove-orphans "$SERVICE_NAME"

echo "==> 等待应用启动（最多 ${READY_TIMEOUT}s）"
deadline=$((SECONDS + READY_TIMEOUT))
ready=0
while (( SECONDS < deadline )); do
  running="$(docker container inspect -f '{{.State.Running}}' "$CONTAINER_NAME" 2>/dev/null || echo false)"
  if [[ "$running" != "true" ]]; then
    echo "错误：容器已退出。最近日志：" >&2
    docker logs --tail 60 "$CONTAINER_NAME" >&2 || true
    exit 1
  fi
  logs="$(docker logs "$CONTAINER_NAME" 2>&1 || true)"
  if [[ "$logs" == *"Now listening on"* || "$logs" == *"Application started"* ]]; then ready=1; break; fi
  sleep 1
done
if (( ! ready )); then
  echo "错误：${READY_TIMEOUT}s 内没有等到服务启动。" >&2
  docker logs --tail 60 "$CONTAINER_NAME" >&2 || true
  exit 1
fi

import_finance_files

# 备份容器出问题不影响网站，只给出警告。
echo "==> 启动备份服务"
if "${COMPOSE[@]}" pull backup &&
   "${COMPOSE[@]}" up -d --no-build backup; then
  echo "    查看备份日志：docker logs iosclub-backup"
else
  echo "警告：备份服务没有启动，数据目前没有自动备份。" >&2
fi

docker image prune --force >/dev/null
echo "==> 部署完成：${IMAGE}（宿主机端口 ${APP_PORT}），OCR：$OCR_IMAGE"
echo "    日志：docker logs -f $CONTAINER_NAME"
if [[ -n "$previous_image" && -n "$previous_ocr_image" ]] &&
   [[ "$previous_image" != "$IMAGE" || "$previous_ocr_image" != "$OCR_IMAGE" ]]; then
  echo "    回滚：$0 $previous_image $previous_ocr_image"
fi
