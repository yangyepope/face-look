"""
FaceLook - AI 面相分析引擎

主应用入口
"""

import sys
from pathlib import Path
from contextlib import asynccontextmanager

sys.path.insert(0, str(Path(__file__).parent))

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
import uvicorn
import uuid

from app.core.config import settings
from app.utils.logger import setup_logging, LogConfig, get_logger, set_request_id
from app.services.ai_service import get_ai_service
from app.api.v1.routes import router as api_router


# 初始化日志
log_config = LogConfig(
    level=settings.log_level,
    format_type=settings.log_format,
    log_file=settings.log_file,
    max_size=settings.log_max_size,
    backup_count=settings.log_backup_count
)
setup_logging(log_config)

logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("Starting FaceLook", version=settings.app_version, env=settings.app_env)
    
    # 初始化 AI 服务
    ai_service = get_ai_service()
    if ai_service.initialize():
        logger.info("AI Service ready", providers=ai_service.available_providers)
    else:
        logger.warning("AI Service initialization failed")
    
    yield
    
    logger.info("Shutting down FaceLook")


# 创建 FastAPI 应用
app = FastAPI(
    title=settings.app_name,
    description="AI 面相分析引擎 - 人脸检测、属性分析、面相解读",
    version=settings.app_version,
    docs_url="/docs" if settings.app_debug else None,
    redoc_url="/redoc" if settings.app_debug else None,
    lifespan=lifespan
)


# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_middleware(request: Request, call_next):
    """请求中间件 - 日志、请求ID"""
    request_id = str(uuid.uuid4())[:8]
    set_request_id(request_id)
    
    logger.info("Request", method=request.method, path=request.url.path)
    
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logger.info("Response", status=response.status_code)
        return response
    except Exception as e:
        logger.exception("Request failed", error=str(e))
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": "Internal server error", "request_id": request_id}
        )


# 异常处理
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(x) for x in e["loc"]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"success": False, "error": "Validation error", "details": errors})


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.detail})


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.exception("Unexpected error", error=str(exc))
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": "Internal server error" if not settings.app_debug else str(exc)}
    )


# 注册路由
app.include_router(api_router)


@app.get("/", tags=["Root"])
async def root():
    """根路径"""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs" if settings.app_debug else "disabled",
        "api": "/api/v1"
    }


if __name__ == "__main__":
    logger.info("Starting server", host=settings.server_host, port=settings.server_port)
    uvicorn.run(
        "main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=settings.is_development,
        workers=1 if settings.is_development else settings.server_workers,
        log_level=settings.log_level.lower()
    )
