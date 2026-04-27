'''
:brief RES-02 软件看门狗单元测试
:desc
    验证 WatchdogService 心跳超时、持续心跳、注册注销，以及
    EventBus/SubModule 自动心跳集成。

:author k1d
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本（RES-02）
'''
import sys
import threading
import time
import unittest
from dataclasses import dataclass
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.DataBuffer import DataBuffer
from core.EventBus import Event, EventBus
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.WatchdogService import WatchdogService
from core.init.submod import SubModule
from core.pub.event.errors import FatalSubsystemErrorEvent


@dataclass
class WatchdogTestEvent(Event):
    value: int = 0


class DummyModule(SubModule):
    def __init__(self, event_bus, state_store, data_buffer, stream_channel):
        super().__init__(event_bus, state_store, data_buffer, stream_channel)
        self.module_name = "dummy_module"
        self.handled = 0

    def initialize(self, **kwargs) -> None:
        self._initialized = True

    def shutdown(self) -> None:
        self._initialized = False

    def restart(self, **kwargs) -> None:
        self.shutdown()
        self.initialize(**kwargs)

    def on_event(self, event: WatchdogTestEvent) -> None:
        self.handled += event.value


class TestWatchdogService(unittest.TestCase):

    def test_detects_stale_component_and_publishes_fatal_event(self):
        event_bus = EventBus()
        fatal_seen = threading.Event()
        received = []

        def on_fatal(event: FatalSubsystemErrorEvent):
            received.append(event)
            fatal_seen.set()

        event_bus.subscribe(FatalSubsystemErrorEvent, on_fatal)
        service = WatchdogService(
            event_bus,
            enabled=True,
            timeout_seconds=0.05,
            check_interval_seconds=0.01,
        )

        try:
            service.register("stale_module")
            service.start()
            self.assertTrue(fatal_seen.wait(0.5))
            self.assertEqual(received[-1].module, "stale_module")
            self.assertEqual(received[-1].error_code, "RES_WD_TIMEOUT")
        finally:
            service.stop()

    def test_fresh_heartbeat_prevents_fatal_event(self):
        event_bus = EventBus()
        fatal_seen = threading.Event()
        event_bus.subscribe(FatalSubsystemErrorEvent, lambda event: fatal_seen.set())
        service = WatchdogService(
            event_bus,
            enabled=True,
            timeout_seconds=0.08,
            check_interval_seconds=0.01,
        )

        try:
            service.register("fresh_module")
            service.start()
            deadline = time.time() + 0.25
            while time.time() < deadline:
                service.heartbeat("fresh_module")
                time.sleep(0.02)
            self.assertFalse(fatal_seen.is_set())
        finally:
            service.stop()

    def test_unregister_removes_component_from_monitoring(self):
        event_bus = EventBus()
        fatal_seen = threading.Event()
        event_bus.subscribe(FatalSubsystemErrorEvent, lambda event: fatal_seen.set())
        service = WatchdogService(
            event_bus,
            enabled=True,
            timeout_seconds=0.05,
            check_interval_seconds=0.01,
        )

        try:
            service.register("temporary_module")
            service.unregister("temporary_module")
            service.start()
            time.sleep(0.12)
            self.assertFalse(fatal_seen.is_set())
            self.assertNotIn("temporary_module", service.snapshot())
        finally:
            service.stop()

    def test_eventbus_auto_ticks_submodule_handler_owner(self):
        event_bus = EventBus()
        service = WatchdogService(event_bus, enabled=False, timeout_seconds=1.0)
        module = DummyModule(
            event_bus,
            StateStore(),
            DataBuffer(),
            StreamChannel(name="test"),
        )

        class FakeController:
            watchdog_service = service

        module.set_main_controller(FakeController())
        service.register(module.module_name)
        before_ts = module.get_last_heartbeat_ts()
        time.sleep(0.01)

        event_bus.subscribe(WatchdogTestEvent, module.on_event)
        event_bus.publish(WatchdogTestEvent(value=2))

        snapshot = service.snapshot()[module.module_name]
        self.assertEqual(module.handled, 2)
        self.assertGreater(module.get_last_heartbeat_ts(), before_ts)
        self.assertLess(snapshot["age_seconds"], 0.2)


if __name__ == "__main__":
    unittest.main()
