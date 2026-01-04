'''
:brief 日志

:author k1d

:date 2025/12/28
:version 0.1.0
:history
    0.1.0 - 2025/12/28
        :brief First Commit
'''
from typing import * # type: ignore
import logging
import logging.handlers
from pathlib import Path

try:
    from rich.logging import RichHandler
except ImportError:
    RichHandler = None  # type: ignore

from .events import LogLevelChangeEvent
from .states import (
    KEY_LOGGER_LEVEL,
    KEY_LOGGER_LOG_DIR,
    KEY_LOGGER_LOG_FILE,
    KEY_LOGGER_INFO_LOG_FILE,
    KEY_LOGGER_ERROR_LOG_FILE,
    ALL_LOG_LEVELS,
)


class _LevelFilter(logging.Filter):
    '''
    :brief 按范围过滤日志等级
    '''

    def __init__(self, min_level: int, max_level: Optional[int] = None):
        super().__init__()
        self.min_level = min_level
        self.max_level = max_level

    def filter(self, record: logging.LogRecord) -> bool:
        if self.max_level is None:
            return record.levelno >= self.min_level
        return self.min_level <= record.levelno < self.max_level

class Logger:
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        self.eventBus = eventBus
        self.stateStore = stateStore
        self.dataBuffer = dataBuffer
        self.streamChannel = streamChannel
        self._initialized = False

    def initialize(self, log_dir: str = "logs", default_level: str = "INFO"):
        '''
        :brief 初始化日志系统
        '''
        # 确保日志目录存在
        # 如果是相对路径，则相对于当前工作目录
        self.log_dir = Path(log_dir)
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            print(f"Failed to create log directory {self.log_dir}: {e}")
            # Fallback to current directory
            self.log_dir = Path(".")

        self._setup_logging(default_level)

        # 初始化状态
        self.stateStore.set(KEY_LOGGER_LEVEL, default_level)
        self.stateStore.set(KEY_LOGGER_LOG_DIR, str(self.log_dir.absolute()))

        # 订阅日志级别更改事件
        self.eventBus.subscribe(LogLevelChangeEvent, self._on_log_level_change)
        self._initialized = True

    def shutdown(self):
        '''
        :brief 关闭日志系统，释放所有 handler
        '''
        if not self._initialized:
            return

        logging.shutdown()
        self._initialized = False

    def restart(self, log_dir: Optional[str] = None, default_level: Optional[str] = None):
        '''
        :brief 重启日志系统
        '''
        level = default_level or self.stateStore.get(KEY_LOGGER_LEVEL, "INFO")
        target_dir = log_dir or str(self.stateStore.get(KEY_LOGGER_LOG_DIR, "logs"))
        self.shutdown()
        self.initialize(log_dir=target_dir, default_level=level)

    @staticmethod
    def get_logger(name: Optional[str] = None) -> logging.Logger:
        """
        :brief 获取日志记录器实例

        :BREAK_CHANGE
            将会在下个正式版中删除
            Deprecated: Use logging.getLogger(name) directly.
        """
        return logging.getLogger(name)

    def _setup_logging(self, level_str: str):
        level = getattr(logging, level_str.upper(), logging.INFO)

        root_logger = logging.getLogger()
        root_logger.setLevel(level)

        # 避免重复添加 handlers
        if root_logger.hasHandlers():
            root_logger.handlers.clear()

        # 通用文件日志格式
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
        )

        if RichHandler:
            console_handler = RichHandler(rich_tracebacks=True, show_time=True, show_path=False)
        else:
            console_handler = logging.StreamHandler()
            console_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            console_handler.setFormatter(console_formatter)

        root_logger.addHandler(console_handler)

        # Handler (Rotating) - 10MB, 备份5个
        try:
            info_log = self.log_dir / "system-info.log"
            error_log = self.log_dir / "system-error.log"

            info_handler = logging.handlers.RotatingFileHandler(
                info_log, maxBytes=10 * 1024 * 1024, backupCount=5, encoding='utf-8'
            )
            info_handler.setLevel(logging.INFO)
            info_handler.addFilter(_LevelFilter(logging.INFO, logging.ERROR))
            info_handler.setFormatter(file_formatter)

            error_handler = logging.handlers.RotatingFileHandler(
                error_log, maxBytes=10 * 1024 * 1024, backupCount=5, encoding='utf-8'
            )
            error_handler.setLevel(logging.ERROR)
            error_handler.setFormatter(file_formatter)

            root_logger.addHandler(info_handler)
            root_logger.addHandler(error_handler)

            # 更新状态中的日志文件路径
            if hasattr(self, 'stateStore'):
                self.stateStore.set(KEY_LOGGER_LOG_FILE, str(info_log.absolute()))
                self.stateStore.set(KEY_LOGGER_INFO_LOG_FILE, str(info_log.absolute()))
                self.stateStore.set(KEY_LOGGER_ERROR_LOG_FILE, str(error_log.absolute()))

            logging.info(
                f"Logger initialized. Level: {level_str}, "
                f"Info log: {info_log}, Error log: {error_log}"
            )
        except Exception as e:
            logging.error(f"Failed to setup file logging: {e}")

    def _on_log_level_change(self, event: LogLevelChangeEvent):
        level_str = event.level.upper()
        
        # 验证日志等级是否有效
        if level_str not in ALL_LOG_LEVELS:
            logging.warning(f"Invalid log level: {level_str}. Valid levels: {', '.join(ALL_LOG_LEVELS)}")
            return
        
        level = getattr(logging, level_str, logging.INFO)
        logging.getLogger().setLevel(level)

        # 更新状态
        self.stateStore.set(KEY_LOGGER_LEVEL, level_str)

        logging.info(f"Log level changed to {level_str}")
