'''
:brief 遥控控制子模块
:desc
    提供手柄/摇杆遥控控制功能。支持两种输入源：
    1. USB 手柄 — 通过 Python `inputs` 库读取（优先）
    2. STM32 手柄 — 通过 HAL MotorDriver 的 get_gamepad() 方法读取（备选）

    后台守护线程以可配置频率轮询手柄输入，并将摇杆/按键映射为
    底盘运动事件（ChassisMoveEvent）和外设控制事件。

    按键映射（PlayStation 风格 / Xbox 风格）：
        Cross / A   → 紧急停止
        Circle / B  → 蜂鸣器
        Square / X  → LED 开关
        Triangle / Y → RGB 灯开关
        L1 / LB     → 降低速度比例
        R1 / RB     → 提高速度比例
        左摇杆 Y    → 前进/后退
        右摇杆 X    → 转向
        D-pad       → 固定速度移动

:author Hiwonder
:date 2025/01/15
:version 1.1.0
:history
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
)

# USB 手柄库（可选依赖）
try:
    import inputs as _inputs_lib
    HAS_INPUTS_LIB = True
except ImportError:
    _inputs_lib = None  # type: ignore
    HAS_INPUTS_LIB = False
    Logger.get_logger("Teleop").debug("[Deps] inputs 库不可用，USB 手柄遥控将禁用")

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
}

# USB 手柄轴最大值（用于归一化）
_USB_AXIS_MAX = 32768

# STM32 手柄轴索引映射
_STM32_AXIS_MAP = {
    0: "left_x",
    1: "left_y",
    2: "right_x",
    3: "right_y",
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

        # 配置
        self._max_linear: float = 0.35
        self._max_angular: float = 1.5
        self._deadzone: float = 0.1
        self._poll_rate: int = 20
        self._speed_scale: float = 0.5
        self._speed_scale_step: float = 0.1
        self._button_mapping: Dict[str, str] = {}

        # 输入状态
        self._axes: Dict[str, float] = {
            "left_x": 0.0, "left_y": 0.0,
            "right_x": 0.0, "right_y": 0.0,
            "hat_x": 0.0, "hat_y": 0.0,
        }
        self._buttons: Dict[str, bool] = {}
        self._prev_buttons: Dict[str, bool] = {}

        # 外设切换状态
        self._led_on: bool = False
        self._rgb_index: int = 0

        # 线程控制
        self._poll_thread: Optional[threading.Thread] = None
        self._running: bool = False

        # 输入模式
        self._input_mode: str = "none"  # "usb_gamepad" | "stm32" | "none"
        self._usb_gamepad = None  # inputs.InputDevice

    # ================================================================
    # 生命周期
    # ================================================================

    def initialize(self, **kwargs) -> None:
        '''
        :brief 初始化遥控模块
        :desc 加载配置、检测输入源、订阅事件、启动轮询线程
        '''
        config = self._load_config("teleop", overrides=kwargs, defaults={
            "enabled": True,
            "input_source": "auto",
            "max_linear_speed": 0.35,
            "max_angular_speed": 1.5,
            "deadzone": 0.1,
            "poll_rate": 20,
            "speed_scale_step": 0.1,
            "initial_speed_scale": 0.5,
            "button_mapping": {
                "emergency_stop": "BTN_SOUTH",
                "buzzer": "BTN_EAST",
                "led_toggle": "BTN_WEST",
                "rgb_toggle": "BTN_NORTH",
                "speed_down": "BTN_TL",
                "speed_up": "BTN_TR",
            },
        })

        self._max_linear = float(config.get("max_linear_speed", 0.35))
        self._max_angular = float(config.get("max_angular_speed", 1.5))
        self._deadzone = float(config.get("deadzone", 0.1))
        self._poll_rate = int(config.get("poll_rate", 20))
        self._speed_scale = float(config.get("initial_speed_scale", 0.5))
        self._speed_scale_step = float(config.get("speed_scale_step", 0.1))
        self._button_mapping = config.get("button_mapping", {})

        # 反转映射：BTN_SOUTH → "emergency_stop"
        self._btn_to_action: Dict[str, str] = {
            v: k for k, v in self._button_mapping.items()
        }

        # 订阅事件
        self.subscribe_events()

        # 检测输入源
        input_source = config.get("input_source", "auto")
        self._detect_input_source(input_source)

        # 更新状态
        self.stateStore.set(KEY_TELEOP_SPEED_SCALE, self._speed_scale)
        self.stateStore.set(KEY_TELEOP_MODE, self._input_mode)

        if self._input_mode != "none":
            self._start_poll_thread()
            self.stateStore.set(KEY_TELEOP_ACTIVE, True)
            self.logger.info(f"[Init] 遥控初始化完成, 输入源: {self._input_mode}")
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

        # 发送停止指令确保底盘停止
        try:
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

    # ================================================================
    # 输入源检测
    # ================================================================

    def _detect_input_source(self, preference: str) -> None:
        '''
        :brief 检测可用的输入源
        :param preference: "auto" | "usb_gamepad" | "stm32"
        '''
        self._usb_gamepad = None
        self._input_mode = "none"

        if preference in ("auto", "usb_gamepad"):
            if self._try_usb_gamepad():
                return

        if preference in ("auto", "stm32"):
            if self._try_stm32_gamepad():
                return

        if preference not in ("auto", "usb_gamepad", "stm32"):
            self.logger.warning(f"[Detect] 未知输入源: {preference}，回退到自动检测")
            if self._try_usb_gamepad():
                return
            self._try_stm32_gamepad()

    def _try_usb_gamepad(self) -> bool:
        '''
        :brief 尝试连接 USB 手柄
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
                self.stateStore.set(KEY_TELEOP_DEVICE, device_name)
                self.logger.info(f"[Detect] 检测到 USB 手柄: {device_name}")
                return True
            else:
                self.logger.debug("[Detect] 未检测到 USB 手柄")
        except Exception as e:
            self.logger.debug(f"[Detect] USB 手柄检测失败: {e}")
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
                self.stateStore.set(KEY_TELEOP_DEVICE, "STM32 Gamepad")
                self.logger.info("[Detect] 检测到 STM32 手柄")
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
                if self._input_mode == "usb_gamepad":
                    self._poll_usb_gamepad()
                elif self._input_mode == "stm32":
                    self._poll_stm32_gamepad()

                self._process_axes()
                self._process_buttons()

            except Exception as e:
                self.logger.error(f"[Poll] 轮询异常: {e}")
                # 输入设备断开时停止
                if "No gamepad" in str(e) or "FileNotFoundError" in str(type(e).__name__):
                    self.logger.warning("[Poll] 手柄连接断开，停止轮询")
                    self._running = False
                    self.stateStore.set(KEY_TELEOP_ACTIVE, False)
                    self.stateStore.set(KEY_TELEOP_MODE, "none")
                    self.eventBus.publish(ChassisStopEvent(source=self.module_name))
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
                    else:
                        # 摇杆归一化到 -1.0 ~ 1.0
                        self._axes[axis_name] = event.state / _USB_AXIS_MAX

            elif event.ev_type == "Key":
                btn_name = event.code  # e.g. "BTN_SOUTH"
                is_pressed = event.state == 1
                self._prev_buttons[btn_name] = self._buttons.get(btn_name, False)
                self._buttons[btn_name] = is_pressed

    # ================================================================
    # STM32 手柄输入
    # ================================================================

    def _poll_stm32_gamepad(self) -> None:
        '''
        :brief 读取 STM32 手柄数据
        :desc 通过 HAL MotorDriver.get_gamepad() 获取 (axes, buttons)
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

        # 映射轴
        for idx, name in _STM32_AXIS_MAP.items():
            if idx < len(axes):
                # STM32 手柄轴通常归一化为 -1.0 ~ 1.0
                self._axes[name] = float(axes[idx])

        # 映射按键（STM32 按键为位掩码列表）
        stm32_btn_names = [
            "BTN_SOUTH", "BTN_EAST", "BTN_WEST", "BTN_NORTH",
            "BTN_TL", "BTN_TR", "BTN_SELECT", "BTN_START",
        ]
        for i, btn_name in enumerate(stm32_btn_names):
            if i < len(buttons):
                is_pressed = bool(buttons[i])
                self._prev_buttons[btn_name] = self._buttons.get(btn_name, False)
                self._buttons[btn_name] = is_pressed

    # ================================================================
    # 轴处理 → 底盘运动
    # ================================================================

    def _process_axes(self) -> None:
        '''
        :brief 处理摇杆轴数据，发布底盘运动事件
        :desc 左摇杆 Y → 线速度，右摇杆 X → 角速度。应用死区和缩放。
        '''
        # 左摇杆 Y → 前进/后退（轴方向通常反转：推上为负）
        raw_linear = -self._axes.get("left_y", 0.0)
        # 右摇杆 X → 转向
        raw_angular = self._axes.get("right_x", 0.0)

        # D-pad 覆盖（固定速度移动）
        hat_y = self._axes.get("hat_y", 0.0)
        hat_x = self._axes.get("hat_x", 0.0)
        if abs(hat_y) > 0.5:
            # D-pad 上/下（hat_y: 上=-1, 下=1）
            raw_linear = -hat_y
        if abs(hat_x) > 0.5:
            raw_angular = hat_x

        # 死区过滤
        if abs(raw_linear) < self._deadzone:
            raw_linear = 0.0
        if abs(raw_angular) < self._deadzone:
            raw_angular = 0.0

        # 如果无输入则不发送
        if raw_linear == 0.0 and raw_angular == 0.0:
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
            self.eventBus.publish(ChassisStopEvent(
                source=self.module_name,
                emergency=True,
            ))

        elif action == "buzzer":
            self.logger.debug("[Button] 蜂鸣器")
            self.eventBus.publish(BuzzerEvent(
                source=self.module_name,
                frequency=2500,
                duration=0.1,
            ))

        elif action == "led_toggle":
            self._led_on = not self._led_on
            self.logger.debug(f"[Button] LED {'开' if self._led_on else '关'}")
            self.eventBus.publish(LEDEvent(
                source=self.module_name,
                on=self._led_on,
            ))

        elif action == "rgb_toggle":
            self._rgb_index = (self._rgb_index + 1) % len(_RGB_COLORS)
            colors = _RGB_COLORS[self._rgb_index]
            self.logger.debug(f"[Button] RGB 切换 → 颜色组 {self._rgb_index}")
            self.eventBus.publish(RGBEvent(
                source=self.module_name,
                colors=colors,
            ))

        elif action == "speed_down":
            old = self._speed_scale
            self._speed_scale = max(0.1, self._speed_scale - self._speed_scale_step)
            self._speed_scale = round(self._speed_scale, 2)
            self.stateStore.set(KEY_TELEOP_SPEED_SCALE, self._speed_scale)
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
            self.logger.info(f"[Button] 速度比例: {old:.2f} → {self._speed_scale:.2f}")
            self.eventBus.publish(TeleopSpeedScaleEvent(
                source=self.module_name,
                scale=self._speed_scale,
            ))
