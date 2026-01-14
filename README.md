# FaceLook - AI 面相分析引擎

AI-powered face reading analysis engine with RESTful API.

## 项目结构

```
face-look/
├── app/
│   ├── api/v1/           # API 路由 (版本化)
│   ├── core/             # 核心配置 & 安全
│   ├── services/         # 业务逻辑 & AI 提供者
│   ├── models/           # Pydantic 模型 (请求/响应)
│   ├── rules/            # 面相分析规则引擎
│   └── utils/            # 工具类 (日志等)
├── config/               # 配置文件
├── logs/                 # 日志文件
├── tests/                # 单元测试 & 集成测试
├── scripts/              # 部署 & 维护脚本
├── .env.example          # 环境变量模板
├── requirements.txt      # Python 依赖
└── main.py               # 应用入口
```

## 功能特性

- **多AI提供者支持**: 阿里云、腾讯云 (可扩展)
- **面相规则引擎**: 传统面相学分析
- **RESTful API**: FastAPI + OpenAPI 文档
- **生产就绪**: 日志系统、错误处理、限流
- **配置管理**: 基于环境变量

## 快速开始

### 1. 安装依赖

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 填入你的 API 密钥
```

### 3. 启动开发服务器

```bash
python main.py
# 或使用 uvicorn:
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 4. 访问 API 文档

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## API 接口

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | `/api/v1/analyze` | 分析人脸图片 |
| POST | `/api/v1/analyze/upload` | 上传图片分析 |
| POST | `/api/v1/compare` | 人脸对比 |
| POST | `/api/v1/batch` | 批量分析 |
| GET | `/api/v1/health` | 健康检查 |
| GET | `/api/v1/providers` | 查看可用AI提供者 |

## 环境变量

| 变量 | 描述 | 必填 |
|------|------|------|
| `APP_ENV` | 环境 (development/production) | 是 |
| `APP_DEBUG` | 调试模式 | 否 |
| `ALIYUN_ACCESS_KEY_ID` | 阿里云 Access Key | 是* |
| `ALIYUN_ACCESS_KEY_SECRET` | 阿里云 Secret | 是* |
| `TENCENT_SECRET_ID` | 腾讯云 Secret ID | 是* |
| `TENCENT_SECRET_KEY` | 腾讯云 Secret Key | 是* |

*至少配置一个AI提供者

## Docker 部署

```bash
# 构建镜像
docker build -t facelook .

# 运行容器
docker run -d -p 8000:8000 --env-file .env facelook

# 或使用 docker-compose
docker-compose up -d
```

## License

MIT License
