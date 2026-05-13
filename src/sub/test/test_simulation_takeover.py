import sys
import time
import types
import importlib.util
from pathlib import Path

import pytest

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

if "pyaudio" not in sys.modules:

    class _DummyPyAudio:
        def __init__(self, *args, **kwargs):
            pass

    sys.modules["pyaudio"] = types.SimpleNamespace(
        PyAudio=_DummyPyAudio,
        paWASAPI=0,
        paInt16=0,
    )

from config import CONFIG_PATH
from core.ConfigManager import ConfigManager
from core.DataBuffer import DataBuffer
from core.EventBus import EventBus
from core.MonitorAPI import MonitorAPI
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.pub.event.simulation import SimulationModeEnterEvent, SimulationModeExitEvent
from core.pub.states.system import (
    KEY_SYSTEM_EFFECTIVE_PLATFORM,
    KEY_SYSTEM_PHYSICAL_PLATFORM,
    KEY_SYSTEM_PLATFORM,
    KEY_SYSTEM_SIMULATION_MODE,
    KEY_SYSTEM_SIMULATION_PLATFORM,
    PLATFORM_CAR,
    PLATFORM_KEY_TO_CONST,
)
from sub.controller import ChassisController
from sub.controller.events import ChassisMoveEvent, ChassisStopEvent, LEDEvent
from sub.simulation_runtime import SimulationRuntime
from sub.teleop import TeleopController, TeleopEnableEvent

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None


class FakeMotorDriver:
    def __init__(self):
        self.is_open = False
        self.motor_speed_calls = []
        self.servo_calls = []
        self.led_calls = []
        self.rgb_calls = []
        self.buzzer_calls = []

    def open(self):
        self.is_open = True
        return True

    def enable_reception(self, enabled):
        return True

    def set_motor_speed(self, speeds):
        self.motor_speed_calls.append(speeds)

    def pwm_servo_set_position(self, duration, positions):
        self.servo_calls.append((duration, positions))

    def set_buzzer(self, frequency, duration):
        self.buzzer_calls.append((frequency, duration))

    def set_led(self, on):
        self.led_calls.append(("solid", on))

    def set_led_blink(self, on_time, off_time, repeat, led_id):
        self.led_calls.append(("blink", on_time, off_time, repeat, led_id))

    def set_rgb(self, colors):
        self.rgb_calls.append(colors)

    def set_oled_text(self, line, text):
        return None

    def get_imu(self):
        return (0.0, 0.0, 1.0, 0.0, 0.0, 0.0)

    def get_battery(self):
        return 7400


class FakeMainController:
    def __init__(self, state_store, physical_platform=PLATFORM_CAR):
        self.state_store = state_store
        self._platform_type = physical_platform
        self.motor_driver = FakeMotorDriver()
        self.submodules = {}
        self.config_manager = ConfigManager.get_instance()
        self.config_manager.initialize(CONFIG_PATH)

        self.state_store.set(KEY_SYSTEM_SIMULATION_MODE, False)
        self.state_store.set(KEY_SYSTEM_SIMULATION_PLATFORM, "")
        self.state_store.set(KEY_SYSTEM_PLATFORM, physical_platform)
        self.state_store.set(KEY_SYSTEM_PHYSICAL_PLATFORM, physical_platform)
        self.state_store.set(KEY_SYSTEM_EFFECTIVE_PLATFORM, physical_platform)

    def get_platform(self):
        return self._platform_type

    def get_physical_platform(self):
        return self._platform_type

    def get_effective_platform(self):
        if self.state_store.get(KEY_SYSTEM_SIMULATION_MODE, False):
            key = self.state_store.get(KEY_SYSTEM_SIMULATION_PLATFORM, "car")
            return PLATFORM_KEY_TO_CONST.get(key, self._platform_type)
        return self.state_store.get(KEY_SYSTEM_EFFECTIVE_PLATFORM, self._platform_type)

    def get_hal_device(self, device_type):
        if device_type == "motor":
            return self.motor_driver
        return None

    def get_config_manager(self):
        return self.config_manager


def _build_runtime_env():
    event_bus = EventBus()
    state_store = StateStore()
    data_buffer = DataBuffer()
    stream_channel = StreamChannel(name="test")
    controller = FakeMainController(state_store)
    return event_bus, state_store, data_buffer, stream_channel, controller


def test_simulation_runtime_takes_over_effective_platform():
    event_bus, state_store, data_buffer, stream_channel, main = _build_runtime_env()

    runtime = SimulationRuntime(event_bus, state_store, data_buffer, stream_channel)
    runtime.set_main_controller(main)
    runtime.initialize()

    event_bus.publish(SimulationModeEnterEvent(platform_type="car"))
    event_bus.publish(ChassisMoveEvent(linear_speed=0.2, angular_speed=0.1))
    event_bus.publish(LEDEvent(on=True))
    time.sleep(0.15)

    snapshot = runtime.get_state_snapshot()
    assert state_store.get(KEY_SYSTEM_EFFECTIVE_PLATFORM) == PLATFORM_CAR
    assert state_store.get(KEY_SYSTEM_PLATFORM) == PLATFORM_CAR
    assert snapshot["active"] is True
    assert snapshot["platform"] == "car"
    assert snapshot["velocity"]["linear"] == 0.2
    assert snapshot["peripherals"]["led"]["on"] is True

    runtime.shutdown()


def test_simulation_enter_safe_stops_before_mode_becomes_active_and_requires_reenable_on_exit():
    event_bus, state_store, data_buffer, stream_channel, main = _build_runtime_env()
    stop_modes = []
    teleop_modes = []

    runtime = SimulationRuntime(event_bus, state_store, data_buffer, stream_channel)
    runtime.set_main_controller(main)
    runtime.initialize()

    event_bus.subscribe(
        ChassisStopEvent, lambda event: stop_modes.append(state_store.get(KEY_SYSTEM_SIMULATION_MODE, False))
    )
    event_bus.subscribe(TeleopEnableEvent, lambda event: teleop_modes.append(event.enabled))

    event_bus.publish(SimulationModeEnterEvent(platform_type="car"))
    event_bus.publish(SimulationModeExitEvent())

    assert stop_modes[0] is False
    assert teleop_modes[-1] is False
    assert state_store.get("simulation.takeover.active") is False
    assert state_store.get("teleop.real_car_reenable_required") is True
    assert state_store.get("teleop.input_latch_cleared_at", 0) > 0

    runtime.shutdown()


def test_controller_does_not_touch_hardware_in_simulation_mode():
    event_bus, state_store, data_buffer, stream_channel, main = _build_runtime_env()

    runtime = SimulationRuntime(event_bus, state_store, data_buffer, stream_channel)
    runtime.set_main_controller(main)
    runtime.initialize()

    controller = ChassisController(event_bus, state_store, data_buffer, stream_channel)
    controller.set_main_controller(main)
    controller.initialize()

    event_bus.publish(SimulationModeEnterEvent(platform_type="car"))
    main.motor_driver.motor_speed_calls.clear()
    main.motor_driver.servo_calls.clear()
    event_bus.publish(ChassisMoveEvent(linear_speed=0.3, angular_speed=0.2))
    event_bus.publish(ChassisStopEvent())
    time.sleep(0.15)

    assert main.motor_driver.motor_speed_calls == []
    assert main.motor_driver.servo_calls == []
    assert state_store.get("chassis.current_linear_speed") == 0.0
    assert state_store.get("chassis.current_angular_speed") == 0.0

    controller.shutdown()
    runtime.shutdown()


def test_teleop_publishes_stop_when_axes_return_to_zero():
    event_bus, state_store, data_buffer, stream_channel, main = _build_runtime_env()
    received = []

    event_bus.subscribe(
        ChassisMoveEvent, lambda event: received.append(("move", event.linear_speed, event.angular_speed))
    )
    event_bus.subscribe(ChassisStopEvent, lambda event: received.append(("stop", event.emergency)))

    teleop = TeleopController(event_bus, state_store, data_buffer, stream_channel)
    teleop.set_main_controller(main)
    teleop._car_button_mapping = {}
    teleop._sync_platform_mapping(force=True)
    teleop._drive_mode = "stick"
    teleop._max_linear = 0.35
    teleop._max_angular = 1.5
    teleop._speed_scale = 1.0
    teleop._deadzone = 0.1

    teleop._axes["left_y"] = -1.0
    teleop._axes["right_x"] = 0.5
    teleop._process_axes()

    teleop._axes["left_y"] = 0.0
    teleop._axes["right_x"] = 0.0
    teleop._process_axes()

    assert received[0][0] == "move"
    assert received[-1][0] == "stop"


@pytest.mark.skipif(not FASTAPI_AVAILABLE, reason="fastapi not installed")
def test_monitor_api_enter_simulation_updates_effective_platform():
    event_bus, state_store, data_buffer, stream_channel, main = _build_runtime_env()

    runtime = SimulationRuntime(event_bus, state_store, data_buffer, stream_channel)
    runtime.set_main_controller(main)
    runtime.initialize()
    main.submodules["simulation_runtime"] = runtime

    monitor = MonitorAPI(
        event_bus=event_bus,
        state_store=state_store,
        data_buffer=data_buffer,
        channels={},
        main_controller=main,
    )

    result = monitor._enter_simulation({"platform_type": "dog"})
    snapshot = monitor._get_simulation_state()

    assert result["status"] == "ok"
    assert result["platform"] == "car"
    assert state_store.get(KEY_SYSTEM_SIMULATION_MODE) is True
    assert state_store.get(KEY_SYSTEM_SIMULATION_PLATFORM) == "car"
    assert state_store.get(KEY_SYSTEM_EFFECTIVE_PLATFORM) == PLATFORM_CAR
    assert state_store.get(KEY_SYSTEM_PLATFORM) == PLATFORM_CAR
    assert snapshot["effective_platform"] == PLATFORM_CAR
    assert snapshot["physical_platform"] == PLATFORM_CAR

    runtime.shutdown()
