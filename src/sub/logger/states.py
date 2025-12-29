'''
:brief 日志模块状态键定义
:description
    定义日志模块所有可能的状态键，供主控和其他子模块使用
'''

# ========== 日志配置状态 ==========

# 当前日志级别
KEY_LOGGER_LEVEL = "logger.level"

# 日志目录路径
KEY_LOGGER_LOG_DIR = "logger.log_dir"

# 当前日志文件路径
KEY_LOGGER_LOG_FILE = "logger.log_file"

# 日志文件最大大小（字节）
KEY_LOGGER_MAX_BYTES = "logger.max_bytes"

# 日志文件备份数量
KEY_LOGGER_BACKUP_COUNT = "logger.backup_count"


# ========== 日志级别常量 ==========

LOG_LEVEL_DEBUG = "DEBUG"
LOG_LEVEL_INFO = "INFO"
LOG_LEVEL_WARNING = "WARNING"
LOG_LEVEL_ERROR = "ERROR"
LOG_LEVEL_CRITICAL = "CRITICAL"

# 所有可用的日志级别
ALL_LOG_LEVELS = [
    LOG_LEVEL_DEBUG,
    LOG_LEVEL_INFO,
    LOG_LEVEL_WARNING,
    LOG_LEVEL_ERROR,
    LOG_LEVEL_CRITICAL
]


# ========== 模块状态 ==========

# 日志模块初始化状态
KEY_LOGGER_INITIALIZED = "logger.initialized"

# 控制台输出是否启用
KEY_LOGGER_CONSOLE_ENABLED = "logger.console_enabled"

# 文件输出是否启用
KEY_LOGGER_FILE_ENABLED = "logger.file_enabled"

# 是否使用Rich格式化（彩色输出）
KEY_LOGGER_RICH_ENABLED = "logger.rich_enabled"
