"""
:brief RES-07 ResourceGuard 测试
:desc 使用注入式指标 reader 验证阈值告警、模式切换与资源保护动作。

:author AI
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本
"""

import sys
from pathlib import Path

PROJECT_SRC = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_SRC))

from core.EventBus import EventBus  # noqa: E402
from core.ResourceGuard import ResourceGuard  # noqa: E402
from core.StateStore import StateStore  # noqa: E402
from core.pub.event.resource import (  # noqa: E402
    ResourceActionEvent,
    ResourceReturnHomeRequestEvent,
    ResourceWarningEvent,
)
from core.pub.states.resource import (  # noqa: E402
    KEY_RESOURCE_DISK_PERCENT,
    KEY_RESOURCE_LAST_ACTION,
    KEY_RESOURCE_LOG_HEAVY_PAUSED,
    KEY_RESOURCE_MEMORY_PERCENT,
)
from core.pub.states.system import SYSTEM_MODE_DEGRADED, SYSTEM_MODE_SAFE  # noqa: E402


def _build_guard(**overrides):
    bus = EventBus()
    store = StateStore()
    transitions = []

    def transition(mode, reason, source):
        transitions.append((mode, reason, source))
        return True

    cfg = {
        "enabled": True,
        "cpu_temp_degraded_c": 75,
        "cpu_temp_safe_c": 85,
        "memory_warning_percent": 85,
        "disk_warning_percent": 90,
        "battery_low_percent": 15,
        "battery_safe_percent": 8,
        "cleanup_logs_enabled": False,
    }
    cfg.update(overrides.pop("config", {}))
    guard = ResourceGuard(
        bus,
        store,
        config=cfg,
        mode_change_callback=transition,
        cpu_temp_reader=overrides.pop("cpu_temp_reader", lambda: None),
        memory_reader=overrides.pop("memory_reader", lambda: None),
        disk_reader=overrides.pop("disk_reader", lambda: None),
        battery_reader=overrides.pop("battery_reader", lambda: None),
        return_home_available_reader=overrides.pop("return_home_available_reader", lambda: False),
        gc_collect=overrides.pop("gc_collect", lambda: 0),
    )
    return guard, bus, store, transitions


def test_cpu_temperature_degraded_and_safe_transitions():
    guard, bus, _store, transitions = _build_guard(cpu_temp_reader=lambda: 76)
    warnings = []
    bus.subscribe(ResourceWarningEvent, lambda event: warnings.append(event))

    guard.check_once()
    assert transitions[-1] == (SYSTEM_MODE_DEGRADED, "resource_cpu_temp:76.0C", "ResourceGuard")
    assert warnings[-1].resource == "cpu_temp_degraded"

    guard.cpu_temp_reader = lambda: 86
    guard.check_once()
    assert transitions[-1] == (SYSTEM_MODE_SAFE, "resource_cpu_temp:86.0C", "ResourceGuard")
    assert warnings[-1].resource == "cpu_temp_safe"


def test_memory_high_invokes_gc_and_publishes_action():
    calls = []
    guard, bus, store, _transitions = _build_guard(
        memory_reader=lambda: 88,
        gc_collect=lambda: calls.append("gc") or 7,
    )
    actions = []
    bus.subscribe(ResourceActionEvent, lambda event: actions.append(event))

    guard.check_once()

    assert calls == ["gc"]
    assert store.get(KEY_RESOURCE_MEMORY_PERCENT) == 88.0
    assert actions[-1].action == "gc_collect"
    assert actions[-1].detail == "collected=7"

    guard.check_once()
    assert calls == ["gc"]
    assert len(actions) == 1


def test_disk_high_pauses_log_heavy_tasks_and_cleanup_action():
    guard, bus, store, _transitions = _build_guard(disk_reader=lambda: 92)
    guard._cleanup_logs_if_safe = lambda: 3
    actions = []
    bus.subscribe(ResourceActionEvent, lambda event: actions.append(event))

    guard.check_once()

    assert store.get(KEY_RESOURCE_DISK_PERCENT) == 92.0
    assert store.get(KEY_RESOURCE_LOG_HEAVY_PAUSED) is True
    assert store.get(KEY_RESOURCE_LAST_ACTION) == "pause_log_heavy_tasks"
    assert actions[-1].action == "pause_log_heavy_tasks"
    assert actions[-1].detail == "cleanup_deleted=3"

    guard.check_once()
    assert len(actions) == 1


def test_battery_low_requests_return_home_when_available():
    guard, bus, _store, transitions = _build_guard(
        battery_reader=lambda: {"percent": 12, "mv": 10800},
        return_home_available_reader=lambda: True,
    )
    requests = []
    bus.subscribe(ResourceReturnHomeRequestEvent, lambda event: requests.append(event))

    guard.check_once()

    assert len(requests) == 1
    assert requests[0].reason == "battery_low:12.0%"
    assert requests[0].battery_percent == 12.0
    assert transitions == []

    guard.check_once()
    assert len(requests) == 1


def test_battery_low_without_return_home_enters_degraded_and_critical_enters_safe():
    guard, _bus, _store, transitions = _build_guard(battery_reader=lambda: 12)
    guard.check_once()
    assert transitions[-1] == (SYSTEM_MODE_DEGRADED, "resource_battery:12.0%", "ResourceGuard")

    guard.battery_reader = lambda: 5
    guard.check_once()
    assert transitions[-1] == (SYSTEM_MODE_SAFE, "resource_battery:5.0%", "ResourceGuard")
