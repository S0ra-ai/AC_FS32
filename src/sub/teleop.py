'''
:brief 遥控控制子模块
:desc
    提供手柄/摇杆遥控控制功能。支持两种输入源：
    1. USB 手柄 — 通过 Python `inputs` 库读取（优先）
    2. STM32 手柄 — 通过 HAL MotorDriver 的 get_gamepad() 方法读取（备选）

    后台守护线程以可配置频率轮询手柄输入，并将摇杆/按键映射为
    底盘运动事件（ChassisMoveEvent）和外设控制事件。

    按键映射（通用 / 小车平台 — PlayStation 风格 / Xbox 风格）：
        Cross / A   → 紧急停止
        Circle / B  → 蜂鸣器
        Square / X  → LED 开关
        Triangle / Y → RGB 灯开关
        L1 / LB     → 降低速度比例
        R1 / RB     → 提高速度比例
        左摇杆 Y    → 前进/后退
        右摇杆 X    → 转向
        D-pad       → 固定速度移动

    按键映射（小狗平台）：
        Cross / A   → 紧急停止
        Circle / B  → 降低高度（蹲下）
        Square / X  → 提高高度（站起）
        Triangle / Y → 步态切换
        L1 / LB     → 俯仰下（低头）
        R1 / RB     → 俯仰上（抬头）
        Select      → 降低速度比例
        Start       → 提高速度比例
        左摇杆 Y    → 前进/后退
        右摇杆 X    → 转向
        D-pad       → 固定速度移动

:author Hiwonder
:date 2025/01/15
:version 1.5.0
:history
    1.5.0 - 2026/03/23
        :brief Windows手柄支持: pygame(SDL)后端, XInput/DirectInput自动检测
    1.4.0 - 2026/03/27
        :brief 竞速扳机驱动模式(RT=油门/LT=刹车), drive_mode 配置项(trigger|stick)
    1.3.1 - 2026/03/23
        :brief 修复STM32按键映射错位(顺序列表→索引字典), 补全D-pad/扳机轴映射
    1.3.0 - 2026/03/23
        :brief 多手柄类型自动检测(Xbox/ROG/PS/Switch)，GamepadConnected/Disconnected 事件，
               扳机轴(LT/RT)支持
    1.2.0 - 2026/03/22
        :brief 平台感知按键映射：小狗平台增加高度/俯仰/步态控制
    1.1.0 - 2026/03/22
        :brief 修复 STM32 手柄轮询时 enable_reception 未持续调用导致实机无响应
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Optional, Dict, Any, TYPE_CHECKING

from core.EventBus import Event
from core.init.submod import SubModule
from sub.logger import Logger
from sub.controller.events import (
    ChassisMoveEvent,
    ChassisStopEvent,
    BuzzerEvent,
    LEDEvent,
    RGBEvent,
    PuppyActionEvent,
    PuppyGoHomeEvent,
    PuppyStanceEvent,
    PuppyGaitEvent,
)
from core.pub.states.system import PLATFORM_DOG, PLATFORM_CAR, PLATFORM_TEST

# USB 手柄库（可选依赖 — Linux: inputs，Windows: pygame）
try:
    import inputs as _inputs_lib
    HAS_INPUTS_LIB = True
except ImportError:
    _inputs_lib = None  # type: ignore
    HAS_INPUTS_LIB = False

# pygame 手柄库（Windows 跨平台备选）
try:
    import pygame as _pygame_lib
    _pygame_lib.joystick.init()
    HAS_PYGAME = True
except ImportError:
    _pygame_lib = None  # type: ignore
    HAS_PYGAME = False
except Exception:
    _pygame_lib = None  # type: ignore
    HAS_PYGAME = False

if not HAS_INPUTS_LIB and not HAS_PYGAME:
    Logger.get_logger("Teleop").debug("[Deps] inputs/pygame 库均不可用，USB 手柄遥控将禁用")

if TYPE_CHECKING:
    from core.EventBus import EventBus

logger = Logger.get_logger("Teleop")


# ================================================================
# Events
# ================================================================

@dataclass
class TeleopEnableEvent(Event):
    """启用/禁用遥控"""
    enabled: bool = True


@dataclass
class TeleopModeChangeEvent(Event):
    """切换遥控输入源"""
    mode: str = "usb_gamepad"  # "usb_gamepad" | "stm32"


@dataclass
class TeleopSpeedScaleEvent(Event):
    """速度缩放变更通知"""
    scale: float = 0.5


@dataclass
class GamepadConnectedEvent(Event):
    """手柄连接事件"""
    device_name: str = ""          # 设备名称，如 "Xbox Wireless Controller"
    device_type: str = "unknown"   # "xbox" | "ps" | "rog" | "stm32_ps2" | "generic"
    input_mode: str = "none"       # "usb_gamepad" | "stm32" | "none"


@dataclass
class GamepadDisconnectedEvent(Event):
    """手柄断开事件"""
    device_name: str = ""
    device_type: str = "unknown"
    reason: str = ""               # 断开原因


# ================================================================
# States
# ================================================================

'''
遥控是否激活
:type bool
:values True - 遥控激活 | False - 遥控未激活
'''
KEY_TELEOP_ACTIVE = "teleop.active"

'''
遥控输入模式
:type str
:values "usb_gamepad" | "stm32" | "none"
'''
KEY_TELEOP_MODE = "teleop.mode"

'''
速度缩放比例
:type float
:values 0.0 ~ 1.0
'''
KEY_TELEOP_SPEED_SCALE = "teleop.speed_scale"

'''
遥控设备名称
:type str
:values 设备名称字符串，如 "Xbox Controller"
'''
KEY_TELEOP_DEVICE = "teleop.device"

'''
手柄设备类型
:type str
:values "xbox" | "ps" | "rog" | "stm32_ps2" | "generic" | "unknown"
'''
KEY_TELEOP_DEVICE_TYPE = "teleop.device_type"


# ================================================================
# Constants
# ================================================================

# USB 手柄轴名到内部名称的映射
_USB_AXIS_MAP: Dict[str, str] = {
    "ABS_Y": "left_y",      # 左摇杆 Y（前后）
    "ABS_X": "left_x",      # 左摇杆 X
    "ABS_RX": "right_x",    # 右摇杆 X（转向）
    "ABS_RY": "right_y",    # 右摇杆 Y
    "ABS_HAT0X": "hat_x",   # D-pad X
    "ABS_HAT0Y": "hat_y",   # D-pad Y
    "ABS_Z": "lt",           # 左扳机 (Xbox/ROG)
    "ABS_RZ": "rt",          # 右扳机 (Xbox/ROG)
}

# USB 手柄轴最大值（用于归一化）
_USB_AXIS_MAX = 32768

# 扳机轴最大值（Xbox 风格 0-1023，部分手柄 0-255）
_USB_TRIGGER_MAX = 1023

# STM32 手柄轴索引映射（含 D-pad 和扳机）
_STM32_AXIS_MAP = {
    0: "left_x",
    1: "left_y",
    2: "right_x",
    3: "right_y",
    4: "rt",        # R2 扳机 (0.0 或 1.0)
    5: "lt",        # L2 扳机 (0.0 或 1.0)
    6: "hat_x",     # D-pad X
    7: "hat_y",     # D-pad Y
}

# STM32 手柄按键索引映射（PS2 布局，与 motor_driver.get_gamepad() 对应）
_STM32_BUTTON_MAP: Dict[int, str] = {
    0: "BTN_SOUTH",    # Cross (×) / A
    1: "BTN_EAST",     # Circle (○) / B
    3: "BTN_WEST",     # Square (□) / X
    4: "BTN_NORTH",    # Triangle (△) / Y
    6: "BTN_TL",       # L1 / LB
    7: "BTN_TR",       # R1 / RB
    10: "BTN_SELECT",  # Select / Back
    11: "BTN_START",   # Start / Menu
}

# pygame (SDL) 手柄轴索引映射（Xbox 360/One 标准布局）
_PYGAME_AXIS_MAP = {
    0: "left_x",       # 左摇杆 X
    1: "left_y",       # 左摇杆 Y（推上为负）
    2: "lt",           # LT 扳机（-1=松开, 1=按下）
    3: "right_x",      # 右摇杆 X
    4: "right_y",      # 右摇杆 Y
    5: "rt",           # RT 扳机（-1=松开, 1=按下）
}

# pygame 手柄按键索引映射（Xbox 360/One 标准布局）
_PYGAME_BUTTON_MAP: Dict[int, str] = {
    0: "BTN_SOUTH",    # A
    1: "BTN_EAST",     # B
    2: "BTN_WEST",     # X
    3: "BTN_NORTH",    # Y
    4: "BTN_TL",       # LB
    5: "BTN_TR",       # RB
    6: "BTN_SELECT",   # Back / View
    7: "BTN_START",    # Start / Menu
    8: "BTN_THUMBL",   # 左摇杆按下 L3
    9: "BTN_THUMBR",   # 右摇杆按下 R3
}

# RGB 预设颜色（循环切换）
_RGB_COLORS = [
    [(0, 255, 0, 0), (1, 255, 0, 0)],       # 红
    [(0, 0, 255, 0), (1, 0, 255, 0)],        # 绿
    [(0, 0, 0, 255), (1, 0, 0, 255)],        # 蓝
    [(0, 255, 255, 0), (1, 255, 255, 0)],    # 黄
    [(0, 0, 255, 255), (1, 0, 255, 255)],    # 青
    [(0, 0, 0, 0), (1, 0, 0, 0)],            # 关
]


# 手柄类型分类关键字（小写匹配）
_GAMEPAD_TYPE_PATTERNS = {
    "xbox": ["xbox", "x-box", "xinput", "microsoft"],
    "ps": ["playstation", "dualshock", "dualsense", "ps3", "ps4", "ps5", "sony"],
    "rog": ["rog", "asus"],
    "switch": ["nintendo", "switch", "pro controller", "joy-con"],
}


def _classify_gamepad(device_name: str) -> str:
    '''
    :brief 根据设备名称识别手柄类型
    :param device_name: USB HID 报告的设备名称
    :return "xbox" | "ps" | "rog" | "switch" | "generic"
    '''
    name_lower = device_name.lower()
    for gtype, keywords in _GAMEPAD_TYPE_PATTERNS.items():
        for kw in keywords:
            if kw in name_lower:
                return gtype
    return "generic"


# ================================================================
# Main Class
# ================================================================

class TeleopController(SubModule):
    '''
    :brief 遥控控制器
    :desc
        后台线程轮询手柄输入，将摇杆轴映射为底盘运动指令，
        将按键映射为外设控制（蜂鸣器、LED、RGB）和速度缩放。
    '''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "TeleopController"
        self.logger = Logger.get_logger("TeleopController")

        # 平台
        self._platform: int = 0  # PLATFORM_TEST

        # 配置
        self._max_linear: float = 0.35
        self._max_angular: float = 1.5
        self._deadzone: float = 0.1
        self._poll_rate: int = 20
        self._speed_scale: float = 0.5
        self._speed_scale_step: float = 0.1
        self._button_mapping: Dict[str, str] = {}
        self._car_button_mapping: Dict[str, str] = {}
        self._dog_button_mapping: Dict[str, str] = {}
        self._dog_action_list: list = []
        self._dog_action_index: int = -1

        # 四足姿态参数（递增控制）
        self._stance_height: float = -10.0
        self._stance_pitch: float = 0.0
        self._stance_x_shift: float = -0.5
        self._stance_height_step: float = 1.0   # cm
        self._stance_pitch_step: float = 5.0    # 度
        self._stance_x_shift_step: float = 0.5  # cm
        self._stance_height_range: tuple = (-5.0, -15.0)  # (max, min)
        self._stance_pitch_range: tuple = (-30.0, 30.0)    # (min, max)
        self._stance_x_shift_range: tuple = (-2.0, 2.0)    # (min, max)
        self._gait_list: list = ["fast", "slow", "trot", "walk", "amble", "crawl"]
        self._gait_index: int = 0

        # 输入状态
        self._axes: Dict[str, float] = {
            "left_x": 0.0, "left_y": 0.0,
            "right_x": 0.0, "right_y": 0.0,
            "hat_x": 0.0, "hat_y": 0.0,
            "lt": 0.0, "rt": 0.0,
        }
        self._buttons: Dict[str, bool] = {}
        self._prev_buttons: Dict[str, bool] = {}

        # 外设切换状态
        self._led_on: bool = False
        self._rgb_index: int = 0
        self._motion_active: bool = False

        # 线程控制
        self._poll_thread: Optional[threading.Thread] = None
        self._running: bool = False

        # 输入模式
        self._input_mode: str = "none"  # "usb_gamepad" | "pygame" | "stm32" | "none"
        self._usb_gamepad = None  # inputs.InputDevice
        self._pygame_joystick = None  # pygame.joystick.Joystick
        self._device_type: str = "unknown"  # 手柄类型
        self._device_name: str = ""  # 设备名称
        self._drive_mode: str = "trigger"  # "trigger" | "stick"

    # ================================================================
    # 生命周期
    # ================================================================

    def initialize(self, **kwargs) -> None:
        '''
        :brief 初始化遥控模块
        :desc 加载配置、检测平台和输入源、订阅事件、启动轮询线程。
              根据平台类型自动切换按键映射方案（小车=外设控制，小狗=姿态控制）。
        '''
        # 检测平台类型
        try:
            self._platform = self.get_effective_platform()
        except Exception:
            self._platform = PLATFORM_TEST

        # 默认按键映射（小车/测试平台：外设控制）
        default_car_mapping = {
            "emergency_stop": "BTN_SOUTH",
            "buzzer": "BTN_EAST",
            "led_toggle": "BTN_WEST",
            "rgb_toggle": "BTN_NORTH",
            "speed_down": "BTN_TL",
            "speed_up": "BTN_TR",
        }

        # 四足按键映射（小狗平台：姿态+运动控制）
        default_dog_mapping = {
            "emergency_stop": "BTN_SOUTH",
            "height_down": "BTN_EAST",
            "height_up": "BTN_WEST",
            "gait_cycle": "BTN_NORTH",
            "pitch_down": "BTN_TL",
            "pitch_up": "BTN_TR",
            "speed_down": "BTN_SELECT",
            "speed_up": "BTN_START",
            "go_home": "BTN_THUMBL",
            "action_cycle": "BTN_THUMBR",
        }

        config = self._load_config("teleop", overrides=kwargs, defaults={
            "enabled": True,
            "input_source": "auto",
            "drive_mode": "trigger",
            "max_linear_speed": 0.35,
            "max_angular_speed": 1.5,
            "deadzone": 0.1,
            "poll_rate": 20,
            "speed_scale_step": 0.1,
            "initial_speed_scale": 0.5,
            "button_mapping": default_car_mapping,
            "button_mapping_dog": default_dog_mapping,
            "dog_actions": [],
            "stance": {
                "height_step": 1.0,
                "pitch_step": 5.0,
                "x_shift_step": 0.5,
                "height_range": [-5.0, -15.0],
                "pitch_range": [-30.0, 30.0],
                "x_shift_range": [-2.0, 2.0],
                "initial_height": -10.0,
                "initial_pitch": 0.0,
                "initial_x_shift": -0.5,
            },
            "gaits": ["fast", "slow", "trot", "walk", "amble", "crawl"],
        })

        self._max_linear = float(config.get("max_linear_speed", 0.35))
        self._max_angular = float(config.get("max_angular_speed", 1.5))
        self._deadzone = float(config.get("deadzone", 0.1))
        self._poll_rate = int(config.get("poll_rate", 20))
        self._speed_scale = float(config.get("initial_speed_scale", 0.5))
        self._speed_scale_step = float(config.get("speed_scale_step", 0.1))
        self._drive_mode = config.get("drive_mode", "trigger")
        self._car_button_mapping = config.get("button_mapping", default_car_mapping)
        self._dog_button_mapping = config.get("button_mapping_dog", default_dog_mapping)
        self._dog_action_list = list(config.get("dog_actions", []))
        self._dog_action_index = -1

        # 加载四足姿态参数
        stance = config.get("stance", {})
        self._stance_height_step = float(stance.get("height_step", 1.0))
        self._stance_pitch_step = float(stance.get("pitch_step", 5.0))
        self._stance_x_shift_step = float(stance.get("x_shift_step", 0.5))
        h_range = stance.get("height_range", [-5.0, -15.0])
        self._stance_height_range = (h_range[0], h_range[1])
        p_range = stance.get("pitch_range", [-30.0, 30.0])
        self._stance_pitch_range = (p_range[0], p_range[1])
        x_range = stance.get("x_shift_range", [-2.0, 2.0])
        self._stance_x_shift_range = (x_range[0], x_range[1])
        self._stance_height = float(stance.get("initial_height", -10.0))
        self._stance_pitch = float(stance.get("initial_pitch", 0.0))
        self._stance_x_shift = float(stance.get("initial_x_shift", -0.5))
        self._gait_list = config.get("gaits", ["fast", "slow", "trot", "walk", "amble", "crawl"])
        self._gait_index = 0

        self._btn_to_action: Dict[str, str] = {}
        self._sync_platform_mapping(force=True)

        # 订阅事件
        self.subscribe_events()

        # 检测输入源
        input_source = config.get("input_source", "auto")
        self._detect_input_source(input_source)

        # 更新状态
        self.stateStore.set(KEY_TELEOP_SPEED_SCALE, self._speed_scale)
        self.stateStore.set(KEY_TELEOP_MODE, self._input_mode)
        self.stateStore.set("teleop.last_command", "--")

        if self._input_mode != "none":
            self._start_poll_thread()
            self.stateStore.set(KEY_TELEOP_ACTIVE, True)
            self.logger.info(f"[Init] 遥控初始化完成, 输入源: {self._input_mode}, 平台: {self._platform}")
        else:
            self.stateStore.set(KEY_TELEOP_ACTIVE, False)
            self.logger.warning("[Init] 未检测到手柄设备，遥控处于非激活状态")

        self._initialized = True

    def shutdown(self) -> None:
        '''
        :brief 关闭遥控模块
        :desc 停止轮询线程、取消事件订阅、发送停止指令
        '''
        self.logger.info("[Shutdown] 正在关闭遥控模块...")
        self._running = False

        if self._poll_thread and self._poll_thread.is_alive():
            self._poll_thread.join(timeout=2.0)

        # 释放 pygame 手柄资源
        if self._pygame_joystick is not None:
            try:
                self._pygame_joystick.quit()
            except Exception:
                pass
            self._pygame_joystick = None

        # 发送停止指令确保底盘停止
        try:
            self._motion_active = False
            self.eventBus.publish(ChassisStopEvent(source=self.module_name))
        except Exception as e:
            self.logger.warning(f"[Teleop] 发布停止事件异常: {e}")

        self.unsubscribe_events()
        self.stateStore.set(KEY_TELEOP_ACTIVE, False)
        self._initialized = False
        self.logger.info("[Shutdown] 遥控模块已关闭")

    def restart(self, **kwargs) -> None:
        '''
        :brief 重启遥控模块
        '''
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    # ================================================================
    # 事件订阅
    # ================================================================

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(TeleopEnableEvent, self._on_teleop_enable)
        self.eventBus.subscribe(TeleopModeChangeEvent, self._on_mode_change)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(TeleopEnableEvent, self._on_teleop_enable)
        self.eventBus.unsubscribe(TeleopModeChangeEvent, self._on_mode_change)

    # ================================================================
    # 事件处理
    # ================================================================

    def _on_teleop_enable(self, event: TeleopEnableEvent) -> None:
        '''
        :brief 处理遥控启用/禁用事件
        '''
        if event.enabled and not self._running:
            if self._input_mode == "none":
                self._detect_input_source("auto")
            if self._input_mode != "none":
                self._start_poll_thread()
                self.stateStore.set(KEY_TELEOP_ACTIVE, True)
                self.logger.info("[Event] 遥控已启用")
            else:
                self.logger.warning("[Event] 无可用手柄设备，无法启用遥控")
        elif not event.enabled and self._running:
            self._running = False
            if self._poll_thread and self._poll_thread.is_alive():
                self._poll_thread.join(timeout=2.0)
            self._motion_active = False
            self.eventBus.publish(ChassisStopEvent(source=self.module_name))
            self.stateStore.set(KEY_TELEOP_ACTIVE, False)
            self.logger.info("[Event] 遥控已禁用")

    def _on_mode_change(self, event: TeleopModeChangeEvent) -> None:
        '''
        :brief 处理输入模式切换事件
        '''
        was_running = self._running
        if was_running:
            self._running = False
            if self._poll_thread and self._poll_thread.is_alive():
                self._poll_thread.join(timeout=2.0)

        self._detect_input_source(event.mode)
        self.stateStore.set(KEY_TELEOP_MODE, self._input_mode)

        if was_running and self._input_mode != "none":
            self._start_poll_thread()
            self.logger.info(f"[Event] 已切换输入源: {self._input_mode}")

    def _sync_platform_mapping(self, force: bool = False) -> None:
        try:
            platform = self.get_effective_platform()
        except Exception:
            platform = PLATFORM_TEST

        if not force and platform == self._platform:
            return

        self._platform = platform
        if self._platform == PLATFORM_DOG:
            self._button_mapping = dict(self._dog_button_mapping)
            self.logger.info("[Teleop] 生效平台切换为小狗，使用四足映射")
        else:
            self._button_mapping = dict(self._car_button_mapping)
            self.logger.info("[Teleop] 生效平台切换为小车/测试，使用底盘映射")

        self._btn_to_action = {v: k for k, v in self._button_mapping.items()}

    # ================================================================
    # 输入源检测
    # ================================================================

    def _detect_input_source(self, preference: str) -> None:
        '''
        :brief 检测可用的输入源
        :param preference: "auto" | "usb_gamepad" | "stm32"
        :desc 优先级: inputs(Linux) → pygame(Windows/跨平台) → STM32
        '''
        self._usb_gamepad = None
        self._pygame_joystick = None
        self._input_mode = "none"

        if preference in ("auto", "usb_gamepad"):
            if self._try_usb_gamepad():
                return
            if self._try_pygame_gamepad():
                return

        if preference in ("auto", "stm32"):
            if self._try_stm32_gamepad():
                return

        if preference not in ("auto", "usb_gamepad", "stm32"):
            self.logger.warning(f"[Detect] 未知输入源: {preference}，回退到自动检测")
            if self._try_usb_gamepad():
                return
            if self._try_pygame_gamepad():
                return
            self._try_stm32_gamepad()

    def _try_usb_gamepad(self) -> bool:
        '''
        :brief 尝试连接 USB 手柄，识别类型并发布连接事件
        :return True 如果成功
        '''
        if not HAS_INPUTS_LIB:
            self.logger.debug("[Detect] inputs 库未安装，跳过 USB 手柄检测")
            return False
        try:
            gamepads = _inputs_lib.devices.gamepads
            if gamepads:
                self._usb_gamepad = gamepads[0]
                self._input_mode = "usb_gamepad"
                device_name = getattr(self._usb_gamepad, 'name', 'Unknown')
                device_type = _classify_gamepad(device_name)
                self._device_name = device_name
                self._device_type = device_type
                self.stateStore.set(KEY_TELEOP_DEVICE, device_name)
                self.stateStore.set(KEY_TELEOP_DEVICE_TYPE, device_type)
                self.logger.info(
                    f"[Detect] 检测到 USB 手柄: {device_name} "
                    f"(类型: {device_type}, 协议: USB HID)"
                )
                # 列出其他已连接的手柄
                if len(gamepads) > 1:
                    for i, gp in enumerate(gamepads[1:], 2):
                        name = getattr(gp, 'name', 'Unknown')
                        self.logger.info(f"[Detect]   第 {i} 个手柄: {name} (未使用)")
                # 发布连接事件
                self.eventBus.publish(GamepadConnectedEvent(
                    source=self.module_name,
                    device_name=device_name,
                    device_type=device_type,
                    input_mode="usb_gamepad",
                ))
                return True
            else:
                self.logger.debug("[Detect] 未检测到 USB 手柄")
        except Exception as e:
            self.logger.debug(f"[Detect] USB 手柄检测失败: {e}")
        return False

    def _try_pygame_gamepad(self) -> bool:
        '''
        :brief 尝试通过 pygame (SDL) 检测手柄（Windows/跨平台备选）
        :return True 如果成功
        '''
        if not HAS_PYGAME:
            self.logger.debug("[Detect] pygame 库未安装，跳过 SDL 手柄检测")
            return False
        try:
            # 重新扫描设备
            _pygame_lib.joystick.quit()
            _pygame_lib.joystick.init()
            count = _pygame_lib.joystick.get_count()
            if count == 0:
                self.logger.debug("[Detect] pygame 未检测到手柄设备")
                return False

            js = _pygame_lib.joystick.Joystick(0)
            js.init()
            self._pygame_joystick = js
            self._input_mode = "pygame"
            device_name = js.get_name()
            device_type = _classify_gamepad(device_name)
            self._device_name = device_name
            self._device_type = device_type
            self.stateStore.set(KEY_TELEOP_DEVICE, device_name)
            self.stateStore.set(KEY_TELEOP_DEVICE_TYPE, device_type)
            self.logger.info(
                f"[Detect] 检测到手柄(SDL): {device_name} "
                f"(类型: {device_type}, axes={js.get_numaxes()}, "
                f"btns={js.get_numbuttons()}, hats={js.get_numhats()})"
            )
            # 列出其他手柄
            for i in range(1, count):
                other = _pygame_lib.joystick.Joystick(i)
                self.logger.info(f"[Detect]   第 {i+1} 个手柄: {other.get_name()} (未使用)")
            # 发布连接事件
            self.eventBus.publish(GamepadConnectedEvent(
                source=self.module_name,
                device_name=device_name,
                device_type=device_type,
                input_mode="pygame",
            ))
            return True
        except Exception as e:
            self.logger.debug(f"[Detect] pygame 手柄检测失败: {e}")
        return False

    def _try_stm32_gamepad(self) -> bool:
        '''
        :brief 尝试通过 STM32 HAL 获取手柄数据
        :return True 如果成功
        '''
        motor = self.get_hal_device("motor")
        if motor is None:
            self.logger.debug("[Detect] MotorDriver HAL 不可用，跳过 STM32 手柄检测")
            return False
        try:
            motor.enable_reception(True)
            data = motor.get_gamepad()
            if data is not None:
                self._input_mode = "stm32"
                self._device_name = "STM32 PS2 Gamepad"
                self._device_type = "stm32_ps2"
                self.stateStore.set(KEY_TELEOP_DEVICE, self._device_name)
                self.stateStore.set(KEY_TELEOP_DEVICE_TYPE, self._device_type)
                self.logger.info(
                    "[Detect] 检测到 STM32 手柄 (类型: PS2, 协议: STM32 串口)"
                )
                self.eventBus.publish(GamepadConnectedEvent(
                    source=self.module_name,
                    device_name=self._device_name,
                    device_type=self._device_type,
                    input_mode="stm32",
                ))
                return True
            else:
                self.logger.debug("[Detect] STM32 手柄无数据")
        except Exception as e:
            self.logger.debug(f"[Detect] STM32 手柄检测失败: {e}")
        return False

    # ================================================================
    # 轮询线程
    # ================================================================

    def _start_poll_thread(self) -> None:
        '''
        :brief 启动手柄输入轮询线程
        '''
        self._running = True
        self._poll_thread = threading.Thread(
            target=self._poll_loop,
            name="teleop-poll",
            daemon=True,
        )
        self._poll_thread.start()

    def _poll_loop(self) -> None:
        '''
        :brief 手柄输入轮询主循环
        :desc 按配置频率读取手柄数据并处理
        '''
        interval = 1.0 / self._poll_rate
        self.logger.info(f"[Poll] 轮询线程启动, 频率: {self._poll_rate}Hz, 模式: {self._input_mode}")

        while self._running:
            loop_start = time.monotonic()
            try:
                self._sync_platform_mapping()
                if self._input_mode == "usb_gamepad":
                    self._poll_usb_gamepad()
                elif self._input_mode == "pygame":
                    self._poll_pygame_gamepad()
                elif self._input_mode == "stm32":
                    self._poll_stm32_gamepad()

                self._process_axes()
                self._process_buttons()

            except Exception as e:
                self.logger.error(f"[Poll] 轮询异常: {e}")
                # 输入设备断开时停止
                if "No gamepad" in str(e) or "FileNotFoundError" in str(type(e).__name__) \
                   or "disconnected" in str(e).lower() or "Joystick" in str(e):
                    self.logger.warning(
                        f"[Poll] 手柄连接断开: {self._device_name} ({self._device_type})"
                    )
                    self._running = False
                    self.stateStore.set(KEY_TELEOP_ACTIVE, False)
                    self.stateStore.set(KEY_TELEOP_MODE, "none")
                    self.stateStore.set(KEY_TELEOP_DEVICE_TYPE, "unknown")
                    self._motion_active = False
                    self.eventBus.publish(ChassisStopEvent(source=self.module_name))
                    self.eventBus.publish(GamepadDisconnectedEvent(
                        source=self.module_name,
                        device_name=self._device_name,
                        device_type=self._device_type,
                        reason=str(e),
                    ))
                    self._device_type = "unknown"
                    self._device_name = ""
                    break

            elapsed = time.monotonic() - loop_start
            sleep_time = interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

        self.logger.info("[Poll] 轮询线程退出")

    # ================================================================
    # USB 手柄输入
    # ================================================================

    def _poll_usb_gamepad(self) -> None:
        '''
        :brief 读取 USB 手柄输入事件
        :desc 使用 inputs 库的非阻塞读取，处理轴和按键事件
        '''
        if self._usb_gamepad is None:
            return

        try:
            events = self._usb_gamepad.read()
        except Exception:
            # read() 可能抛异常表示无新事件
            return

        for event in events:
            if event.ev_type == "Absolute":
                axis_name = _USB_AXIS_MAP.get(event.code)
                if axis_name:
                    if event.code in ("ABS_HAT0X", "ABS_HAT0Y"):
                        # D-pad 值已经是 -1, 0, 1
                        self._axes[axis_name] = float(event.state)
                    elif event.code in ("ABS_Z", "ABS_RZ"):
                        # 扳机归一化到 0.0 ~ 1.0
                        self._axes[axis_name] = event.state / _USB_TRIGGER_MAX
                    else:
                        # 摇杆归一化到 -1.0 ~ 1.0
                        self._axes[axis_name] = event.state / _USB_AXIS_MAX

            elif event.ev_type == "Key":
                btn_name = event.code  # e.g. "BTN_SOUTH"
                is_pressed = event.state == 1
                self._prev_buttons[btn_name] = self._buttons.get(btn_name, False)
                self._buttons[btn_name] = is_pressed

    # ================================================================
    # pygame (SDL) 手柄输入
    # ================================================================

    def _poll_pygame_gamepad(self) -> None:
        '''
        :brief 读取 pygame 手柄输入
        :desc 通过 SDL 直接读取轴/按键/十字键状态，适用于 Windows XInput/DirectInput
        '''
        js = self._pygame_joystick
        if js is None:
            return

        # 处理 pygame 事件队列以更新内部状态
        try:
            for event in _pygame_lib.event.get():
                if event.type == _pygame_lib.JOYDEVICEREMOVED:
                    raise RuntimeError("Joystick disconnected")
        except _pygame_lib.error:
            # 事件系统可能未完全初始化，尝试 pump
            try:
                _pygame_lib.event.pump()
            except Exception:
                pass

        try:
            # 读取摇杆轴
            num_axes = js.get_numaxes()
            for idx, axis_name in _PYGAME_AXIS_MAP.items():
                if idx < num_axes:
                    raw = js.get_axis(idx)
                    if axis_name in ("lt", "rt"):
                        # 扳机归一化: SDL 返回 -1(松开)~1(按下) → 内部 0.0~1.0
                        self._axes[axis_name] = (raw + 1.0) / 2.0
                    else:
                        self._axes[axis_name] = raw

            # 读取按键
            num_buttons = js.get_numbuttons()
            for idx, btn_name in _PYGAME_BUTTON_MAP.items():
                if idx < num_buttons:
                    is_pressed = bool(js.get_button(idx))
                    self._prev_buttons[btn_name] = self._buttons.get(btn_name, False)
                    self._buttons[btn_name] = is_pressed

            # 读取十字键 (D-pad)
            if js.get_numhats() > 0:
                hat = js.get_hat(0)
                self._axes["hat_x"] = float(hat[0])
                # pygame hat Y: up=1, down=-1; 内部 hat_y: up=-1, down=1
                self._axes["hat_y"] = float(-hat[1])
        except _pygame_lib.error as e:
            raise RuntimeError(f"Joystick read error: {e}")

    # ================================================================
    # STM32 手柄输入
    # ================================================================

    def _poll_stm32_gamepad(self) -> None:
        '''
        :brief 读取 STM32 手柄数据
        :desc 通过 HAL MotorDriver.get_gamepad() 获取 (axes, buttons)。
              按键使用索引映射（非顺序），与 motor_driver 的 PS2 布局对应。
        '''
        motor = self.get_hal_device("motor")
        if motor is None:
            return

        # 确保接收功能始终开启（防止标志被重置后静默失败）
        motor.enable_reception(True)

        data = motor.get_gamepad()
        if data is None:
            return

        axes, buttons = data

        # 映射轴（含 D-pad 和扳机）
        for idx, name in _STM32_AXIS_MAP.items():
            if idx < len(axes):
                self._axes[name] = float(axes[idx])

        # 映射按键（使用索引映射，跳过空位）
        for idx, btn_name in _STM32_BUTTON_MAP.items():
            if idx < len(buttons):
                is_pressed = bool(buttons[idx])
                self._prev_buttons[btn_name] = self._buttons.get(btn_name, False)
                self._buttons[btn_name] = is_pressed

    # ================================================================
    # 轴处理 → 底盘运动
    # ================================================================

    def _process_axes(self) -> None:
        '''
        :brief 处理摇杆轴数据，发布底盘运动事件
        :desc
            支持两种驱动模式：
            - trigger（竞速）: RT=前进, LT=后退/刹车, 左摇杆X=转向
            - stick（摇杆）: 左摇杆Y=前进/后退, 右摇杆X=转向
            D-pad 始终可作为固定速度覆盖。
        '''
        if self._drive_mode == "trigger":
            # 竞速模式：RT - LT = 线速度（0~1 各自），左摇杆 X = 转向
            rt = self._axes.get("rt", 0.0)
            lt = self._axes.get("lt", 0.0)
            raw_linear = rt - lt
            raw_angular = self._axes.get("left_x", 0.0)
        else:
            # 摇杆模式：左摇杆 Y → 前进/后退（推上为负），右摇杆 X → 转向
            raw_linear = -self._axes.get("left_y", 0.0)
            raw_angular = self._axes.get("right_x", 0.0)

        # D-pad 覆盖（固定速度移动）
        hat_y = self._axes.get("hat_y", 0.0)
        hat_x = self._axes.get("hat_x", 0.0)
        if abs(hat_y) > 0.5:
            raw_linear = -hat_y
        if abs(hat_x) > 0.5:
            raw_angular = hat_x

        # 死区过滤
        if abs(raw_linear) < self._deadzone:
            raw_linear = 0.0
        if abs(raw_angular) < self._deadzone:
            raw_angular = 0.0

        # 摇杆回中时主动发送停止，避免保留上一条速度指令
        if raw_linear == 0.0 and raw_angular == 0.0:
            if self._motion_active:
                self._motion_active = False
                self.stateStore.set("teleop.last_command", "stop")
                self.eventBus.publish(ChassisStopEvent(source=self.module_name))
            return

        # 缩放
        linear_speed = raw_linear * self._max_linear * self._speed_scale
        angular_speed = raw_angular * self._max_angular * self._speed_scale

        # 限幅
        linear_speed = max(-self._max_linear, min(self._max_linear, linear_speed))
        angular_speed = max(-self._max_angular, min(self._max_angular, angular_speed))

        self.eventBus.publish(ChassisMoveEvent(
            source=self.module_name,
            linear_speed=linear_speed,
            angular_speed=angular_speed,
        ))
        self._motion_active = True
        self.stateStore.set(
            "teleop.last_command",
            f"move({linear_speed:.3f},{angular_speed:.3f})",
        )

    # ================================================================
    # 按键处理
    # ================================================================

    def _process_buttons(self) -> None:
        '''
        :brief 处理按键事件
        :desc 检测按键按下边沿（rising edge），触发对应动作
        '''
        for btn_name, is_pressed in self._buttons.items():
            was_pressed = self._prev_buttons.get(btn_name, False)

            # 仅在按下瞬间触发（上升沿）
            if is_pressed and not was_pressed:
                action = self._btn_to_action.get(btn_name)
                if action:
                    self._handle_button_action(action)

    def _handle_button_action(self, action: str) -> None:
        '''
        :brief 执行按键动作
        :param action: 动作名称
        '''
        if action == "emergency_stop":
            self.logger.info("[Button] 紧急停止")
            self._motion_active = False
            self.stateStore.set("teleop.last_command", "emergency_stop")
            self.eventBus.publish(ChassisStopEvent(
                source=self.module_name,
                emergency=True,
            ))

        elif action == "buzzer":
            self.logger.debug("[Button] 蜂鸣器")
            self.stateStore.set("teleop.last_command", "buzzer")
            self.eventBus.publish(BuzzerEvent(
                source=self.module_name,
                frequency=2500,
                duration=0.1,
            ))

        elif action == "led_toggle":
            self._led_on = not self._led_on
            self.logger.debug(f"[Button] LED {'开' if self._led_on else '关'}")
            self.stateStore.set("teleop.last_command", f"led:{int(self._led_on)}")
            self.eventBus.publish(LEDEvent(
                source=self.module_name,
                on=self._led_on,
            ))

        elif action == "rgb_toggle":
            self._rgb_index = (self._rgb_index + 1) % len(_RGB_COLORS)
            colors = _RGB_COLORS[self._rgb_index]
            self.logger.debug(f"[Button] RGB 切换 → 颜色组 {self._rgb_index}")
            self.stateStore.set("teleop.last_command", f"rgb:{self._rgb_index}")
            self.eventBus.publish(RGBEvent(
                source=self.module_name,
                colors=colors,
            ))

        elif action == "speed_down":
            old = self._speed_scale
            self._speed_scale = max(0.1, self._speed_scale - self._speed_scale_step)
            self._speed_scale = round(self._speed_scale, 2)
            self.stateStore.set(KEY_TELEOP_SPEED_SCALE, self._speed_scale)
            self.stateStore.set("teleop.last_command", f"speed:{self._speed_scale:.2f}")
            self.logger.info(f"[Button] 速度比例: {old:.2f} → {self._speed_scale:.2f}")
            self.eventBus.publish(TeleopSpeedScaleEvent(
                source=self.module_name,
                scale=self._speed_scale,
            ))

        elif action == "speed_up":
            old = self._speed_scale
            self._speed_scale = min(1.0, self._speed_scale + self._speed_scale_step)
            self._speed_scale = round(self._speed_scale, 2)
            self.stateStore.set(KEY_TELEOP_SPEED_SCALE, self._speed_scale)
            self.stateStore.set("teleop.last_command", f"speed:{self._speed_scale:.2f}")
            self.logger.info(f"[Button] 速度比例: {old:.2f} → {self._speed_scale:.2f}")
            self.eventBus.publish(TeleopSpeedScaleEvent(
                source=self.module_name,
                scale=self._speed_scale,
            ))

        # ── 四足姿态控制 ──

        elif action == "height_up":
            h_max, h_min = self._stance_height_range
            old = self._stance_height
            self._stance_height = max(h_min, min(h_max, self._stance_height + self._stance_height_step))
            self.logger.info(f"[Button] 高度: {old:.1f} → {self._stance_height:.1f} cm")
            self.stateStore.set("teleop.last_command", "dog:height_up")
            self._publish_stance()

        elif action == "height_down":
            h_max, h_min = self._stance_height_range
            old = self._stance_height
            self._stance_height = max(h_min, min(h_max, self._stance_height - self._stance_height_step))
            self.logger.info(f"[Button] 高度: {old:.1f} → {self._stance_height:.1f} cm")
            self.stateStore.set("teleop.last_command", "dog:height_down")
            self._publish_stance()

        elif action == "pitch_up":
            p_min, p_max = self._stance_pitch_range
            old = self._stance_pitch
            self._stance_pitch = max(p_min, min(p_max, self._stance_pitch + self._stance_pitch_step))
            self.logger.info(f"[Button] 俯仰: {old:.1f} → {self._stance_pitch:.1f} 度")
            self.stateStore.set("teleop.last_command", "dog:pitch_up")
            self._publish_stance()

        elif action == "pitch_down":
            p_min, p_max = self._stance_pitch_range
            old = self._stance_pitch
            self._stance_pitch = max(p_min, min(p_max, self._stance_pitch - self._stance_pitch_step))
            self.logger.info(f"[Button] 俯仰: {old:.1f} → {self._stance_pitch:.1f} 度")
            self.stateStore.set("teleop.last_command", "dog:pitch_down")
            self._publish_stance()

        elif action == "gait_cycle":
            if self._gait_list:
                self._gait_index = (self._gait_index + 1) % len(self._gait_list)
                gait = self._gait_list[self._gait_index]
                self.logger.info(f"[Button] 步态切换 → {gait}")
                self.stateStore.set("teleop.last_command", f"dog:gait:{gait}")
                self.eventBus.publish(PuppyGaitEvent(
                    source=self.module_name,
                    gait_name=gait,
                ))

        elif action == "go_home":
            self.stateStore.set("teleop.last_command", "dog:home")
            self.eventBus.publish(PuppyGoHomeEvent(source=self.module_name))

        elif action == "action_cycle":
            if not self._dog_action_list:
                self.logger.info("[Button] 未配置四足动作列表，忽略 action_cycle")
                return
            self._dog_action_index = (self._dog_action_index + 1) % len(self._dog_action_list)
            action_name = self._dog_action_list[self._dog_action_index]
            self.stateStore.set("teleop.last_command", f"dog:action:{action_name}")
            self.eventBus.publish(PuppyActionEvent(
                source=self.module_name,
                action_name=action_name,
                wait=False,
            ))

    def _publish_stance(self) -> None:
        '''
        :brief 发布当前四足姿态事件
        '''
        self.eventBus.publish(PuppyStanceEvent(
            source=self.module_name,
            height=self._stance_height,
            pitch=self._stance_pitch,
            roll=0.0,
            x_shift=self._stance_x_shift,
            run_time=300,
        ))
