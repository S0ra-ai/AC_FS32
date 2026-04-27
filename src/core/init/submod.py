'''
:brief 子模块基类定义
:description 定义所有子模块必须实现的公共接口和生命周期管理

所有子模块都必须继承 SubModule 类并实现其抽象方法。

:lifecycle 生命周期
    1. __init__(eventBus, stateStore, dataBuffer, streamChannel) - 创建实例
    2. initialize(**kwargs) - 模块初始化
    3. [运行中] - 处理事件、执行任务
    4. shutdown() / restart(**kwargs) - 关闭或重启

:error_handling 错误处理策略
    - 普通错误: 模块内部捕获并记录日志，尝试自行恢复 (fatal=False)
    - 致命错误: 通过 EventBus 发布 FatalSubsystemErrorEvent，由主控决定是否重启模块 (fatal=True)

:config_loading 配置加载规范
    - 配置必须在 initialize() 中通过 ConfigManager 加载
    - 使用 get_config() 获取当前配置
    - 重启时使用 _save_config_to_store() 和 _load_config_from_store() 保留配置

:author zzc
:date 2026/01/04
:version 1.2.0
:history
    1.2.0 - 2026/03/21
        :brief handle_error() 非致命错误发布 SubmoduleErrorEvent 事件
    1.1.0 - 2026/02/05
        :brief 添加配置管理模板方法，支持热重载
    1.0.0 - 2026/01/04
        :brief 初始版本
'''
from __future__ import annotations
import logging
import time
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Dict, Optional

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore
    from core.DataBuffer import DataBuffer
    from core.StreamChannel import StreamChannel

logger = logging.getLogger(__name__)

# 配置状态键前缀
CONFIG_STATE_PREFIX = "submodule.config."


class SubModule(ABC):
    '''
    :brief 子模块抽象基类
    
    所有子模块都必须继承此类并实现其抽象方法。
    提供统一的生命周期管理、配置管理和错误处理机制。
    
    :example 使用示例
        ```python
        class YourModule(SubModule):
            def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
                super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
                self.module_name = "your_module"
            
            def initialize(self, **kwargs) -> None:
                # 1. 加载配置
                config = self._load_config("your_module", kwargs)
                self._current_config = config
                
                # 2. 初始化逻辑
                ...
                
                # 3. 订阅事件
                self.subscribe_events()
                
                self._initialized = True
            
            def shutdown(self) -> None:
                self.unsubscribe_events()
                self._initialized = False
            
            def restart(self, **kwargs) -> None:
                # 保存当前配置
                self._save_config_to_store()
                self.shutdown()
                # 合并新配置
                saved_config = self._load_config_from_store()
                saved_config.update(kwargs)
                self.initialize(**saved_config)
            
            def get_config(self) -> Dict[str, Any]:
                return self._current_config.copy()
        ```
    '''
    
    def __init__(
        self,
        eventBus: "EventBus",
        stateStore: "StateStore",
        dataBuffer: "DataBuffer",
        streamChannel: "StreamChannel",
    ):
        '''
        :brief 子模块构造函数
        
        :param eventBus: 事件总线，用于发布和订阅事件
        :param stateStore: 状态存储，用于持久化模块状态
        :param dataBuffer: 数据缓冲区，用于模块间数据交换
        :param streamChannel: 流通道实例，由 MainController 注入（默认为 audio_input 通道）
        
        :attention 硬件流（摄像头、麦克风等）请通过 self.get_hal_device() 获取，
                   不要直接用 streamChannel 操作硬件。
                   如需访问其他流通道，可通过 MainController.get_channel() 按名称获取。
        '''
        self.eventBus = eventBus
        self.stateStore = stateStore
        self.dataBuffer = dataBuffer
        self.streamChannel = streamChannel  # 由 MainController 注入的 StreamChannel 实例，子模块可直接使用
        self._initialized = False
        self._current_config: Dict[str, Any] = {}
        
        # 模块标识符，子类应该设置此属性（小写下划线格式）
        self.module_name: str = self.__class__.__name__
        
        # 主控引用（由 MainController 注入）
        self._main_controller: Optional[Any] = None

        # RES-02: 子模块 liveness heartbeat 最近时间戳
        self._last_heartbeat_ts: float = time.time()
    
    def set_main_controller(self, controller: Any) -> None:
        '''
        :brief 设置主控引用
        :param controller: MainController 实例
        :attention 由 MainController 自动调用，子模块不应手动调用
        '''
        self._main_controller = controller
    
    def get_hal_device(self, device_type: str) -> Optional[Any]:
        '''
        :brief 获取 HAL 硬件设备
        :param device_type: 设备类型 ("camera", "microphone", "speaker", "motor")
        :return: HAL 设备实例或 None
        
        :example
            ```python
            mic = self.get_hal_device("microphone")
            if mic:
                mic.subscribe(self._on_audio_data)
                mic.start_capture()
            ```
        '''
        if self._main_controller is None:
            logger.warning(f"MainController not set for {self.module_name}")
            return None
        return self._main_controller.get_hal_device(device_type)
    
    def get_config_manager(self) -> Optional[Any]:
        '''
        :brief 获取配置管理器
        :return: ConfigManager 实例或 None
        '''
        if self._main_controller is None:
            logger.warning(f"MainController not set for {self.module_name}")
            return None
        return self._main_controller.get_config_manager()
    
    def get_platform(self) -> int:
        '''
        :brief 获取当前平台类型
        :return: 平台类型常量 (0=测试平台, 1=小车, 2=小狗)
        '''
        if self._main_controller is None:
            logger.warning(f"MainController not set for {self.module_name}")
            return 0
        return self._main_controller.get_platform()

    def get_physical_platform(self) -> int:
        '''
        :brief 获取物理平台类型
        :return: 平台类型常量
        '''
        if self._main_controller is None:
            logger.warning(f"MainController not set for {self.module_name}")
            return 0
        if hasattr(self._main_controller, "get_physical_platform"):
            return self._main_controller.get_physical_platform()
        return self._main_controller.get_platform()

    def get_effective_platform(self) -> int:
        '''
        :brief 获取当前生效平台类型
        :return: 平台类型常量
        '''
        if self._main_controller is None:
            logger.warning(f"MainController not set for {self.module_name}")
            return 0
        if hasattr(self._main_controller, "get_effective_platform"):
            return self._main_controller.get_effective_platform()
        return self._main_controller.get_platform()

    def is_debug(self) -> bool:
        '''
        :brief 获取当前是否处于调试模式
        :return: True 表示调试模式
        '''
        if self._main_controller is None:
            return False
        return getattr(self._main_controller, '_debug', False)

    @abstractmethod
    def initialize(self, **kwargs: Any) -> None:
        '''
        :brief 初始化模块
        
        子类必须实现此方法，执行以下操作：
        1. 通过 ConfigManager 加载配置（使用 _load_config 辅助方法）
        2. 初始化内部状态
        3. 订阅所需的事件
        4. 设置 self._initialized = True
        
        :param kwargs: 模块特定的初始化参数（会覆盖配置文件中的值）
        :raises Exception: 初始化失败时抛出异常
        '''
        pass
    
    @abstractmethod
    def shutdown(self) -> None:
        '''
        :brief 关闭模块
        
        子类必须实现此方法，执行以下操作：
        1. 取消订阅所有事件
        2. 释放资源（文件句柄、网络连接等）
        3. 保存必要的状态
        4. 设置 self._initialized = False
        '''
        pass
    
    @abstractmethod
    def restart(self, **kwargs: Any) -> None:
        '''
        :brief 重启模块
        
        子类必须实现此方法，建议的实现流程：
        1. 调用 _save_config_to_store() 保存当前配置
        2. 调用 shutdown() 关闭模块
        3. 调用 _load_config_from_store() 获取保存的配置
        4. 合并 kwargs 中的新配置
        5. 调用 initialize(**merged_config) 重新初始化
        
        :param kwargs: 重启时的新配置参数（覆盖保存的配置）
        '''
        pass
    
    def get_config(self) -> Dict[str, Any]:
        '''
        :brief 获取当前配置
        :return: 当前配置字典的副本
        
        :attention 子类应该在 initialize() 中设置 self._current_config
        '''
        return self._current_config.copy()
    
    def is_initialized(self) -> bool:
        '''
        :brief 检查模块是否已初始化
        
        :return: 已初始化返回 True，否则返回 False
        '''
        return self._initialized

    def tick_heartbeat(self) -> None:
        '''
        :brief 上报子模块 liveness heartbeat
        :desc
            子模块长循环/后台线程应定期调用；EventBus 对 SubModule bound handler
            分发完成后也会自动调用一次。若 MainController 已注入软件看门狗，
            同步将心跳写入 WatchdogService。
        '''
        now = time.time()
        self._last_heartbeat_ts = now
        controller = self._main_controller
        if controller is None:
            return
        watchdog = getattr(controller, "watchdog_service", None)
        if watchdog is None:
            return
        watchdog.heartbeat(self.module_name, timestamp=now)

    def heartbeat(self) -> None:
        '''
        :brief tick_heartbeat 的兼容别名
        '''
        self.tick_heartbeat()

    def get_last_heartbeat_ts(self) -> float:
        '''
        :brief 获取最近一次子模块 heartbeat Unix 时间戳
        '''
        return self._last_heartbeat_ts
    
    def subscribe_events(self) -> None:
        '''
        :brief 订阅事件（可选）
        
        子类可以重写此方法来订阅所需的事件。
        建议在 initialize() 方法中调用此方法。
        '''
        pass
    
    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件（可选）
        
        子类可以重写此方法来取消订阅事件。
        建议在 shutdown() 方法中调用此方法。
        '''
        pass
    
    # ============ 配置管理辅助方法 ============
    
    def _load_config(
        self,
        config_name: str,
        overrides: Optional[Dict[str, Any]] = None,
        defaults: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        '''
        :brief 加载配置（辅助方法）
        
        :param config_name: 配置文件名（不含 .json 后缀）
        :param overrides: 覆盖配置（如来自 kwargs）
        :param defaults: 默认配置
        :return: 合并后的配置字典
        
        :example
            ```python
            def initialize(self, **kwargs):
                config = self._load_config(
                    "voice_recognition",
                    overrides=kwargs,
                    defaults={"sample_rate": 16000}
                )
            ```
        '''
        config_mgr = self.get_config_manager()
        
        # 从 StateStore 加载可能的运行时配置
        stored_config = self._load_config_from_store()
        
        # 基础配置
        base_config = defaults.copy() if defaults else {}
        
        # 从 ConfigManager 加载文件配置
        if config_mgr:
            try:
                file_config = config_mgr.load(config_name)
                base_config.update(file_config)
            except FileNotFoundError:
                logger.debug(f"Config file '{config_name}.json' not found, using defaults")
            except Exception as e:
                logger.warning(f"Failed to load config '{config_name}': {e}")
        
        # 合并 StateStore 中的运行时配置
        base_config.update(stored_config)
        
        # 合并覆盖配置
        if overrides:
            base_config.update(overrides)
        
        # 保存当前配置
        self._current_config = base_config
        
        return base_config
    
    def _save_config_to_store(self) -> None:
        '''
        :brief 保存当前配置到 StateStore
        :desc 用于热重载时保留配置
        '''
        if self._current_config:
            key = f"{CONFIG_STATE_PREFIX}{self.module_name}"
            self.stateStore.set(key, self._current_config.copy())
            logger.debug(f"Config saved to StateStore: {key}")
    
    def _load_config_from_store(self) -> Dict[str, Any]:
        '''
        :brief 从 StateStore 加载保存的配置
        :return: 保存的配置字典，如果不存在则返回空字典
        '''
        key = f"{CONFIG_STATE_PREFIX}{self.module_name}"
        config = self.stateStore.get(key, {})
        if config:
            logger.debug(f"Config loaded from StateStore: {key}")
        return config if isinstance(config, dict) else {}
    
    def _clear_config_from_store(self) -> None:
        '''
        :brief 清除 StateStore 中保存的配置
        '''
        key = f"{CONFIG_STATE_PREFIX}{self.module_name}"
        self.stateStore.delete(key)
        logger.debug(f"Config cleared from StateStore: {key}")
    
    # ============ 错误处理 ============
    
    def handle_error(self, error: Exception, fatal: bool = False, error_code: str = "") -> None:
        '''
        :brief 处理错误
        :param error: 异常对象
        :param fatal: 是否为致命错误
        :param error_code: 错误码（如 "E1001"），详见 doc/idea/error_codes.md
        '''
        if fatal:
            logger.critical(
                f"[{error_code}] Fatal error in {self.module_name}: {error}",
                exc_info=True
            )
            self._publish_fatal_error(error, error_code)
        else:
            logger.error(
                f"[{error_code}] Error in {self.module_name}: {error}",
                exc_info=True
            )
            # 发布非致命子模块错误事件
            self._publish_submodule_error(error, error_code)
    
    def _publish_fatal_error(self, error: Exception, error_code: str = "") -> None:
        '''
        :brief 发布致命错误事件
        :param error: 异常对象
        :param error_code: 错误码
        '''
        try:
            from core.pub.event.errors import FatalSubsystemErrorEvent
            
            self.eventBus.publish(
                FatalSubsystemErrorEvent(
                    source=self.module_name,
                    error_code=error_code,
                    message=str(error),
                    detail=f"Error type: {type(error).__name__}",
                    module=self.module_name,
                )
            )
        except Exception as e:
            logger.exception(f"Failed to publish FatalSubsystemErrorEvent: {e}")
    
    def _publish_submodule_error(self, error: Exception, error_code: str = "") -> None:
        '''
        :brief 发布非致命子模块错误事件
        :param error: 异常对象
        :param error_code: 错误码
        '''
        try:
            from core.pub.event.lifecycle import SubmoduleErrorEvent
            
            self.eventBus.publish(
                SubmoduleErrorEvent(
                    source=self.module_name,
                    module_name=self.module_name,
                    error_type=type(error).__name__,
                    error_message=str(error),
                    recoverable=True,
                )
            )
        except Exception as e:
            logger.exception(f"Failed to publish SubmoduleErrorEvent: {e}")


__all__ = ["SubModule", "CONFIG_STATE_PREFIX"]
