# iOS Club 社团官网后端

## 项目简介

本项目是西安建筑科技大学iOS Club社团官网的后端部分，采用ASP.NET WebAPI构建，提供了完整的数据管理和API服务。

## 技术栈

- ASP.NET WebAPI
- Entity Framework Core
- CQRS设计模式
- PostgreSQL (推荐，需安装中文插件，用于主要业务数据)
- SQLite (用于日志存储)
- JWT认证
- FluentValidation (数据验证)

## 项目结构

```
iOSClub.WebAPI/
├── iOSClub.Data/         # 数据访问层
│   ├── DataModels/       # 数据模型
│   ├── Migrations/       # 数据库迁移
│   └── ClubContext.cs    # 数据库上下文
├── iOSClub.DataApi/      # 业务逻辑层
│   ├── CQRS/             # CQRS模式实现
│   │   ├── Commands/     # 命令处理
│   │   ├── Queries/      # 查询处理
│   │   └── Handlers/     # 命令/查询处理器
│   ├── Repositories/     # 数据访问仓库
│   └── Services/         # 业务服务
├── iOSClub.Tests/        # 测试项目
│   ├── IntegrationTests/ # 集成测试
│   ├── RepositoryTests/  # 仓库测试
│   └── ServiceTests/     # 服务测试
└── iOSClub.WebAPI/       # WebAPI项目
    ├── Controllers/      # API控制器
    ├── Middleware/       # 中间件
    └── Program.cs        # 应用入口
```

## 架构设计

本项目采用了分层架构和CQRS设计模式：

1. **数据访问层 (iOSClub.Data)**
   - 负责数据库连接和数据模型定义
   - 使用Entity Framework Core进行数据访问
   - 包含数据库迁移和上下文管理

2. **业务逻辑层 (iOSClub.DataApi)**
   - 实现CQRS模式，分离命令和查询
   - 命令处理：负责数据的创建、更新和删除
   - 查询处理：负责数据的读取和查询
   - 包含业务规则验证和服务实现

3. **API层 (iOSClub.WebAPI)**
   - 提供RESTful API接口
   - 处理HTTP请求和响应
   - 包含认证授权、中间件和路由配置

## 核心功能

### 认证与授权
- JWT令牌生成与验证
- 角色基于的权限控制
- 安全的密码存储

### 数据管理
- 文章管理 (CRUD操作)
- 分类管理
- 成员管理
- 项目管理
- 资源管理
- 客户端应用管理

### 业务功能
- 数据统计与分析
- 邮件发送服务
- 数据访问日志

## 开发命令

### 还原依赖
```bash
dotnet restore
```

### 运行项目
```bash
dotnet run --project iOSClub.WebAPI.csproj
```

### 运行测试
```bash
dotnet test
```

### 数据库迁移
```bash
dotnet ef database update --project iOSClub.Data --startup-project iOSClub.WebAPI
```

### 全量导出 PostgreSQL 为 JSON

在仓库根目录运行（需要 Python 3、`psql` 和 `python-dotenv`）：

```bash
python3 -m pip install python-dotenv
python3 scripts/export-postgres-json.py
```

脚本读取环境变量 `SQL`，未设置时读取 `rearend/iOSClub.WebAPI/iOSClub.WebAPI/.env`。
可使用 `--env-file` 指定其他配置文件，使用 `--output` 指定输出文件。
默认保存到 `backups/database-时间戳.json`，已有文件不会覆盖。

所有非系统 schema 下的表（包括关联表、迁移记录和扩展表）在同一个只读快照中导出，
分区数据包含在分区父表中。JSON 包含数据库名、导出时间、每张表的 schema、名称、
记录数和原始字段数据；空表保留为空数组。导出包含敏感字段，备份权限设为仅当前用户
可读写，`backups/` 已加入 Git 忽略规则。此文件是数据导出，不包含索引、约束等建表定义。

## Docker 生产部署

后端 CI/CD 工作流位于 `.github/workflows/backend-ci-cd.yml`：PR 会运行 restore、build 和测试；推送到 `master` 后，在测试通过时构建并推送带 commit SHA 与 `latest` 标签的 GHCR 镜像。工作流可在 Actions 中手动触发。若需同步推送到国内镜像仓库，配置 Actions Variables `MIRROR_REGISTRY`、`MIRROR_NAMESPACE`，以及 Secrets `MIRROR_USERNAME`、`MIRROR_PASSWORD`。

在 Linux x86_64 服务器安装 Docker Compose v2。首次部署将 `deploy/.env.example` 复制为 `deploy/.env` 并填写生产配置。已有部署保留原来的 `.env` 和 Compose 项目名。然后从仓库根目录运行：

```bash
cd rearend/iOSClub.WebAPI/deploy
cp -n .env.example .env
# 镜像需要授权时先执行 docker login ghcr.io
./build_from_ghcr.sh
```

脚本会拉取 WebAPI 和 .NET 10 NativeAOT OCR 镜像，等 OCR 健康检查通过再启动 WebAPI。两个容器通过 Compose 网络通信，OCR 的 5099 端口只在容器网络内使用。如果此前在生产 `.env` 配置过旧 OCR 地址，删除该项即可启用 Compose 的默认地址 `http://finance-ocr:5099/ocr`。私有 GHCR 镜像可通过服务器上的 `docker login ghcr.io` 登录，或者设置 `PULL_USERNAME` 和 `PULL_TOKEN`。若两个镜像来自不同仓库主机，请提前登录各自的主机。

OCR 镜像由 `Build Finance OCR (NativeAOT)` 工作流发布到 `ghcr.io/xauat-iosclub/finance-ocr-aot`。首次使用联合部署前，检查对应镜像已发布。生产部署和回滚可以各自固定两个镜像版本：

```bash
./build_from_ghcr.sh \
  ghcr.io/xauat-iosclub/iosclub.website-backend:BACKEND_SHA \
  ghcr.io/xauat-iosclub/finance-ocr-aot:OCR_SHA
```

`APP_PORT` 可覆盖宿主机端口，默认 8080。SQLite 数据库、财务文件和日志数据库保存在 Compose volumes 中；使用 PostgreSQL 时设置 `SQL`。Compose 中的 `iosclub-backup` 容器每天把数据库和财务文件备份到对象存储，配置与恢复步骤见 [数据备份与恢复说明](../../docs/database-backup-restore.txt)。反向代理场景请设置 `TRUSTED_PROXY_IPS`。监控服务仍由仓库根目录的 Compose 文件管理。

部署后在财务页面分别上传图片发票和扫描 PDF，核对发票号码、金额和销售方。OCR 容器可通过 `docker compose -p iosclub-webapi -f docker-compose.production.yml logs finance-ocr` 查看日志，执行时需提供部署用的 `IMAGE` 环境变量。

## 手动发布

1. 发布WebAPI项目：
```bash
dotnet publish -c Release
```

2. 部署到IIS或其他支持.NET的Web服务器

3. 配置数据库连接字符串

如果后端部署在 Nginx、Zeabur 等反向代理之后，请把代理节点的 IP 配置到
`TRUSTED_PROXY_IPS`（多个地址用英文逗号分隔），例如
`TRUSTED_PROXY_IPS=10.0.0.2,10.0.0.3`。只有这些代理转发的
`X-Forwarded-For` 才会用于限流；未配置时会使用直接连接地址，避免客户端伪造请求头。

## 贡献指南

1. 确保安装了.NET 10 SDK
2. 克隆仓库并还原依赖
3. 创建功能分支
4. 开发功能并编写测试
5. 运行测试确保通过
6. 提交代码并创建Pull Request

## 许可证

MIT License
