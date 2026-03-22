'''
:brief 日志模块
:description 提供统一的日志管理功能，支持多级别日志、文件轮转和动态级别调整

:author k1d
:date 2025/12/28
:version 0.3.0
:history
    0.3.0 - 2026/03/22
        :brief 日志目录使用 PROJECT_ROOT/logs 绝对路径, 修复 CWD 不同时日志散落问题
    0.2.0 - 2026/01/04
        :brief 继承 SubModule 基类，规范化模块接口
    0.1.0 - 2025/12/28
        :brief First Commit
'''
from typing import Optional
import logging
import logging.handlers
import sys
from pathlib import Path

try:
    from rich.logging import RichHandler
except ImportError:
    RichHandler = None  # type: ignore

from core.init.submod import SubModule
from config import PROJECT_ROOT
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

class Logger(SubModule):
    '''
    :brief 日志管理器
    
    提供统一的日志管理接口，支持多级别日志、文件轮转和动态配置。
    继承自 SubModule 基类，符合标准子模块接口规范。
    '''
    
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        '''
        :brief 子模块构造函数
        
        :param eventBus: 事件总线，用于发布和订阅事件
        :param stateStore: 状态存储，用于持久化模块状态
        :param dataBuffer: 数据缓冲区，用于模块间数据交换
        :param streamChannel: 流通道，用于实时数据流传输
        '''
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "Logger"
        self.log_dir: Optional[Path] = None

    def initialize(self, log_dir: str = "", default_level: str = "INFO", **kwargs):
        '''
        :brief 初始化模块
        
        子类必须实现此方法，执行以下操作：
        1. 加载配置文件
        2. 初始化内部状态
        3. 订阅所需的事件
        4. 设置 self._initialized = True
        
        :param log_dir: 日志目录路径，空则使用 PROJECT_ROOT/logs
        :param default_level: 默认日志级别，默认为 "INFO"
        :param kwargs: 模块特定的初始化参数
        :raises Exception: 初始化失败时抛出异常
        '''
        try:
            # 确保日志目录存在，默认使用项目根目录下的 logs/
            if log_dir:
                self.log_dir = Path(log_dir)
            else:
                self.log_dir = PROJECT_ROOT / "logs"
            try:
                self.log_dir.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                # 日志系统初始化时无法使用 logger，使用 stderr 作为回退
                sys.stderr.write(f"[Logger] Failed to create log directory {self.log_dir}: {e}\n")
                # Fallback to current directory
                self.log_dir = Path(".")

            self._setup_logging(default_level)

            # 初始化状态
            self.stateStore.set(KEY_LOGGER_LEVEL, default_level)
            self.stateStore.set(KEY_LOGGER_LOG_DIR, str(self.log_dir.absolute()))

            # 订阅日志级别更改事件
            self.subscribe_events()
            
            self._initialized = True
            
            logging.info(f"Logger module initialized: {log_dir}, level={default_level}")
            
        except Exception as e:
            # 初始化失败视为致命错误
            self.handle_error(e, fatal=True, error_code="E6001")
            raise

    def shutdown(self) -> None:
        '''
        :brief 关闭模块
        
        子类必须实现此方法，执行以下操作：
        1. 取消订阅所有事件
        2. 释放资源（文件句柄、网络连接等）
        3. 保存必要的状态
        4. 设置 self._initialized = False
        '''
        if not self._initialized:
            return

        try:
            # 取消订阅事件
            self.unsubscribe_events()
            
            # 释放资源
            logging.shutdown()
            
            self._initialized = False
            
            logging.info("Logger module shutdown")
            
        except Exception as e:
            # 关闭时的错误记录但不抛出
            self.handle_error(e, fatal=False, error_code="E6002")

    def restart(self, log_dir: Optional[str] = None, default_level: Optional[str] = None, **kwargs):
        '''
        :brief 重启模块
        
        子类必须实现此方法，通常的实现为：
        1. 调用 shutdown() 关闭模块
        2. 调用 initialize(**kwargs) 重新初始化
        
        :param log_dir: 日志目录，None 则使用原值
        :param default_level: 日志级别，None 则使用原值
        :param kwargs: 重启时的初始化参数，如果未提供则使用默认值
        '''
        # 从状态存储获取原值
        level = default_level or self.stateStore.get(KEY_LOGGER_LEVEL, "INFO")
        target_dir = log_dir or str(self.stateStore.get(KEY_LOGGER_LOG_DIR, "logs"))
        
        # 先关闭再初始化
        self.shutdown()
        self.initialize(log_dir=target_dir, default_level=level)
    
    def subscribe_events(self) -> None:
        '''
        :brief 订阅需要处理的事件
        '''
        self.eventBus.subscribe(LogLevelChangeEvent, self._on_log_level_change)
    
    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件
        '''
        self.eventBus.unsubscribe(LogLevelChangeEvent, self._on_log_level_change)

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
        '''
        :brief 内部方法：配置日志系统
        
        :param level_str: 日志级别字符串（DEBUG, INFO, WARNING, ERROR, CRITICAL）
        '''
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
            info_log = self.log_dir / "system-info.log"  # type: ignore
            error_log = self.log_dir / "system-error.log"  # type: ignore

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

    def _on_log_level_change(self, event: LogLevelChangeEvent) -> None:
        '''
        :brief 处理日志级别变更事件
        
        :param event: 日志级别变更事件
        '''
        try:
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
            
        except Exception as e:
            # 普通错误，记录日志但不影响系统运行
            self.handle_error(e, fatal=False, error_code="E6002")
