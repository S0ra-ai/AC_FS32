'''
:brief 核心状态模块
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
from typing import Any, Callable, Dict, List, Optional

# 配置模块级 logger
logger = logging.getLogger(__name__)

# 定义观察者回调类型：接收 (key, new_value)
StateObserver = Callable[[str, Any], None]

class StateStore:
    """
    :brief 系统级共享状态仓库
    :desc
        用于跨模块共享“轻量级、稳定的状态快照”。
    
        架构约束：
            1. 系统启动时实例化一次。
            2. 线程安全（多读单写/互斥）。
            3. 仅存储轻量级对象（禁止存储大体量数据）。
            4. 不承载事件流。
    """

    def __init__(self):
        # 核心存储：Key -> Value
        self._data: Dict[str, Any] = {}
        # 观察者存储：Key -> List[Callback]
        self._observers: Dict[str, List[StateObserver]] = {}
        # 读写锁（这里使用 RLock 简化实现，Python 的 GIL 使得读写锁收益有限，RLock 足够安全）
        self._lock = threading.RLock()

    def set(self, key: str, value: Any) -> None:
        """
        
        设置状态值。
        此操作是原子的，并且会触发相应 key 的观察者回调。
        
        Args:
            key (str): 状态键。
            value (Any): 状态值。必须是轻量级对象（如 int, str, dict, dataclass）。
                         严禁存储图像、点云等大数据。
        """
        if not isinstance(key, str):
            logger.error(f"StateStore key must be a string, got {type(key)}")
            raise TypeError("Key must be a string")

        observers_to_notify = []

        with self._lock:
            # 可以在此处添加对 value 类型的检查（如果需要严格限制）
            self._data[key] = value
            
            # 获取需要通知的观察者（拷贝列表以防回调中修改订阅）
            if key in self._observers:
                observers_to_notify = self._observers[key][:]

        # 在锁外执行回调，防止死锁或回调阻塞 StateStore
        for callback in observers_to_notify:
            try:
                callback(key, value)
            except Exception as e:
                # 观察者的错误不应影响 StateStore 的写入
                logger.exception(f"Error in StateStore observer for key '{key}': {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取状态值。
        
        Args:
            key (str): 状态键。
            default (Any, optional): 如果键不存在返回的默认值。默认为 None。
            
        Returns:
            Any: 存储的状态值或默认值。
        """
        with self._lock:
            return self._data.get(key, default)

    def exists(self, key: str) -> bool:
        """
        检查状态键是否存在。
        
        Args:
            key (str): 状态键。
            
        Returns:
            bool: 如果存在返回 True，否则 False。
        """
        with self._lock:
            return key in self._data

    def delete(self, key: str) -> None:
        """
        删除状态。
        
        如果键存在，删除它并通知观察者（值为 None）。
        
        Args:
            key (str): 要删除的状态键。
        """
        observers_to_notify = []
        
        with self._lock:
            if key in self._data:
                del self._data[key]
                if key in self._observers:
                    observers_to_notify = self._observers[key][:]

        # 通知观察者状态已删除（值为 None）
        for callback in observers_to_notify:
            try:
                callback(key, None)
            except Exception as e:
                logger.exception(f"Error in StateStore observer for key '{key}' (delete): {e}")

    def keys(self) -> List[str]:
        """
        获取当前所有状态键的列表。
        
        Returns:
            List[str]: 键列表。
        """
        with self._lock:
            return list(self._data.keys())

    def add_observer(self, key: str, callback: StateObserver) -> None:
        """
        添加状态观察者。
        
        当指定 key 的状态发生变化（set 或 delete）时，回调将被触发。
        
        Args:
            key (str): 要观察的状态键。
            callback (StateObserver): 回调函数，签名需为 (key: str, value: Any) -> None。
        """
        with self._lock:
            if key not in self._observers:
                self._observers[key] = []
            if callback not in self._observers[key]:
                self._observers[key].append(callback)
                logger.debug(f"Added observer for key: {key}")

    def remove_observer(self, key: str, callback: StateObserver) -> None:
        """
        移除状态观察者。
        
        Args:
            key (str): 状态键。
            callback (StateObserver): 要移除的回调函数。
        """
        with self._lock:
            if key in self._observers:
                try:
                    self._observers[key].remove(callback)
                    if not self._observers[key]:
                        del self._observers[key]
                    logger.debug(f"Removed observer for key: {key}")
                except ValueError:
                    pass

# ==========================================
# 使用示例
# ==========================================
if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
    
    print("--- System Booting ---")
    
    # 1. 系统启动时实例化
    global_store = StateStore()
    
    # 2. 定义模块
    class PowerManager:
        """电源管理模块（生产者）"""
        def __init__(self, store: StateStore):
            self.store = store
            
        def update_battery(self, level: int, is_charging: bool):
            # 存储轻量级字典
            state = {"level": level, "charging": is_charging}
            self.store.set("power.battery", state)
            print(f"[Power] Updated battery state: {state}")

    class Dashboard:
        """仪表盘模块（消费者/观察者）"""
        def __init__(self, store: StateStore):
            self.store = store
            # 注册观察者
            self.store.add_observer("power.battery", self.on_battery_change)
            self.store.add_observer("robot.mode", self.on_mode_change)
            
        def on_battery_change(self, key: str, value: Any):
            if value is None:
                print("[Dashboard] Battery info lost!")
            else:
                print(f"[Dashboard] Display update -> Battery: {value['level']}% (Charging: {value['charging']})")

        def on_mode_change(self, key: str, value: Any):
            print(f"[Dashboard] Mode changed to: {value}")

    # 3. 模块初始化
    power_mgr = PowerManager(global_store)
    dashboard = Dashboard(global_store)
    
    # 4. 业务运行
    print("\n--- Runtime ---")
    
    # 设置状态，触发观察者
    power_mgr.update_battery(98, True)
    
    # 直接设置另一个状态
    global_store.set("robot.mode", "AUTONOMOUS")
    
    # 获取状态
    current_mode = global_store.get("robot.mode")
    print(f"Current Mode (Active Get): {current_mode}")
    
    # 检查是否存在
    has_error = global_store.exists("robot.error")
    print(f"Has Error: {has_error}")
    
    # 删除状态
    print("\n--- Deleting State ---")
    global_store.delete("power.battery")
    
    print("\n--- Final Keys ---")
    print(global_store.keys())
