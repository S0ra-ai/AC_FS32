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
from .states import KEY_LOGGER_LEVEL, KEY_LOGGER_LOG_DIR, KEY_LOGGER_LOG_FILE, ALL_LOG_LEVELS

class Logger:
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        self.eventBus = eventBus
        self.stateStore = stateStore
        self.dataBuffer = dataBuffer
        self.streamChannel = streamChannel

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

    @staticmethod
    def get_logger(name: Optional[str] = None) -> logging.Logger:
        """
        :brief 获取日志记录器实例

        :BROKE_CHANGE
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
            log_file = self.log_dir / "system.log"
            file_handler = logging.handlers.RotatingFileHandler(
                log_file, maxBytes=10*1024*1024, backupCount=5, encoding='utf-8'
            )
            file_handler.setFormatter(file_formatter)
            root_logger.addHandler(file_handler)

            # 更新状态中的日志文件路径
            if hasattr(self, 'stateStore'):
                self.stateStore.set(KEY_LOGGER_LOG_FILE, str(log_file.absolute()))

            logging.info(f"Logger initialized. Level: {level_str}, Log file: {log_file}")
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
