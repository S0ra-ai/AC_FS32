"""
:brief 子模块重启计数器（滑动时间窗口策略）
:desc
    用于追踪每个子模块在最近 window_seconds 时间窗口内的重启次数。
    与旧的"永不归零累加计数"不同，本类基于时间窗口自动剔除过期记录，
    避免长时间服役后所有模块陆续达到 MAX_RESTART_ATTEMPTS 被永久标 failed。

    线程安全：所有公开方法用 threading.Lock 保护。
    性能：所有操作均为 O(过期条目数)，单次调用通常 < 1ms。

:author k1d
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本（RES-05）
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict


class RestartCounter:
    """
    :brief 滑动窗口重启计数器
    :desc 每个模块名维护一个时间戳 deque，查询/记录时自动淘汰窗口外的旧记录
    """

    def __init__(self, window_seconds: float = 300.0):
        """
        :brief 初始化计数器
        :param window_seconds: 滑动窗口宽度（秒），默认 300s（5 分钟）
        """
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        self._window_seconds = float(window_seconds)
        self._records: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    @property
    def window_seconds(self) -> float:
        """
        :brief 当前窗口宽度（秒）
        """
        return self._window_seconds

    def _evict_expired_locked(self, module_name: str, now: float) -> Deque[float]:
        """
        :brief 在持锁状态下淘汰指定模块的过期记录
        :param module_name: 模块名
        :param now: 当前时间戳
        :return 淘汰后的 deque（即剩余有效记录）
        """
        dq = self._records.get(module_name)
        if dq is None:
            return None  # type: ignore[return-value]
        threshold = now - self._window_seconds
        while dq and dq[0] <= threshold:
            dq.popleft()
        if not dq:
            # 清空后从字典移除，避免长期内存增长
            self._records.pop(module_name, None)
            return None  # type: ignore[return-value]
        return dq

    def record(self, module_name: str) -> int:
        """
        :brief 记录一次重启事件
        :param module_name: 模块名
        :return 当前窗口内累计重启次数（含本次）
        """
        now = time.monotonic()
        with self._lock:
            self._evict_expired_locked(module_name, now)
            dq = self._records[module_name]  # defaultdict 触发新建
            dq.append(now)
            return len(dq)

    def count(self, module_name: str) -> int:
        """
        :brief 查询当前窗口内累计重启次数
        :param module_name: 模块名
        :return 当前窗口内累计重启次数（自动剔除过期记录）
        """
        now = time.monotonic()
        with self._lock:
            dq = self._evict_expired_locked(module_name, now)
            return len(dq) if dq else 0

    def reset(self, module_name: str) -> None:
        """
        :brief 手动清零某模块的窗口计数
        :param module_name: 模块名
        """
        with self._lock:
            self._records.pop(module_name, None)

    def is_exceeded(self, module_name: str, threshold: int) -> bool:
        """
        :brief 判断当前窗口内累计次数是否超过给定阈值
        :param module_name: 模块名
        :param threshold: 阈值（严格大于时返回 True，与旧 attempt > MAX_RESTART_ATTEMPTS 语义一致）
        :return 是否超过阈值
        """
        return self.count(module_name) > threshold

    def snapshot(self) -> Dict[str, int]:
        """
        :brief 导出所有模块当前窗口内的累计重启次数（用于状态上报）
        :return 模块名 -> 累计次数
        """
        now = time.monotonic()
        result: Dict[str, int] = {}
        with self._lock:
            # 拷贝键避免迭代中修改
            for name in list(self._records.keys()):
                dq = self._evict_expired_locked(name, now)
                if dq:
                    result[name] = len(dq)
        return result

    def clear_all(self) -> None:
        """
        :brief 清空所有模块的计数（仅供测试或全局重置使用）
        """
        with self._lock:
            self._records.clear()
