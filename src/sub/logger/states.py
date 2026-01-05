'''日志模块状态键定义'''
from typing import Literal


# type: str - 当前日志级别 (DEBUG|INFO|WARNING|ERROR|CRITICAL)
KEY_LOGGER_LEVEL = "logger.level"

# type: str - 日志目录路径
KEY_LOGGER_LOG_DIR = "logger.log_dir"

# type: str - 当前日志文件路径
KEY_LOGGER_LOG_FILE = "logger.log_file"

# type: str - INFO级别日志文件路径
KEY_LOGGER_INFO_LOG_FILE = "logger.info_log_file"

# type: str - ERROR级别日志文件路径
KEY_LOGGER_ERROR_LOG_FILE = "logger.error_log_file"

# type: int - 日志文件最大大小（字节）
KEY_LOGGER_MAX_BYTES = "logger.max_bytes"

# type: int - 日志文件备份数量
KEY_LOGGER_BACKUP_COUNT = "logger.backup_count"

# type: bool - 日志模块是否已初始化
KEY_LOGGER_INITIALIZED = "logger.initialized"

# type: bool - 控制台输出是否启用
KEY_LOGGER_CONSOLE_ENABLED = "logger.console_enabled"

# type: bool - 文件输出是否启用
KEY_LOGGER_FILE_ENABLED = "logger.file_enabled"

# type: bool - 是否使用Rich格式化
KEY_LOGGER_RICH_ENABLED = "logger.rich_enabled"


# 日志级别枚举
LOG_LEVEL_DEBUG = "DEBUG"
LOG_LEVEL_INFO = "INFO"
LOG_LEVEL_WARNING = "WARNING"
LOG_LEVEL_ERROR = "ERROR"
LOG_LEVEL_CRITICAL = "CRITICAL"

ALL_LOG_LEVELS = [
    LOG_LEVEL_DEBUG,
    LOG_LEVEL_INFO,
    LOG_LEVEL_WARNING,
    LOG_LEVEL_ERROR,
    LOG_LEVEL_CRITICAL,
]

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


# 默认值
DEFAULT_LOG_LEVEL = LOG_LEVEL_INFO
DEFAULT_LOG_DIR = "logs"
DEFAULT_MAX_BYTES = 10 * 1024 * 1024  # 10MB
DEFAULT_BACKUP_COUNT = 5
DEFAULT_CONSOLE_ENABLED = True
DEFAULT_FILE_ENABLED = True
DEFAULT_RICH_ENABLED = True


__all__ = [
    'KEY_LOGGER_LEVEL',
    'KEY_LOGGER_LOG_DIR',
    'KEY_LOGGER_LOG_FILE',
    'KEY_LOGGER_INFO_LOG_FILE',
    'KEY_LOGGER_ERROR_LOG_FILE',
    'KEY_LOGGER_MAX_BYTES',
    'KEY_LOGGER_BACKUP_COUNT',
    'KEY_LOGGER_INITIALIZED',
    'KEY_LOGGER_CONSOLE_ENABLED',
    'KEY_LOGGER_FILE_ENABLED',
    'KEY_LOGGER_RICH_ENABLED',
    'LOG_LEVEL_DEBUG',
    'LOG_LEVEL_INFO',
    'LOG_LEVEL_WARNING',
    'LOG_LEVEL_ERROR',
    'LOG_LEVEL_CRITICAL',
    'ALL_LOG_LEVELS',
    'LogLevel',
    'DEFAULT_LOG_LEVEL',
    'DEFAULT_LOG_DIR',
    'DEFAULT_MAX_BYTES',
    'DEFAULT_BACKUP_COUNT',
    'DEFAULT_CONSOLE_ENABLED',
    'DEFAULT_FILE_ENABLED',
    'DEFAULT_RICH_ENABLED',
]


