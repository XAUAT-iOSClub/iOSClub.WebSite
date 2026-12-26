#!/usr/bin/env python3
"""社团数据定时备份：数据库 + 财务文件 -> 腾讯云 COS（或其他 S3 兼容存储）。

用法：
  iosclub-backup loop        常驻运行，每天到点备份（容器默认命令）
  iosclub-backup run         立即备份一次
  iosclub-backup test-email  发送一封测试邮件，检查通知配置
"""

import fcntl
import hashlib
import json
import os
import re
import smtplib
import sqlite3
import ssl
import subprocess
import sys
import time
import traceback
from contextlib import closing
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

WORK_DIR = Path(os.environ.get("BACKUP_DIR", "/backup"))
LAST_SUCCESS = WORK_DIR / "last-success"
LOCAL_COPIES = 3
ATTEMPTS = 3
RETRY_SECONDS = 600
DATA_DIR = Path("/app/data")
CA_BUNDLE = "/etc/ssl/certs/ca-certificates.crt"


class ConfigError(Exception):
    """配置缺失或无效，重试没有意义。"""


def env(name, default=""):
    return os.environ.get(name, "").strip() or default


def log(message):
    print(f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} {message}", file=sys.stderr)


# ── 数据库 ────────────────────────────────────────────────


def pg_environment(connection):
    """把 .NET（Npgsql）连接字符串转换成 pg_dump 使用的 PG* 环境变量。"""
    pattern = re.compile(
        r"""\s*([^=;]+?)\s*=\s*(?:"((?:""|[^"])*)"|'((?:''|[^'])*)'|([^;]*))\s*(?:;|$)"""
    )
    connection = connection.strip().rstrip(";")
    settings, position = {}, 0
    while position < len(connection):
        match = pattern.match(connection, position)
        if not match:
            raise ConfigError("SQL 连接字符串格式无效")
        key, double, single, plain = match.groups()
        if double is not None:
            value = double.replace('""', '"')
        elif single is not None:
            value = single.replace("''", "'")
        else:
            value = plain.strip()
        settings[key.lower().replace(" ", "")] = value
        position = match.end()

    names = {
        "host": "PGHOST", "server": "PGHOST", "port": "PGPORT",
        "database": "PGDATABASE", "db": "PGDATABASE",
        "username": "PGUSER", "userid": "PGUSER", "uid": "PGUSER",
        "password": "PGPASSWORD", "psw": "PGPASSWORD", "pwd": "PGPASSWORD",
    }
    result = {names[key]: value for key, value in settings.items() if key in names}
    if not result.get("PGHOST"):
        raise ConfigError("SQL 连接字符串缺少 Host")

    ssl_mode = settings.get("sslmode", "").lower().replace("-", "")
    if ssl_mode:
        ssl_mode = {"verifyca": "verify-ca", "verifyfull": "verify-full"}.get(ssl_mode, ssl_mode)
        result["PGSSLMODE"] = ssl_mode
        if ssl_mode.startswith("verify-"):
            result["PGSSLROOTCERT"] = CA_BUNDLE
    result["PGCONNECT_TIMEOUT"] = "15"
    return result


def run_command(command, extra_env=None):
    process = subprocess.run(
        command, env={**os.environ, **(extra_env or {})},
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace",
        timeout=7200,
    )
    if process.returncode:
        raise RuntimeError(f"{command[0]} 失败（退出码 {process.returncode}）：{process.stderr.strip()[-1500:]}")


def dump_postgres(connection, target):
    run_command(
        ["pg_dump", "--format=custom", "--no-owner", "--no-acl", "--no-password",
         "--lock-wait-timeout=10min", f"--file={target}"],
        pg_environment(connection),
    )
    run_command(["pg_restore", "--list", str(target)])


def dump_sqlite(source, target):
    # 不能直接复制 Data.db：WAL 模式下最新数据在 Data.db-wal 里。
    if not Path(source).is_file():
        raise ConfigError(f"未设置 SQL，且找不到 SQLite 数据库 {source}")
    with closing(sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=30)) as live, \
            closing(sqlite3.connect(target)) as copy:
        live.backup(copy)
        # 备份文件改回单文件模式，下载后可以直接打开。
        copy.execute("PRAGMA journal_mode=DELETE")
        if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("SQLite 备份完整性校验失败")
        if not copy.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0]:
            raise RuntimeError("SQLite 备份中没有任何表")


def dump_database():
    """生成并校验数据库备份，返回本地文件和格式名。"""
    connection = env("SQL")
    suffix, kind = ("dump", "pg_dump-custom") if connection else ("db", "sqlite")
    folder = WORK_DIR / "db"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"iosclub_{datetime.now(timezone.utc):%Y-%m-%dT%H%M%SZ}.{suffix}"
    partial = folder / "partial"
    partial.unlink(missing_ok=True)
    try:
        if connection:
            dump_postgres(connection, partial)
        else:
            dump_sqlite(env("SQLITE_DB_PATH", "/app/data/Data.db"), partial)
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)

    # 文件名以 UTC 时间开头，按名称排序就是按时间排序。
    for old in sorted(folder.glob("iosclub_*"), key=lambda path: path.name)[:-LOCAL_COPIES]:
        old.unlink()
    return target, kind


# ── 对象存储 ──────────────────────────────────────────────


class Storage:
    def __init__(self):
        import boto3
        from botocore.config import Config

        required = {name: env(name) for name in (
            "BACKUP_S3_ENDPOINT", "BACKUP_S3_REGION", "BACKUP_S3_BUCKET",
            "BACKUP_S3_WRITE_ACCESS_KEY_ID", "BACKUP_S3_WRITE_SECRET_ACCESS_KEY")}
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise ConfigError("缺少配置：" + "、".join(missing))

        prefix = env("BACKUP_S3_PREFIX", "backups").strip("/")
        self.prefix = f"{prefix}/" if prefix else ""
        self.bucket = required["BACKUP_S3_BUCKET"]
        path_style = env("BACKUP_S3_FORCE_PATH_STYLE", "false").lower() == "true"
        self.client = boto3.client(
            "s3",
            endpoint_url=required["BACKUP_S3_ENDPOINT"],
            region_name=required["BACKUP_S3_REGION"],
            aws_access_key_id=required["BACKUP_S3_WRITE_ACCESS_KEY_ID"],
            aws_secret_access_key=required["BACKUP_S3_WRITE_SECRET_ACCESS_KEY"],
            config=Config(
                signature_version="s3v4",
                # COS 新建的存储桶只接受 <桶名>.cos.<地域> 形式的域名。
                s3={"addressing_style": "path" if path_style else "virtual"},
                # 新版 SDK 默认附加的 CRC 校验并非所有 S3 兼容服务都支持。
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
                retries={"max_attempts": 5, "mode": "standard"},
            ),
        )

    def upload(self, path, key):
        self.client.upload_file(str(path), self.bucket, key)
        remote = self.client.head_object(Bucket=self.bucket, Key=key)["ContentLength"]
        if remote != path.stat().st_size:
            raise RuntimeError(f"上传后大小不一致：{key}")

    def list(self, prefix):
        """返回 {对象键: (大小, 修改时间戳)}。"""
        pages = self.client.get_paginator("list_objects").paginate(Bucket=self.bucket, Prefix=prefix)
        return {item["Key"]: (item["Size"], item["LastModified"].timestamp())
                for page in pages for item in page.get("Contents", [])}


def backup_finance_files(storage):
    """增量上传财务文件。只新增和更新，从不删除云端文件。"""
    root = Path(env("FINANCE_DIR", "/app/data/finance"))
    if not root.is_dir():
        # 新网站还没上传过文件时目录不存在；目录不在共享卷里则说明配置有误，不能当作成功。
        if DATA_DIR not in root.parents or not DATA_DIR.is_dir():
            raise RuntimeError(f"备份容器里看不到财务文件目录 {root}")
        log(f"没有财务文件目录 {root}，跳过")
        return
    prefix = f"{storage.prefix}finance/"
    remote = storage.list(prefix)
    uploaded = total = 0
    failed = []  # 单个文件读不出来时继续处理其余文件；存储服务的错误会直接中止

    for folder, _, names in os.walk(root, onerror=lambda error: failed.append(str(error))):
        for name in names:
            path = Path(folder, name)
            key = prefix + path.relative_to(root).as_posix()
            try:
                stat = path.stat()
                total += 1
                size, modified = remote.get(key, (None, 0))
                if size == stat.st_size and modified >= stat.st_mtime:
                    continue
                storage.upload(path, key)
                uploaded += 1
            except FileNotFoundError:
                continue  # 备份期间被用户删除
            except (OSError, RuntimeError) as error:
                failed.append(str(error))
    log(f"财务文件：共 {total} 个，本次上传 {uploaded} 个")
    if failed:
        raise RuntimeError(f"{len(failed)} 个文件没有备份：" + "；".join(failed[:5]))


def backup_database(storage, files_ok):
    target, kind = dump_database()
    size = target.stat().st_size
    with target.open("rb") as stream:
        sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    now = datetime.now(timezone.utc)
    key = f"{storage.prefix}db/{now:%Y/%m/%d}/{target.name}"
    storage.upload(target, key)
    # 上传并核对成功后才更新 latest.json，网站据此显示时间和提供下载。
    storage.client.put_object(
        Bucket=storage.bucket, Key=f"{storage.prefix}latest.json", ContentType="application/json",
        Body=json.dumps({
            "status": "success", "createdAt": f"{now:%Y-%m-%dT%H:%M:%SZ}", "objectKey": key,
            "sizeBytes": size, "sha256": sha256, "format": kind, "fileName": target.name,
            "financeFilesOk": files_ok,
        }).encode(),
    )
    log(f"数据库备份完成：{key}（{size} 字节）")


# ── 调度与通知 ────────────────────────────────────────────


def run_once():
    """备份一次。财务文件出错不影响数据库备份，反之亦然；任一失败都算失败。"""
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    with open(WORK_DIR / "lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("已有备份正在运行") from None
        started = time.time()
        storage = Storage()
        errors = []
        try:
            backup_finance_files(storage)
        except Exception as error:
            traceback.print_exc()
            errors.append(f"财务文件备份失败：{error}")
        try:
            backup_database(storage, files_ok=not errors)
        except ConfigError:
            raise
        except Exception as error:
            traceback.print_exc()
            errors.append(f"数据库备份失败：{error}")
        if errors:
            raise RuntimeError("\n".join(errors))
        LAST_SUCCESS.write_text(str(int(started)))
        log("备份成功")


def send_email(subject, body):
    # 变量名与登录方式沿用 WebAPI 的 EmailService（以发件地址作为登录名）。
    recipients = [item.strip() for item in env("BACKUP_ALERT_EMAIL").split(",") if item.strip()]
    host, sender, password = env("SMTP"), env("EMAIL_FROM"), env("EMAIL_PASSWORD")
    if not (recipients and host and sender and password):
        raise ConfigError("邮件通知未配置：需要 BACKUP_ALERT_EMAIL、SMTP、EMAIL_FROM、EMAIL_PASSWORD")
    message = EmailMessage()
    message["Subject"], message["From"], message["To"] = subject, sender, ", ".join(recipients)
    message.set_content(body)
    port = int(env("EMAIL_POST", "587"))
    context = ssl.create_default_context()
    if port == 465:
        connection = smtplib.SMTP_SSL(host, port, timeout=30, context=context)
    else:
        connection = smtplib.SMTP(host, port, timeout=30)
    with connection as client:
        if port != 465:
            client.starttls(context=context)
        client.login(sender, password)
        client.send_message(message)


def notify_failure(error):
    try:
        send_email(
            "[iOS Club] 数据备份失败",
            f"社团数据备份失败，今天的数据没有完整备份。\n\n{error}\n\n"
            "查看日志：docker logs --tail 100 iosclub-backup\n"
            "修复后立即重试：docker exec iosclub-backup iosclub-backup run\n",
        )
        log("已发送失败通知邮件")
    except Exception as mail_error:
        log(f"失败通知邮件没有发出：{mail_error}")


def last_scheduled(now, clock):
    """返回不晚于 now 的最近一次计划时间。"""
    planned = now.replace(hour=clock[0], minute=clock[1], second=0, microsecond=0)
    return planned if planned <= now else planned - timedelta(days=1)


def parse_clock(value):
    match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", value)
    if not match:
        raise ConfigError(f"BACKUP_TIME 格式应为 HH:MM，当前是 {value}")
    return int(match[1]), int(match[2])


def last_success_time():
    try:
        return float(LAST_SUCCESS.read_text())
    except (FileNotFoundError, ValueError):
        return 0.0


def attempt_with_retries():
    for attempt in range(1, ATTEMPTS + 1):
        try:
            run_once()
            return
        except Exception as error:
            log(f"第 {attempt}/{ATTEMPTS} 次备份失败：{error}")
            if attempt == ATTEMPTS or isinstance(error, ConfigError):
                notify_failure(error)
                return
        time.sleep(RETRY_SECONDS)


def loop():
    zone = ZoneInfo(env("TZ", "Asia/Shanghai"))
    try:
        clock = parse_clock(env("BACKUP_TIME", "03:30"))
    except ConfigError as error:
        log(f"{error}，改用 03:30")
        clock = (3, 30)
    log(f"备份服务已启动，每天 {clock[0]:02}:{clock[1]:02}（{zone.key}）执行")
    handled = None  # 已经处理过的计划时间，失败后等到下一天，不反复发邮件
    while True:
        planned = last_scheduled(datetime.now(zone), clock)
        # 首次启动或错过计划时间（关机、重新部署）时会立即补一次。
        if planned != handled and last_success_time() < planned.timestamp():
            attempt_with_retries()
        handled = planned
        time.sleep(30)


def main():
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    try:
        if command == "loop":
            loop()
        elif command == "run":
            run_once()
        elif command == "test-email":
            send_email("[iOS Club] 备份通知测试", "收到这封邮件，说明备份失败通知可以正常送达。\n")
            log("测试邮件已发送")
        else:
            raise SystemExit(__doc__)
    except KeyboardInterrupt:
        pass
    except Exception as error:
        log(f"失败：{error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
