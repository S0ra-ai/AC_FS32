"""
:brief RES-08 离线模式服务测试
:desc 覆盖超时降级、心跳保活、重连 flush 和本地环形缓冲容量。

:author AI
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本（RES-08）
"""

import sys
import time
from pathlib import Path

PROJECT_SRC = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_SRC))

from core.EventBus import Event, EventBus  # noqa: E402
from core.OfflineModeService import LocalRingBuffer, OfflineModeService  # noqa: E402
from core.StateStore import StateStore  # noqa: E402
from core.pub.event.lifecycle import ConnectivityStatusEvent, OfflineBufferFlushEvent  # noqa: E402
from core.pub.states.system import (  # noqa: E402
    KEY_SYSTEM_CONNECTIVITY,
    KEY_SYSTEM_MODE,
    KEY_SYSTEM_OFFLINE,
    KEY_SYSTEM_OFFLINE_BUFFER_SIZE,
    KEY_SYSTEM_OFFLINE_FLUSH_PENDING,
    SYSTEM_MODE_DEGRADED,
    SYSTEM_MODE_NORMAL,
)


def _build_service(timeout=0.5, flush_hook=None):
    bus = EventBus()
    store = StateStore()
    store.set(KEY_SYSTEM_MODE, SYSTEM_MODE_NORMAL)
    transitions = []

    def transition(mode, reason, source):
        transitions.append((mode, reason, source))
        store.set(KEY_SYSTEM_MODE, mode)
        return True

    service = OfflineModeService(
        bus,
        store,
        enabled=True,
        timeout_seconds=timeout,
        check_interval_seconds=10,
        monitored_channels=("backend", "mqtt", "ws"),
        buffer_max_records=5,
        persist_enabled=False,
        mode_transition_hook=transition,
        flush_hook=flush_hook,
        has_active_fatal_hook=lambda: False,
    )
    service.start()
    return service, bus, store, transitions


def test_timeout_causes_offline_mode():
    service, bus, store, transitions = _build_service(timeout=0.1)
    observed = []
    bus.subscribe(ConnectivityStatusEvent, observed.append)
    try:
        service.check_once(time.monotonic() + 1.0)
        assert store.get(KEY_SYSTEM_OFFLINE) is True
        assert store.get(KEY_SYSTEM_CONNECTIVITY) == "offline"
        assert store.get(KEY_SYSTEM_MODE) == SYSTEM_MODE_DEGRADED
        assert transitions[-1][0] == SYSTEM_MODE_DEGRADED
        assert observed[-1].offline is True
    finally:
        service.stop()


def test_heartbeat_prevents_offline():
    service, _bus, store, transitions = _build_service(timeout=10.0)
    try:
        service.heartbeat("backend", connected=True)
        service.check_once(time.monotonic() + 1.0)
        assert store.get(KEY_SYSTEM_OFFLINE) is False
        assert store.get(KEY_SYSTEM_CONNECTIVITY) == "online"
        assert transitions == []
    finally:
        service.stop()


def test_reconnect_flushes_buffer_and_marks_online():
    flushed = []

    def flush_hook(summary):
        flushed.append(summary)
        return True

    service, bus, store, _transitions = _build_service(timeout=0.1, flush_hook=flush_hook)
    flush_events = []
    bus.subscribe(OfflineBufferFlushEvent, flush_events.append)
    try:
        service.check_once(time.monotonic() + 1.0)
        bus.publish(Event(source="test-offline"))
        assert store.get(KEY_SYSTEM_OFFLINE_BUFFER_SIZE) >= 1

        service.heartbeat("mqtt", connected=True)

        assert store.get(KEY_SYSTEM_OFFLINE) is False
        assert store.get(KEY_SYSTEM_CONNECTIVITY) == "online"
        assert store.get(KEY_SYSTEM_OFFLINE_FLUSH_PENDING) is False
        assert flushed and flushed[-1]["record_count"] >= 1
        assert flush_events[-1].flushed is True
    finally:
        service.stop()


def test_ring_buffer_caps_size():
    buffer = LocalRingBuffer(max_records=3, persist_enabled=False)
    for idx in range(5):
        buffer.append({"idx": idx})

    records = buffer.snapshot()
    assert len(records) == 3
    assert [record["idx"] for record in records] == [2, 3, 4]
    assert buffer.dropped_count == 2
