"""
日志系统

生产级日志功能:
- JSON 格式支持日志聚合
- 文件轮转
- 请求追踪
- 结构化日志
"""

import sys
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
from contextvars import ContextVar
from loguru import logger

# 请求ID上下文变量
"""
ContextVar
是Python用于异步上下文管理的特殊变量类型
能够在协程、线程等并发环境下保持数据隔离
确保不同请求之间的数据不会相互干扰
Optional[str]
Optional: 表示值可以是某种类型或None
[str]: 指定具体类型为字符串
合起来表示：字符串或None

"""

request_id_ctx: ContextVar[Optional[str]] = ContextVar("request_id", default=None)


def get_request_id() -> Optional[str]:
    """获取当前请求ID"""
    return request_id_ctx.get()


def set_request_id(request_id: str) -> None:
    """设置请求ID"""
    request_id_ctx.set(request_id)


class LogConfig:
    """日志配置"""
    
    def __init__(
        self,
        level: str = "INFO",
        format_type: str = "json",
        log_file: str = "logs/app.log",
        max_size: int = 10 * 1024 * 1024,
        backup_count: int = 5,
        enable_console: bool = True
    ):
        self.level = level.upper()
        self.format_type = format_type
        self.log_file = log_file
        self.max_size = max_size
        self.backup_count = backup_count
        self.enable_console = enable_console



#为JSON格式的日志记录添加额外字段，特别是将当前上下文中的请求ID添加到日志记录中，接收一个 record 参数，这是日志记录对象
def json_patcher(record):
    """为JSON日志添加额外字段"""
    # 添加请求ID
    request_id = get_request_id()
    if request_id:
        record["extra"]["request_id"] = request_id


def console_json_sink(message):
    """控制台JSON输出 - 自定义格式"""

    #提取日志记录对象：从 message 对象中获取实际的日志记录数据，数据访问：获取包含日志详细信息的 record 对象
    record = message.record
    
    log_data = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "level": record["level"].name,
        "message": record["message"],
        "module": record["module"],
        "function": record["function"],
        "line": record["line"],
    }
    
    # 添加请求ID
    request_id = get_request_id()
    if request_id:
        log_data["request_id"] = request_id
    
    # 添加异常信息
    if record["exception"]:

        """
        type: 异常类名（如 ValueError, TypeError 等）
        value: 异常的具体信息文本
        .__name__: 获取异常类的名称字符串
        """
        log_data["exception"] = {
            "type": record["exception"].type.__name__ if record["exception"].type else None,
            "value": str(record["exception"].value) if record["exception"].value else None,
        }
    
    # 添加额外字段
    if record["extra"]:
        for key, value in record["extra"].items():
            if key not in ("request_id",):
                log_data[key] = value
    
    # 输出JSON字符串
    json_str = json.dumps(log_data, ensure_ascii=False, default=str)
    print(json_str, file=sys.stdout, flush=True)


def setup_logging(config: Optional[LogConfig] = None) -> None:
    """初始化日志系统"""
    if config is None:
        config = LogConfig()
    
    # 移除默认处理器
    logger.remove()
    
    # 确保日志目录存在
    log_dir = Path(config.log_file).parent
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # 控制台输出
    if config.enable_console:
        if config.format_type == "json":
            # JSON格式 - 使用自定义sink（控制台不需要轮转）
            logger.add(
                console_json_sink,
                level=config.level,
                format="{message}"
            )
        else:
            # 文本格式 - 使用标准格式字符串
            logger.add(
                sys.stdout,
                format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{module}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | <level>{message}</level>",
                level=config.level,
                colorize=True
            )
    
    # 文件输出
    if config.format_type == "json":
        # JSON格式 - 使用loguru内置序列化（支持轮转）
        logger.add(
            config.log_file,
            level=config.level,
            serialize=True,  # 使用内置JSON序列化
            rotation=config.max_size,
            retention=config.backup_count,
            compression="gz",
            encoding="utf-8",
            # 添加自定义字段的钩子
            filter=json_patcher
        )
    else:
        # 文本格式
        logger.add(
            config.log_file,
            format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {module}:{function}:{line} | {message}",
            level=config.level,
            rotation=config.max_size,
            retention=config.backup_count,
            compression="gz",
            encoding="utf-8"
        )
    
    logger.info(f"Logging system initialized: level={config.level}, format={config.format_type}")


class LoggerAdapter:
    """日志适配器 - 支持上下文"""
    
    def __init__(self, name: str = "app"):
        self.name = name
        #  使用loguru的bind方法创建绑定logger实例
        self._logger = logger.bind(logger_name=name)

    # 定义私有方法处理日志记录
    def _log(self, level: str, message: str, **kwargs):
        """统一日志方法"""
        # 获取当前上下文的请求ID
        request_id = get_request_id()
        if request_id:
            # 将请求ID添加到关键字参数中
            kwargs["request_id"] = request_id

        """
        动态调用日志方法
        当 level 为 "info" 时，相当于执行 self._logger.info(message, **kwargs)
        当 level 为 "error" 时，
        
        logger.info("用户登录", user_id=123, ip_address="192.168.1.1")
        这里的 user_id 和 ip_address 会通过 **kwargs 传递给日志方法

        """
        getattr(self._logger, level)(message, **kwargs)
    
    def debug(self, message: str, **kwargs):
        self._log("debug", message, **kwargs)
    
    def info(self, message: str, **kwargs):
        self._log("info", message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        self._log("warning", message, **kwargs)
    
    def error(self, message: str, **kwargs):
        self._log("error", message, **kwargs)
    
    def critical(self, message: str, **kwargs):
        self._log("critical", message, **kwargs)
    
    def exception(self, message: str, **kwargs):
        """记录异常（会自动包含堆栈信息）"""
        self._logger.exception(message, **kwargs)


def get_logger(name: str = "app") -> LoggerAdapter:
    """获取日志实例"""
    return LoggerAdapter(name)


# 默认应用日志
app_logger = get_logger("app")



"""
导出
from logger import * 只会导入 all 列表中的符号
清晰接口：明确模块对外提供的功能
避免污染：防止内部变量和函数被意外导入
维护便利：易于管理和调整公共接口

"""
__all__ = [
    "logger", # loguru日志实例
    "get_logger",  # 日志实例工厂函数
    "app_logger", #默认应用日志实例
    "setup_logging", # 日志系统初始化函数
    "LogConfig", # 日志配置类
    "get_request_id", #获取请求ID函数
    "set_request_id" #设置请求ID函
]
