"""
:brief RES-03 三级降级模式测试
:desc 验证系统模式初始化、fatal 计数降级、模式事件和 SAFE 安全停机路径。

:author AI
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本（RES-03）
"""

import sys
import threading
from pathlib import Path
from queue import Queue
from unittest.mock import MagicMock

PROJECT_SRC = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_SRC))

from core.DataBuffer import DataBuffer  # noqa: E402
from core.EventBus import EventBus  # noqa: E402
from core.MainController import MainController  # noqa: E402
from core.StateStore import StateStore  # noqa: E402
from core.StreamChannel import StreamChannel  # noqa: E402
from core.private.states import KEY_MAIN_FATAL_ERROR_COUNT  # noqa: E402
from core.pub.event.errors import FatalSubsystemErrorEvent  # noqa: E402
from core.pub.event.lifecycle import SystemModeChangeEvent  # noqa: E402
from core.pub.states.system import (  # noqa: E402
    KEY_SYSTEM_MODE,
    SYSTEM_MODE_DEGRADED,
    SYSTEM_MODE_NORMAL,
    SYSTEM_MODE_SAFE,
)


class MockMotor:
    def __init__(self):
        self.speed_calls = []
        self.duty_calls = []
        self.watchdog_stopped = False

    def set_motor_speed(self, speeds):
        self.speed_calls.append(speeds)
        return True

    def set_motor_duty(self, duties):
        self.duty_calls.append(duties)
        return True

    def stop_watchdog(self):
        self.watchdog_stopped = True


def _build_controller_shell():
    controller = MainController.__new__(MainController)
    controller.event_bus = EventBus()
    controller.state_store = StateStore()
    controller.data_buffer = DataBuffer()
    controller.channels = {
        "audio_input": StreamChannel("audio_input"),
        "audio_output": StreamChannel("audio_output"),
        "video_stream": StreamChannel("video_stream"),
    }
    controller.logger = MagicMock()
    controller._system_mode = SYSTEM_MODE_NORMAL
    controller._system_mode_lock = threading.RLock()
    controller._safe_mode_enabled = True
    controller._degraded_after_fatal_count = 2
    controller._safe_after_fatal_count = 3
    controller._safe_stop_on_enter = True
    controller._degraded_disabled_modules = {"voice_recognition", "mapping"}
    controller._degraded_disabled_keywords = ("voice", "mapping", "slam")
    controller._safe_allowed_modules = {"logger", "mqtt_client", "communication", "heartbeat"}
    controller._submodule_lock = threading.RLock()
    controller.submodules = {}
    controller.submodule_configs = {}
    controller._fatal_queue = Queue()
    controller.motor_driver = None
    controller._video_enabled = threading.Event()
    controller._audio_in_enabled = threading.Event()
    controller._audio_out_enabled = threading.Event()
    controller.video_enabled = False
    controller.audio_in_enabled = False
    controller.audio_out_enabled = False
    controller.state_store.set(KEY_SYSTEM_MODE, SYSTEM_MODE_NORMAL)
    controller.state_store.set(KEY_MAIN_FATAL_ERROR_COUNT, 0)
    return controller


def test_mode_initializes_normal_state():
    controller = _build_controller_shell()
    assert controller.get_system_mode() == SYSTEM_MODE_NORMAL
    assert controller.state_store.get(KEY_SYSTEM_MODE) == SYSTEM_MODE_NORMAL


def test_fatal_count_transitions_normal_to_degraded_to_safe():
    controller = _build_controller_shell()
    received = []
    controller.event_bus.subscribe(SystemModeChangeEvent, lambda event: received.append(event))

    controller._on_fatal_error(FatalSubsystemErrorEvent(module="asr", message="first"))
    assert controller.get_system_mode() == SYSTEM_MODE_NORMAL

    controller._on_fatal_error(FatalSubsystemErrorEvent(module="asr", message="second"))
    assert controller.get_system_mode() == SYSTEM_MODE_DEGRADED

    controller._on_fatal_error(FatalSubsystemErrorEvent(module="asr", message="third"))
    assert controller.get_system_mode() == SYSTEM_MODE_SAFE
    assert [(event.old_mode, event.new_mode) for event in received] == [
        (SYSTEM_MODE_NORMAL, SYSTEM_MODE_DEGRADED),
        (SYSTEM_MODE_DEGRADED, SYSTEM_MODE_SAFE),
    ]


def test_mode_event_emitted_with_reason_and_source():
    controller = _build_controller_shell()
    received = []
    controller.event_bus.subscribe(SystemModeChangeEvent, lambda event: received.append(event))

    changed = controller._transition_system_mode(
        SYSTEM_MODE_DEGRADED,
        reason="fatal_count:2",
        source="test_case",
    )

    assert changed is True
    assert len(received) == 1
    event = received[0]
    assert event.source == "test_case"
    assert event.old_mode == SYSTEM_MODE_NORMAL
    assert event.new_mode == SYSTEM_MODE_DEGRADED
    assert event.reason == "fatal_count:2"


def test_safe_mode_triggers_motor_safe_stop_mock():
    controller = _build_controller_shell()
    motor = MockMotor()
    controller.motor_driver = motor

    controller._transition_system_mode(SYSTEM_MODE_SAFE, reason="fatal_count:3")

    assert motor.speed_calls[-1] == [[1, 0.0], [2, 0.0], [3, 0.0], [4, 0.0]]
    assert motor.duty_calls[-1] == [[1, 0], [2, 0], [3, 0], [4, 0]]
    assert motor.watchdog_stopped is True


def test_degraded_and_safe_mode_gate_optional_modules():
    controller = _build_controller_shell()

    assert controller._is_module_allowed_in_mode("voice_recognition", SYSTEM_MODE_DEGRADED) is False
    assert controller._is_module_allowed_in_mode("mapping", SYSTEM_MODE_DEGRADED) is False
    assert controller._is_module_allowed_in_mode("controller", SYSTEM_MODE_DEGRADED) is True
    assert controller._is_module_allowed_in_mode("mqtt_client", SYSTEM_MODE_SAFE) is True
    assert controller._is_module_allowed_in_mode("controller", SYSTEM_MODE_SAFE) is False
