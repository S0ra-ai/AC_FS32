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

:author zzc
:date 2026/01/04
:version 1.0.0
'''
from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore
    from core.DataBuffer import DataBuffer
    from core.StreamChannel import StreamChannel

logger = logging.getLogger(__name__)


class SubModule(ABC):
    '''
    :brief 子模块抽象基类
    
    所有子模块都必须继承此类并实现其抽象方法。
    提供统一的生命周期管理和错误处理机制。
    
    :example 使用示例
        ```python
        class YourModule(SubModule):
            def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
                super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
                self.module_name = "YourModule"
            
            def initialize(self, **kwargs) -> None:
                # 初始化逻辑
                self._initialized = True
            
            def shutdown(self) -> None:
                # 清理逻辑
                self._initialized = False
            
            def restart(self, **kwargs) -> None:
                self.shutdown()
                self.initialize(**kwargs)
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
        :param streamChannel: 流通道，用于实时数据流传输
        '''
        self.eventBus = eventBus
        self.stateStore = stateStore
        self.dataBuffer = dataBuffer
        self.streamChannel = streamChannel
        self._initialized = False
        
        # 模块标识符，子类应该设置此属性
        self.module_name: str = self.__class__.__name__
    
    @abstractmethod
    def initialize(self, **kwargs: Any) -> None:
        '''
        :brief 初始化模块
        
        子类必须实现此方法，执行以下操作：
        1. 加载配置文件
        2. 初始化内部状态
        3. 订阅所需的事件
        4. 设置 self._initialized = True
        
        :param kwargs: 模块特定的初始化参数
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
        
        子类必须实现此方法，通常的实现为：
        1. 调用 shutdown() 关闭模块
        2. 调用 initialize(**kwargs) 重新初始化
        
        :param kwargs: 重启时的初始化参数，如果未提供则使用默认值
        '''
        pass
    
    def is_initialized(self) -> bool:
        '''
        :brief 检查模块是否已初始化
        
        :return: 已初始化返回 True，否则返回 False
        '''
        return self._initialized
    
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
    
    def handle_error(self, error: Exception, fatal: bool = False) -> None:
        '''
        :brief 处理错误
        
        根据错误严重程度进行不同的处理：
        - 普通错误 (fatal=False): 记录日志，模块尝试自行恢复
        - 致命错误 (fatal=True): 记录日志并发布 FatalSubsystemErrorEvent，由主控决定是否重启
        
        :param error: 异常对象
        :param fatal: 是否为致命错误，默认为 False
        
        :example 使用示例
            ```python
            try:
                # 可恢复的操作
                some_operation()
            except Exception as e:
                self.handle_error(e, fatal=False)
                fallback_operation()
            
            try:
                # 关键操作
                critical_operation()
            except Exception as e:
                self.handle_error(e, fatal=True)
                raise
            ```
        '''
        if fatal:
            # 致命错误：记录日志并发布事件让主控处理
            logger.critical(
                f"Fatal error in module {self.module_name}: {error}",
                exc_info=True
            )
            self._publish_fatal_error(error)
        else:
            # 普通错误：记录日志，模块尝试自行恢复
            logger.error(
                f"Error in module {self.module_name}: {error}",
                exc_info=True
            )
    
    def _publish_fatal_error(self, error: Exception) -> None:
        '''
        :brief 发布致命错误事件
        
        向事件总线发布 FatalSubsystemErrorEvent，通知主控模块发生了致命错误。
        主控收到此事件后可能会尝试重启模块。
        
        :param error: 异常对象
        '''
        try:
            from core.pub.event.errors import FatalSubsystemErrorEvent
            
            self.eventBus.publish(
                FatalSubsystemErrorEvent(
                    source=self.module_name,
                    message=str(error),
                    detail=f"Error type: {type(error).__name__}",
                    module=self.module_name,
                )
            )
        except Exception as e:
            logger.exception(f"Failed to publish FatalSubsystemErrorEvent: {e}")


__all__ = ["SubModule"]
