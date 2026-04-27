'''
:brief 核心事件总线模块
:description

:author k1d
:date 2025/12/27
:version 0.1.0
:history
    0.1.0 - 2025/12/27
        :brief First Commit
'''
import logging
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Type, TypeVar

logger = logging.getLogger(__name__)

@dataclass
class Event:
    '''
    :brief 系统事件基类
    :attention 所有具体的业务事件都应继承此类
    
    :attributes
        source (str): 事件来源（模块名或标识符），默认为 "unknown"
        event_id (str): 事件唯一标识符 (UUID)
        timestamp (float): 事件发生的时间戳 (Unix timestamp)
    '''
    source: str = field(default="unknown")
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=time.time)

    def __post_init__(self):
        '''
        :brief 确保基础属性存在
        '''
        if not self.event_id:
            self.event_id = str(uuid.uuid4())
        if not self.timestamp:
            self.timestamp = time.time()

# 定义事件处理函数的类型：接收一个 Event (或其子类) 实例，返回 None
EventVar = TypeVar('EventVar', bound=Event)
EventHandler = Callable[[EventVar], None]

class EventBus:
    '''
    :brief 核心事件总线
    :desc
        负责模块间的事件分发，支持基于类型的订阅和事件继承。
    
    :attention
        架构约束：
            1. 系统启动时实例化一次。
            2. 线程安全。
            3. 异常隔离。
    '''
    DEFAULT_HANDLER_WARNING_BUDGET_MS = 50.0

    def __init__(self):
        # 存储订阅关系：EventClass -> List[Handler]
        # 使用 defaultdict 简化列表初始化
        self._subscribers: Dict[Type[Event], List[EventHandler]] = defaultdict(list)
        # 读写锁，保证线程安全
        self._lock = threading.RLock()
        self._handler_warning_budget_ms = self.DEFAULT_HANDLER_WARNING_BUDGET_MS
        self._handler_diagnostics: List[Dict[str, object]] = []
        self._max_handler_diagnostics = 100

    def subscribe(self, event_type: Type[EventVar], handler: EventHandler) -> None:
        '''
        :brief 订阅特定类型的事件
        
        :args
            event_type (Type[EventVar]): 事件类（必须是 Event 的子类）
            handler (EventHandler): 回调函数，接收一个 Event 实例
        '''
        if not issubclass(event_type, Event):
            logger.warning(f"Attempted to subscribe to non-Event type: {event_type}")
            return

        with self._lock:
            if handler not in self._subscribers[event_type]:
                self._subscribers[event_type].append(handler)
                logger.debug(f"Subscribed {handler.__name__} to {event_type.__name__}")

    def unsubscribe(self, event_type: Type[EventVar], handler: EventHandler) -> None:
        '''
        :brief 取消订阅

        :args
            event_type (Type[EventVar]): 已订阅的事件类
            handler (EventHandler): 已注册的回调函数

        :desc
            1. 查找事件本身类型的订阅者
            2. 查找事件父类的订阅者（支持多态）
            3. 依次执行 handler，互不影响
        '''
        with self._lock:
            if event_type in self._subscribers:
                try:
                    self._subscribers[event_type].remove(handler)
                    logger.debug(f"Unsubscribed {handler.__name__} from {event_type.__name__}")
                    # 如果列表为空，可以选择清理 key，但为了性能也可保留
                    if not self._subscribers[event_type]:
                        del self._subscribers[event_type]
                except ValueError:
                    logger.warning(f"Handler {handler} not found for event {event_type}")

    def get_subscribers(self) -> Dict[Type[Event], List[EventHandler]]:
        '''
        :brief 获取所有事件订阅关系（只读副本）
        :return {事件类型: [处理函数列表]}
        '''
        with self._lock:
            return {et: list(handlers) for et, handlers in self._subscribers.items()}

    def set_handler_warning_budget_ms(self, budget_ms: float) -> None:
        '''
        :brief 设置同步 handler 耗时告警阈值。
        :param budget_ms: 毫秒，必须大于 0
        '''
        if budget_ms <= 0:
            raise ValueError("handler warning budget must be > 0")
        with self._lock:
            self._handler_warning_budget_ms = float(budget_ms)

    def get_handler_diagnostics(self) -> List[Dict[str, object]]:
        '''
        :brief 获取最近的慢 handler 诊断记录。
        :return 诊断记录副本
        '''
        with self._lock:
            return list(self._handler_diagnostics)

    def find_event_class(self, class_name: str) -> Optional[Type[Event]]:
        '''
        :brief 按名称查找事件类型
        :param class_name: 事件类名（如 "ChassisMoveEvent"）
        :return 事件类型，未找到返回 None
        :desc
            优先在已订阅的事件类型中查找；
            如未命中，回退到递归扫描所有 Event 子类。
        '''
        # 1. 优先在已订阅的类型中查找
        with self._lock:
            for et in self._subscribers.keys():
                if et.__name__ == class_name:
                    return et

        # 2. 回退：递归扫描所有 Event 子类
        def _scan(cls):
            for sub in cls.__subclasses__():
                if sub.__name__ == class_name:
                    return sub
                found = _scan(sub)
                if found is not None:
                    return found
            return None

        return _scan(Event)

    def publish(self, event: Event) -> None:
        '''
        :brief 发布事件

            
        :args
            event (Event): 要发布的事件实例
        :desc
            1. 查找事件本身类型的订阅者
            2. 查找事件父类的订阅者（支持多态）
            3. 依次执行 handler，互不影响
        '''
        if not isinstance(event, Event):
            logger.error(f"Attempted to publish invalid event object: {event}")
            return

        event_type = type(event)

        # 获取该事件类的所有父类（MRO），以便支持继承订阅
        # 例如：如果是 ChildEvent，订阅了 ParentEvent 的 handler 也能收到
        mro = event_type.mro()

        handlers_to_call = []

        with self._lock:
            for cls in mro:
                if cls in self._subscribers:
                    # 快照拷贝，避免在锁外迭代时被其他线程修改
                    handlers_to_call.extend(list(self._subscribers[cls]))

        # 去重：如果同一个 handler 订阅了父类和子类，可能会被添加两次
        # 保持顺序的去重
        seen = set()
        unique_handlers = []
        for h in handlers_to_call:
            if h not in seen:
                seen.add(h)
                unique_handlers.append(h)

        # 执行回调
        for handler in unique_handlers:
            handler_start = time.perf_counter()
            try:
                handler(event)
            except Exception as e:
                # 异常隔离：单个 handler 失败不影响其他
                logger.exception(
                    f"Error handling event {event_type.__name__} "
                    f"(ID: {event.event_id}) in {handler.__name__}: {e}"
                )
            finally:
                elapsed_ms = (time.perf_counter() - handler_start) * 1000
                self._record_handler_elapsed(event, handler, elapsed_ms)
                self._auto_tick_handler_owner(handler)

    def _record_handler_elapsed(self, event: Event, handler: EventHandler, elapsed_ms: float) -> None:
        '''
        :brief 记录慢 handler 诊断，不发布事件以避免递归。
        '''
        with self._lock:
            budget_ms = self._handler_warning_budget_ms
        if elapsed_ms <= budget_ms:
            return

        handler_name = getattr(handler, "__name__", repr(handler))
        event_type = type(event).__name__
        diagnostic = {
            "timestamp": time.time(),
            "event_type": event_type,
            "event_id": event.event_id,
            "handler": handler_name,
            "elapsed_ms": round(elapsed_ms, 3),
            "budget_ms": budget_ms,
        }

        with self._lock:
            self._handler_diagnostics.append(diagnostic)
            if len(self._handler_diagnostics) > self._max_handler_diagnostics:
                del self._handler_diagnostics[:len(self._handler_diagnostics) - self._max_handler_diagnostics]

        logger.warning(
            "[EventBus] Handler %s for %s took %.1fms (budget %.1fms)",
            handler_name,
            event_type,
            elapsed_ms,
            budget_ms,
        )

    def _auto_tick_handler_owner(self, handler: EventHandler) -> None:
        '''
        :brief handler 属于 SubModule 时自动上报一次 liveness heartbeat。
        :desc 仅做 O(1) bound-method owner 检查；失败只记录日志，不影响事件分发。
        '''
        owner = getattr(handler, "__self__", None)
        if owner is None:
            return
        if not hasattr(owner, "_last_heartbeat_ts"):
            return
        tick = getattr(owner, "tick_heartbeat", None)
        if not callable(tick):
            tick = getattr(owner, "heartbeat", None)
        if not callable(tick):
            return
        try:
            tick()
        except Exception as exc:
            logger.warning("[EventBus] Auto heartbeat tick failed for %r: %s", owner, exc)

if __name__ == "__main__":
    # 配置日志以便看到输出
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

    # 1. 定义事件
    @dataclass
    class RobotStartedEvent(Event):
        '''机器人启动事件'''
        mode: str = "auto"

    @dataclass
    class EmergencyStopEvent(Event):
        '''急停事件'''
        reason: str = "unknown"

    # 2. 定义订阅者（模块）
    class NavigationModule:
        def __init__(self, bus: EventBus):
            self.bus = bus
            # 依赖注入后，在构造函数中订阅
            self.bus.subscribe(RobotStartedEvent, self.on_robot_start)
            self.bus.subscribe(Event, self.on_any_event) # 订阅基类，接收所有事件

        def on_robot_start(self, event: RobotStartedEvent):
            logger.info(f"[Nav] Robot started in {event.mode} mode. ID: {event.event_id}")

        def on_any_event(self, event: Event):
            logger.info(f"[Nav] Received generic event: {type(event).__name__}")

    class SafetyModule:
        '''
        SafetyModule 处理系统内关键的安全相关事件。
        该模块通过提供的 `EventBus` 订阅急停事件 (`EmergencyStopEvent`)。
        其主要职责是立即对安全违规或急停请求做出反应。
        注意：
            `on_estop` 的当前实现故意引发 `RuntimeError` 以模拟模块崩溃。
            这是为了测试 `EventBus` 系统的健壮性和异常处理能力。
        Args:
            bus (EventBus): 用于订阅事件的事件总线实例。
        '''
        def __init__(self, bus: EventBus):
            self.bus = bus
            self.bus.subscribe(EmergencyStopEvent, self.on_estop)

        def on_estop(self, event: EmergencyStopEvent):
            logger.warning(f"[Safety] EMERGENCY STOP! Reason: {event.reason}")
            # 模拟一个异常，测试健壮性
            raise RuntimeError("Safety module crashed processing estop!")

    # 3. 系统启动流程
    logger.info("--- System Booting ---")
    system_bus = EventBus() # 全局唯一的 bus 实例

    nav = NavigationModule(system_bus)
    safety = SafetyModule(system_bus)

    # 4. 业务运行
    logger.info("\n--- Publishing RobotStartedEvent ---")
    # 导航模块应该收到两次（一次精确订阅，一次基类订阅）
    system_bus.publish(RobotStartedEvent(source="Main", mode="manual"))

    logger.info("\n--- Publishing EmergencyStopEvent ---")
    # 安全模块会抛出异常，但不应影响导航模块收到基类通知
    system_bus.publish(EmergencyStopEvent(source="Hardware", reason="Bumper hit"))
    
    logger.info("\n--- Done ---")
