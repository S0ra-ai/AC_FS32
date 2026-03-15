'''
:brief 日志模块状态键定义
:desc 定义日志系统的配置和运行状态

:author k1d
:date 2025/12/28
:version 0.1.0
:history
    0.1.0 - 2025/12/28
        :brief 初始版本
'''
from typing import Literal


'''
当前日志级别
:type str
:values DEBUG | INFO | WARNING | ERROR | CRITICAL
'''
KEY_LOGGER_LEVEL = "logger.level"

'''
日志目录路径
:type str
:values 文件系统路径，如 "logs" 或 "/var/log/app"
'''
KEY_LOGGER_LOG_DIR = "logger.log_dir"

'''
当前日志文件路径
:type str
:values 完整文件路径，如 "logs/app.log"
'''
KEY_LOGGER_LOG_FILE = "logger.log_file"

'''
INFO级别日志文件路径
:type str
:values 完整文件路径，如 "logs/info.log"
'''
KEY_LOGGER_INFO_LOG_FILE = "logger.info_log_file"

'''
ERROR级别日志文件路径
:type str
:values 完整文件路径，如 "logs/error.log"
'''
KEY_LOGGER_ERROR_LOG_FILE = "logger.error_log_file"

'''
日志文件最大大小
:type int
:values 非负整数，单位：字节（Bytes）
'''
KEY_LOGGER_MAX_BYTES = "logger.max_bytes"

'''
日志文件备份数量
:type int
:values 非负整数，超过此数量的旧日志文件将被删除
'''
KEY_LOGGER_BACKUP_COUNT = "logger.backup_count"

'''
日志模块初始化状态
:type bool
:values True - 日志模块已初始化 | False - 日志模块未初始化
'''
KEY_LOGGER_INITIALIZED = "logger.initialized"

'''
控制台输出启用状态
:type bool
:values True - 控制台输出已启用 | False - 控制台输出已禁用
'''
KEY_LOGGER_CONSOLE_ENABLED = "logger.console_enabled"

'''
文件输出启用状态
:type bool
:values True - 文件输出已启用 | False - 文件输出已禁用
'''
KEY_LOGGER_FILE_ENABLED = "logger.file_enabled"

'''
Rich格式化启用状态
:type bool
:values True - 使用Rich格式化 | False - 使用普通格式化
'''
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


