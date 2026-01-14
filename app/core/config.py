"""
核心配置管理

使用 Pydantic Settings 集中管理配置
从环境变量和 .env 文件加载
"""

from functools import lru_cache
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """应用配置"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # ===========================================
    # 应用设置
    # ===========================================
    app_name: str = Field(default="FaceLook", description="应用名称")
    app_env: str = Field(default="development", description="运行环境")
    app_debug: bool = Field(default=False, description="调试模式")
    app_version: str = Field(default="1.0.0", description="应用版本")
    
    # ===========================================
    # 服务器设置
    # ===========================================
    server_host: str = Field(default="0.0.0.0", description="服务器主机")
    server_port: int = Field(default=8000, description="服务器端口")
    server_workers: int = Field(default=4, description="工作进程数")
    
    # ===========================================
    # API 设置
    # ===========================================
    api_prefix: str = Field(default="/api/v1", description="API 前缀")
    api_rate_limit: int = Field(default=100, description="每周期限流次数")
    api_rate_limit_period: int = Field(default=60, description="限流周期(秒)")
    
    # ===========================================
    # 安全设置
    # ===========================================
    secret_key: str = Field(default="change-me-in-production", description="密钥")
    cors_origins: str = Field(default="*", description="CORS 允许来源")
    
    # ===========================================
    # 阿里云配置
    # ===========================================
    aliyun_access_key_id: Optional[str] = Field(default=None)
    aliyun_access_key_secret: Optional[str] = Field(default=None)
    aliyun_region: str = Field(default="cn-shanghai")
    
    # ===========================================
    # 腾讯云配置
    # ===========================================
    tencent_secret_id: Optional[str] = Field(default=None)
    tencent_secret_key: Optional[str] = Field(default=None)
    tencent_region: str = Field(default="ap-guangzhou")
    
    # ===========================================
    # 默认提供者
    # ===========================================
    default_ai_provider: str = Field(default="aliyun")
    
    # ===========================================
    # 日志设置
    # ===========================================
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="json")
    log_file: str = Field(default="logs/app.log")
    log_max_size: int = Field(default=10485760)
    log_backup_count: int = Field(default=5)
    
    # ===========================================
    # 缓存设置
    # ===========================================
    cache_enabled: bool = Field(default=False)
    redis_host: str = Field(default="localhost")
    redis_port: int = Field(default=6379)
    redis_db: int = Field(default=0)
    
    # ===========================================
    # 存储设置
    # ===========================================
    storage_type: str = Field(default="local")
    storage_path: str = Field(default="./uploads")
    
    # ===========================================
    # 属性方法
    # ===========================================
    
    @property
    def cors_origin_list(self) -> List[str]:
        """解析 CORS 来源列表"""
        if self.cors_origins == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",")]
    
    @property
    def is_development(self) -> bool:
        """是否开发环境"""
        return self.app_env.lower() == "development"
    
    @property
    def is_production(self) -> bool:
        """是否生产环境"""
        return self.app_env.lower() == "production"
    
    @property
    def aliyun_available(self) -> bool:
        """阿里云是否可用"""
        return bool(self.aliyun_access_key_id and self.aliyun_access_key_secret)
    
    @property
    def tencent_available(self) -> bool:
        """腾讯云是否可用"""
        return bool(self.tencent_secret_id and self.tencent_secret_key)
    
    def get_available_providers(self) -> List[str]:
        """获取可用的AI提供者列表"""
        providers = []
        if self.aliyun_available:
            providers.append("aliyun")
        if self.tencent_available:
            providers.append("tencent")
        return providers


@lru_cache()
def get_settings() -> Settings:
    """获取缓存的配置实例"""
    return Settings()


# 便捷别名
settings = get_settings()
