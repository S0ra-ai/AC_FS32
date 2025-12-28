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
        
        # 订阅日志级别更改事件
        self.eventBus.subscribe(LogLevelChangeEvent, self._on_log_level_change)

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
            logging.info(f"Logger initialized. Level: {level_str}, Log file: {log_file}")
        except Exception as e:
            logging.error(f"Failed to setup file logging: {e}")

    def _on_log_level_change(self, event: LogLevelChangeEvent):
        level_str = event.level.upper()
        level = getattr(logging, level_str, logging.INFO)
        logging.getLogger().setLevel(level)
        logging.info(f"Log level changed to {level_str}")
