"""
:brief 电机驱动模块
:description
    STM32 控制板的串口通信驱动，提供电机、舵机、传感器等控制接口。
    继承 MotorDriverBase 抽象基类。

    硬件看门狗喂狗机制 (RES-01):
        Host 端通过 _watchdog_feeder_loop 线程以约定周期 (默认 200ms)
        发送看门狗心跳帧给 STM32; STM32 在 500ms 未收到帧时触发自动急停。
        协议契约见 doc/STM32_WATCHDOG_PROTOCOL.md (FuncID/subcmd/握手/恢复)。

:author k1d
:date 2026/02/05
:version 1.2.0
:history
    1.2.0 - 2026/04/30
        :brief RES-01 新增 STM32 硬件看门狗喂狗机制 (心跳/握手/急停恢复 + 失败统计)
    1.1.1 - 2026/03/23
        :brief set_rgb 值域钳位防止 ubyte 溢出
    1.1.0 - 2026/03/21
        :brief 串口帧解析增加长度上限(200字节)防止畸形包耗尽内存; _buf_write增加异常处理
    1.0.0 - 2026/02/05
        :brief 从 sub/controller/sdk.py 重构，继承 HAL 基类
"""

from __future__ import annotations

import enum
import time
import queue
import struct
import threading
import logging
from typing import Any, List, Optional, Tuple

from .base import MotorDriverBase

logger = logging.getLogger(__name__)


class PacketControllerState(enum.IntEnum):
    """
    :brief 通信协议状态机
    :desc 通信协议格式: 0xAA 0x55 Length Function ID Data Checksum
    """

    PACKET_CONTROLLER_STATE_STARTBYTE1 = 0
    PACKET_CONTROLLER_STATE_STARTBYTE2 = 1
    PACKET_CONTROLLER_STATE_LENGTH = 2
    PACKET_CONTROLLER_STATE_FUNCTION = 3
    PACKET_CONTROLLER_STATE_ID = 4
    PACKET_CONTROLLER_STATE_DATA = 5
    PACKET_CONTROLLER_STATE_CHECKSUM = 6


class PacketFunction(enum.IntEnum):
    """
    :brief 控制功能枚举
    """

    PACKET_FUNC_SYS = 0
    PACKET_FUNC_LED = 1  # LED控制
    PACKET_FUNC_BUZZER = 2  # 蜂鸣器控制
    PACKET_FUNC_MOTOR = 3  # 电机控制
    PACKET_FUNC_PWM_SERVO = 4  # PWM舵机控制 (板载1-4)
    PACKET_FUNC_BUS_SERVO = 5  # 总线舵机控制
    PACKET_FUNC_KEY = 6  # 按键获取
    PACKET_FUNC_IMU = 7  # IMU获取
    PACKET_FUNC_GAMEPAD = 8  # 手柄获取
    PACKET_FUNC_SBUS = 9  # 航模遥控获取
    PACKET_FUNC_OLED = 10  # OLED显示设置
    PACKET_FUNC_RGB = 11  # RGB灯控制
    PACKET_FUNC_NONE = 12
    # 0x7F 占位用于 host->STM32 硬件看门狗心跳; 上行解析器以 PACKET_FUNC_NONE
    # (=12) 为合法 FuncID 上界, 故该值仅用于下行帧, 不与现有上报冲突。
    # 最终 FuncID 需与固件团队确认 (见 doc/STM32_WATCHDOG_PROTOCOL.md)。
    PACKET_FUNC_WATCHDOG = 0x7F


class WatchdogSubCommand(enum.IntEnum):
    """
    :brief 看门狗子命令 (位于数据段第一字节)
    :desc
        SUBCMD_HEARTBEAT - 周期性喂狗
        SUBCMD_RESET     - host 启动后握手, 解除 STM32 上一次的急停闭锁
        SUBCMD_ESTOP     - host 主动请求急停 (调试/紧急按钮)
    """

    SUBCMD_HEARTBEAT = 0x00
    SUBCMD_RESET = 0x01
    SUBCMD_ESTOP = 0x02


class PacketReportKeyEvents(enum.IntEnum):
    """
    :brief 按键事件枚举
    """

    KEY_EVENT_PRESSED = 0x01
    KEY_EVENT_LONGPRESS = 0x02
    KEY_EVENT_LONGPRESS_REPEAT = 0x04
    KEY_EVENT_RELEASE_FROM_LP = 0x08
    KEY_EVENT_RELEASE_FROM_SP = 0x10
    KEY_EVENT_CLICK = 0x20
    KEY_EVENT_DOUBLE_CLICK = 0x40
    KEY_EVENT_TRIPLE_CLICK = 0x80


# CRC8 校验表
CRC8_TABLE = [
    0,
    94,
    188,
    226,
    97,
    63,
    221,
    131,
    194,
    156,
    126,
    32,
    163,
    253,
    31,
    65,
    157,
    195,
    33,
    127,
    252,
    162,
    64,
    30,
    95,
    1,
    227,
    189,
    62,
    96,
    130,
    220,
    35,
    125,
    159,
    193,
    66,
    28,
    254,
    160,
    225,
    191,
    93,
    3,
    128,
    222,
    60,
    98,
    190,
    224,
    2,
    92,
    223,
    129,
    99,
    61,
    124,
    34,
    192,
    158,
    29,
    67,
    161,
    255,
    70,
    24,
    250,
    164,
    39,
    121,
    155,
    197,
    132,
    218,
    56,
    102,
    229,
    187,
    89,
    7,
    219,
    133,
    103,
    57,
    186,
    228,
    6,
    88,
    25,
    71,
    165,
    251,
    120,
    38,
    196,
    154,
    101,
    59,
    217,
    135,
    4,
    90,
    184,
    230,
    167,
    249,
    27,
    69,
    198,
    152,
    122,
    36,
    248,
    166,
    68,
    26,
    153,
    199,
    37,
    123,
    58,
    100,
    134,
    216,
    91,
    5,
    231,
    185,
    140,
    210,
    48,
    110,
    237,
    179,
    81,
    15,
    78,
    16,
    242,
    172,
    47,
    113,
    147,
    205,
    17,
    79,
    173,
    243,
    112,
    46,
    204,
    146,
    211,
    141,
    111,
    49,
    178,
    236,
    14,
    80,
    175,
    241,
    19,
    77,
    206,
    144,
    114,
    44,
    109,
    51,
    209,
    143,
    12,
    82,
    176,
    238,
    50,
    108,
    142,
    208,
    83,
    13,
    239,
    177,
    240,
    174,
    76,
    18,
    145,
    207,
    45,
    115,
    202,
    148,
    118,
    40,
    171,
    245,
    23,
    73,
    8,
    86,
    180,
    234,
    105,
    55,
    213,
    139,
    87,
    9,
    235,
    181,
    54,
    104,
    138,
    212,
    149,
    203,
    41,
    119,
    244,
    170,
    72,
    22,
    233,
    183,
    85,
    11,
    136,
    214,
    52,
    106,
    43,
    117,
    151,
    201,
    74,
    20,
    246,
    168,
    116,
    42,
    200,
    150,
    21,
    75,
    169,
    247,
    182,
    232,
    10,
    84,
    215,
    137,
    107,
    53,
]


def checksum_crc8(data: bytes) -> int:
    """
    :brief CRC8 校验计算
    :param data: 数据字节
    :return: CRC8 校验值
    """
    check = 0
    for b in data:
        check = CRC8_TABLE[check ^ b]
    return check & 0x00FF


class SBusStatus:
    """
    :brief SBUS 状态数据类
    """

    def __init__(self):
        self.channels = [0] * 16
        self.channel_17 = False
        self.channel_18 = False
        self.signal_loss = True
        self.fail_safe = False


class MotorDriver(MotorDriverBase):
    """
    :brief STM32 电机驱动器
    :desc
        继承 MotorDriverBase，实现与 STM32 控制板的串口通信。
        提供电机速度控制、舵机控制、传感器读取等功能。

    :attention
        - 需要树莓派/Linux 环境下的 /dev/rrc 串口设备
        - Windows 环境可使用 COM 端口（需配置）
    """

    GAMEPAD_BUTTONS_MAP = {
        "GAMEPAD_BUTTON_MASK_L2": 0x0001,
        "GAMEPAD_BUTTON_MASK_R2": 0x0002,
        "GAMEPAD_BUTTON_MASK_SELECT": 0x0004,
        "GAMEPAD_BUTTON_MASK_START": 0x0008,
        "GAMEPAD_BUTTON_MASK_L3": 0x0020,
        "GAMEPAD_BUTTON_MASK_R3": 0x0040,
        "GAMEPAD_BUTTON_MASK_CROSS": 0x0100,
        "GAMEPAD_BUTTON_MASK_CIRCLE": 0x0200,
        "GAMEPAD_BUTTON_MASK_SQUARE": 0x0800,
        "GAMEPAD_BUTTON_MASK_TRIANGLE": 0x1000,
        "GAMEPAD_BUTTON_MASK_L1": 0x4000,
        "GAMEPAD_BUTTON_MASK_R1": 0x8000,
    }

    def __init__(self, device: str = "/dev/rrc", baudrate: int = 1000000, timeout: float = 0.5):
        """
        :brief 初始化电机驱动器
        :param device: 串口设备路径
        :param baudrate: 波特率
        :param timeout: 串口超时时间
        """
        super().__init__(device, baudrate)

        self._timeout = timeout
        self._port = None
        self._enable_recv = False
        self._frame: List[int] = []
        self._recv_count = 0
        self._state = PacketControllerState.PACKET_CONTROLLER_STATE_STARTBYTE1

        # 线程锁
        self._servo_read_lock = threading.Lock()
        self._pwm_servo_read_lock = threading.Lock()

        # 数据队列
        self._sys_queue: queue.Queue = queue.Queue(maxsize=1)
        self._bus_servo_queue: queue.Queue = queue.Queue(maxsize=1)
        self._pwm_servo_queue: queue.Queue = queue.Queue(maxsize=1)
        self._key_queue: queue.Queue = queue.Queue(maxsize=1)
        self._imu_queue: queue.Queue = queue.Queue(maxsize=1)
        self._gamepad_queue: queue.Queue = queue.Queue(maxsize=1)
        self._sbus_queue: queue.Queue = queue.Queue(maxsize=1)

        # 数据包解析器映射
        self._parsers = {
            PacketFunction.PACKET_FUNC_SYS: self._packet_report_sys,
            PacketFunction.PACKET_FUNC_KEY: self._packet_report_key,
            PacketFunction.PACKET_FUNC_IMU: self._packet_report_imu,
            PacketFunction.PACKET_FUNC_GAMEPAD: self._packet_report_gamepad,
            PacketFunction.PACKET_FUNC_BUS_SERVO: self._packet_report_bus_servo,
            PacketFunction.PACKET_FUNC_SBUS: self._packet_report_sbus,
            PacketFunction.PACKET_FUNC_PWM_SERVO: self._packet_report_pwm_servo,
        }

        self._recv_thread: Optional[threading.Thread] = None
        self._running = False

        # ============ 看门狗 (RES-01) ============
        # 配置 (可由 attach_runtime / configure_watchdog 在运行时覆盖)
        self._wd_enabled: bool = True
        self._wd_interval_s: float = 0.2  # host 喂狗周期, 默认 200ms
        self._wd_max_failures: int = 5  # 连续失败阈值
        self._wd_funcid: int = int(PacketFunction.PACKET_FUNC_WATCHDOG)
        # 运行态
        self._wd_thread: Optional[threading.Thread] = None
        self._wd_stop_evt: threading.Event = threading.Event()
        self._wd_active: bool = False
        self._wd_last_feed_ts: float = 0.0
        self._wd_fail_count: int = 0
        self._wd_total_fail_count: int = 0
        self._wd_error_published: bool = False
        # 注入的运行时句柄 (可选; 由 MainController 调用 attach_runtime 注入)
        self._event_bus: Optional[Any] = None
        self._state_store: Optional[Any] = None

    # ============ HAL 基类方法实现 ============

    def open(self) -> bool:
        """
        :brief 打开串口连接
        :return: 成功返回 True
        """
        if self._is_open:
            return True

        try:
            import serial

            self._port = serial.Serial(None, self._baudrate, timeout=self._timeout)
            self._port.rts = False
            self._port.dtr = False
            self._port.setPort(self._device_id)
            self._port.open()

            self._is_open = True
            self._running = True

            # 启动接收线程
            self._recv_thread = threading.Thread(target=self._recv_task, name="MotorDriver-Recv", daemon=True)
            self._recv_thread.start()

            time.sleep(0.5)  # 等待串口稳定
            logger.info(f"MotorDriver opened: {self._device_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to open MotorDriver: {e}")
            self._is_open = False
            return False

    def close(self) -> None:
        """
        :brief 关闭串口连接
        :desc 优雅关闭顺序: 先停止喂狗线程 -> 停止接收线程 -> 关闭串口
        """
        # 1. 优先停止看门狗喂狗线程, 避免在串口已关后仍写入
        try:
            self.stop_watchdog()
        except Exception as exc:
            logger.warning(f"stop_watchdog during close failed: {exc}")

        self._running = False
        self._enable_recv = False

        if self._recv_thread and self._recv_thread.is_alive():
            self._recv_thread.join(timeout=2.0)

        if self._port and self._port.is_open:
            self._port.close()

        self._port = None
        self._is_open = False
        logger.info(f"MotorDriver closed: {self._device_id}")

    def enable_reception(self, enable: bool = True) -> None:
        """
        :brief 启用/禁用数据接收
        :param enable: 是否启用
        """
        self._enable_recv = enable

    # ============ 电机控制 ============

    def set_motor_speed(self, speeds: List[List[int]]) -> bool:
        """
        :brief 设置电机速度
        :param speeds: [[motor_id, speed], ...] 电机ID(1-4)和速度(-1.0~1.0)列表
        :return: 成功返回 True
        """
        if not self._is_open:
            logger.error("MotorDriver not open")
            return False

        try:
            data = [0x01, len(speeds)]
            for motor_id, speed in speeds:
                data.extend(struct.pack("<Bf", int(motor_id - 1), float(speed)))
            self._buf_write(PacketFunction.PACKET_FUNC_MOTOR, data)
            return True
        except Exception as e:
            logger.error(f"set_motor_speed failed: {e}")
            return False

    def set_motor_duty(self, duties: List[List[int]]) -> bool:
        """
        :brief 设置电机占空比
        :param duties: [[motor_id, duty], ...] 电机ID和占空比列表
        :return: 成功返回 True
        """
        # 占空比模式暂未实现，可通过速度模式代替
        return self.set_motor_speed(duties)

    # ============ PWM舵机控制 ============

    def pwm_servo_set_position(self, duration: int, positions: List[List[int]]) -> bool:
        """
        :brief 设置PWM舵机位置
        :param duration: 执行时间(ms)
        :param positions: [[servo_id, position], ...] 舵机ID(1-4)和位置(500-2500)列表
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            duration_ms = int(duration)
            data = [0x01, duration_ms & 0xFF, 0xFF & (duration_ms >> 8), len(positions)]
            for servo_id, position in positions:
                data.extend(struct.pack("<BH", servo_id, position))
            self._buf_write(PacketFunction.PACKET_FUNC_PWM_SERVO, data)
            return True
        except Exception as e:
            logger.error(f"pwm_servo_set_position failed: {e}")
            return False

    def pwm_servo_set_offset(self, offsets: List[List[int]]) -> bool:
        """
        :brief 设置PWM舵机偏移
        :param offsets: [[servo_id, offset], ...] 舵机ID和偏移列表
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            for servo_id, offset in offsets:
                data = struct.pack("<BBb", 0x07, servo_id, int(offset))
                self._buf_write(PacketFunction.PACKET_FUNC_PWM_SERVO, data)
            return True
        except Exception as e:
            logger.error(f"pwm_servo_set_offset failed: {e}")
            return False

    def pwm_servo_read_position(self, servo_id: int) -> Optional[int]:
        """
        :brief 读取PWM舵机位置
        :param servo_id: 舵机ID
        :return: 位置值或 None
        """
        return self._pwm_servo_read_and_unpack(servo_id, 0x05, "<BBH")

    def pwm_servo_read_offset(self, servo_id: int) -> Optional[int]:
        """
        :brief 读取PWM舵机偏移
        :param servo_id: 舵机ID
        :return: 偏移值或 None
        """
        return self._pwm_servo_read_and_unpack(servo_id, 0x09, "<BBb")

    # ============ 总线舵机控制 ============

    def bus_servo_set_position(self, duration: int, positions: List[List[int]]) -> bool:
        """
        :brief 设置总线舵机位置
        :param duration: 执行时间(ms)
        :param positions: [[servo_id, position], ...] 舵机ID和位置(0-1000)列表
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            duration_ms = int(duration)
            data = [0x01, duration_ms & 0xFF, 0xFF & (duration_ms >> 8), len(positions)]
            for servo_id, position in positions:
                data.extend(struct.pack("<BH", servo_id, position))
            self._buf_write(PacketFunction.PACKET_FUNC_BUS_SERVO, data)
            return True
        except Exception as e:
            logger.error(f"bus_servo_set_position failed: {e}")
            return False

    def bus_servo_stop(self, servo_ids: List[int]) -> bool:
        """
        :brief 停止总线舵机
        :param servo_ids: 要停止的舵机ID列表
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            data = [0x03, len(servo_ids)]
            data.extend(struct.pack("<" + "B" * len(servo_ids), *servo_ids))
            self._buf_write(PacketFunction.PACKET_FUNC_BUS_SERVO, data)
            return True
        except Exception as e:
            logger.error(f"bus_servo_stop failed: {e}")
            return False

    def bus_servo_enable_torque(self, servo_id: int, enable: bool) -> bool:
        """
        :brief 启用/禁用总线舵机扭矩
        :param servo_id: 舵机ID
        :param enable: 是否启用
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            cmd = 0x0B if enable else 0x0C
            data = struct.pack("<BB", cmd, servo_id)
            self._buf_write(PacketFunction.PACKET_FUNC_BUS_SERVO, data)
            time.sleep(0.02)
            return True
        except Exception as e:
            logger.error(f"bus_servo_enable_torque failed: {e}")
            return False

    def bus_servo_set_id(self, current_id: int, new_id: int) -> bool:
        """
        :brief 设置总线舵机ID
        :param current_id: 当前ID
        :param new_id: 新ID
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            data = struct.pack("<BBB", 0x10, current_id, new_id)
            self._buf_write(PacketFunction.PACKET_FUNC_BUS_SERVO, data)
            time.sleep(0.02)
            return True
        except Exception as e:
            logger.error(f"bus_servo_set_id failed: {e}")
            return False

    def bus_servo_set_offset(self, servo_id: int, offset: int) -> bool:
        """
        :brief 设置总线舵机偏移
        """
        if not self._is_open:
            return False

        try:
            data = struct.pack("<BBb", 0x20, servo_id, int(offset))
            self._buf_write(PacketFunction.PACKET_FUNC_BUS_SERVO, data)
            time.sleep(0.02)
            return True
        except Exception as e:
            logger.error(f"bus_servo_set_offset failed: {e}")
            return False

    def bus_servo_save_offset(self, servo_id: int) -> bool:
        """
        :brief 保存总线舵机偏移
        """
        if not self._is_open:
            return False

        try:
            data = struct.pack("<BB", 0x24, servo_id)
            self._buf_write(PacketFunction.PACKET_FUNC_BUS_SERVO, data)
            time.sleep(0.02)
            return True
        except Exception as e:
            logger.error(f"bus_servo_save_offset failed: {e}")
            return False

    def bus_servo_read_position(self, servo_id: int) -> Optional[int]:
        """
        :brief 读取总线舵机位置
        """
        result = self._bus_servo_read_and_unpack(servo_id, 0x05, "<BBbh")
        return result[0] if result else None

    def bus_servo_read_offset(self, servo_id: int) -> Optional[int]:
        """
        :brief 读取总线舵机偏移
        """
        result = self._bus_servo_read_and_unpack(servo_id, 0x22, "<BBbb")
        return result[0] if result else None

    def bus_servo_read_vin(self, servo_id: int) -> Optional[int]:
        """
        :brief 读取总线舵机电压
        """
        result = self._bus_servo_read_and_unpack(servo_id, 0x07, "<BBbH")
        return result[0] if result else None

    def bus_servo_read_temp(self, servo_id: int) -> Optional[int]:
        """
        :brief 读取总线舵机温度
        """
        result = self._bus_servo_read_and_unpack(servo_id, 0x09, "<BBbB")
        return result[0] if result else None

    # ============ 传感器读取 ============

    def get_imu(self) -> Optional[Tuple[float, float, float, float, float, float]]:
        """
        :brief 获取IMU数据
        :return: (ax, ay, az, gx, gy, gz) 或 None
        """
        if not self._enable_recv:
            logger.warning("get_imu: 请先启用接收功能 (enable_reception)")
            return None

        try:
            data = self._imu_queue.get(block=False)
            return struct.unpack("<6f", data)
        except queue.Empty:
            return None

    def get_battery(self) -> Optional[int]:
        """
        :brief 获取电池电量
        :return: 电池电量(mV) 或 None
        """
        if not self._enable_recv:
            logger.warning("get_battery: 请先启用接收功能")
            return None

        try:
            data = self._sys_queue.get(block=False)
            if data[0] == 0x04:
                return struct.unpack("<H", data[1:])[0]
            return None
        except queue.Empty:
            return None

    def get_button(self) -> Optional[Tuple[int, int]]:
        """
        :brief 获取按键状态
        :return: (key_id, state) 或 None，state: 0=按下, 1=松开
        """
        if not self._enable_recv:
            logger.warning("get_button: 请先启用接收功能")
            return None

        try:
            data = self._key_queue.get(block=False)
            key_id = data[0]
            key_event = PacketReportKeyEvents(data[1])
            if key_event == PacketReportKeyEvents.KEY_EVENT_CLICK:
                return key_id, 0
            elif key_event == PacketReportKeyEvents.KEY_EVENT_PRESSED:
                return key_id, 1
            return None
        except queue.Empty:
            return None

    def get_gamepad(self) -> Optional[Tuple[List[float], List[int]]]:
        """
        :brief 获取手柄数据
        :return: (axes, buttons) 或 None
        """
        if not self._enable_recv:
            logger.warning("get_gamepad: 请先启用接收功能")
            return None

        try:
            gamepad_data = struct.unpack("<HB4b", self._gamepad_queue.get(block=False))
            axes = [0.0] * 8
            buttons = [0] * 16

            for name, mask in self.GAMEPAD_BUTTONS_MAP.items():
                if mask & gamepad_data[0]:
                    if name == "GAMEPAD_BUTTON_MASK_R2":
                        axes[4] = 1.0
                    elif name == "GAMEPAD_BUTTON_MASK_L2":
                        axes[5] = 1.0
                    elif name == "GAMEPAD_BUTTON_MASK_CROSS":
                        buttons[0] = 1
                    elif name == "GAMEPAD_BUTTON_MASK_CIRCLE":
                        buttons[1] = 1
                    elif name == "GAMEPAD_BUTTON_MASK_SQUARE":
                        buttons[3] = 1
                    elif name == "GAMEPAD_BUTTON_MASK_TRIANGLE":
                        buttons[4] = 1
                    elif name == "GAMEPAD_BUTTON_MASK_L1":
                        buttons[6] = 1
                    elif name == "GAMEPAD_BUTTON_MASK_R1":
                        buttons[7] = 1
                    elif name == "GAMEPAD_BUTTON_MASK_SELECT":
                        buttons[10] = 1
                    elif name == "GAMEPAD_BUTTON_MASK_START":
                        buttons[11] = 1

            # 解析摇杆数据
            for i, val in enumerate(gamepad_data[2:6]):
                if val > 0:
                    axes[i] = -val / 127 if i in [0, 2] else val / 127
                elif val < 0:
                    axes[i] = -val / 128 if i in [0, 2] else val / 128

            # 解析方向键
            hat = gamepad_data[1]
            if hat == 9:
                axes[6] = 1.0
            elif hat == 13:
                axes[6] = -1.0
            if hat == 11:
                axes[7] = -1.0
            elif hat == 15:
                axes[7] = 1.0

            return axes, buttons
        except queue.Empty:
            return None

    def get_sbus(self) -> Optional[List[float]]:
        """
        :brief 获取SBUS遥控数据
        :return: 16通道数据列表 或 None
        """
        if not self._enable_recv:
            logger.warning("get_sbus: 请先启用接收功能")
            return None

        try:
            sbus_data = self._sbus_queue.get(block=False)
            status = SBusStatus()
            *status.channels, ch17, ch18, sig_loss, fail_safe = struct.unpack("<16hBBBB", sbus_data)
            status.channel_17 = ch17 != 0
            status.channel_18 = ch18 != 0
            status.signal_loss = sig_loss != 0
            status.fail_safe = fail_safe != 0

            if status.signal_loss:
                data = [0.5] * 16
                data[4:8] = [0, 0, 0, 0]
            else:
                data = [2 * (ch - 192) / (1792 - 192) - 1 for ch in status.channels]

            return data
        except queue.Empty:
            return None

    # ============ 其他控制 ============

    def set_buzzer(self, freq: int, duration: float) -> bool:
        """
        :brief 设置蜂鸣器
        :param freq: 频率(Hz)
        :param duration: 持续时间(s)
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            on_time = int(duration * 1000)
            off_time = 10
            repeat = 1
            self._buf_write(PacketFunction.PACKET_FUNC_BUZZER, struct.pack("<HHHH", freq, on_time, off_time, repeat))
            return True
        except Exception as e:
            logger.error(f"set_buzzer failed: {e}")
            return False

    def set_led(self, on: bool) -> bool:
        """
        :brief 设置LED
        :param on: 开关状态
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            on_time = 1000 if on else 0
            off_time = 0 if on else 1000
            self._buf_write(PacketFunction.PACKET_FUNC_LED, struct.pack("<BHHH", 1, on_time, off_time, 1))
            return True
        except Exception as e:
            logger.error(f"set_led failed: {e}")
            return False

    def set_led_blink(self, on_time: float, off_time: float, repeat: int = 1, led_id: int = 1) -> bool:
        """
        :brief 设置LED闪烁
        :param on_time: 亮灯时间(s)
        :param off_time: 灭灯时间(s)
        :param repeat: 重复次数
        :param led_id: LED ID
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            self._buf_write(
                PacketFunction.PACKET_FUNC_LED,
                struct.pack("<BHHH", led_id, int(on_time * 1000), int(off_time * 1000), repeat),
            )
            return True
        except Exception as e:
            logger.error(f"set_led_blink failed: {e}")
            return False

    def set_rgb(self, pixels: List[Tuple[int, int, int, int]]) -> bool:
        """
        :brief 设置RGB灯
        :param pixels: [(index, r, g, b), ...] RGB值列表
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            data = [0x01, len(pixels)]
            for index, r, g, b in pixels:
                idx = max(0, min(255, int(index - 1)))
                data.extend(
                    struct.pack(
                        "<BBBB",
                        idx,
                        max(0, min(255, int(r))),
                        max(0, min(255, int(g))),
                        max(0, min(255, int(b))),
                    )
                )
            self._buf_write(PacketFunction.PACKET_FUNC_RGB, data)
            return True
        except Exception as e:
            logger.error(f"set_rgb failed: {e}")
            return False

    def set_oled_text(self, line: int, text: str) -> bool:
        """
        :brief 设置OLED显示文本
        :param line: 行号
        :param text: 文本内容
        :return: 成功返回 True
        """
        if not self._is_open:
            return False

        try:
            text_bytes = bytes(text, encoding="utf-8")
            data = [line, len(text_bytes)]
            data.extend(text_bytes)
            self._buf_write(PacketFunction.PACKET_FUNC_OLED, data)
            return True
        except Exception as e:
            logger.error(f"set_oled_text failed: {e}")
            return False

    # ============ 看门狗 (RES-01, 见 doc/STM32_WATCHDOG_PROTOCOL.md) ============

    def attach_runtime(self, event_bus: Any = None, state_store: Any = None) -> None:
        """
        :brief 注入事件总线 / 状态存储
        :desc
            由 MainController 在创建 MotorDriver 后调用, 使看门狗能够:
              1) 把 watchdog_active / last_feed_ts / fail_count 写入 StateStore
              2) 连续失败超阈值时发布 SubsystemErrorEvent
            该方法可重复调用以热更新引用; 不会触发线程启停。
        :param event_bus: EventBus 实例 (可为 None)
        :param state_store: StateStore 实例 (可为 None)
        """
        self._event_bus = event_bus
        self._state_store = state_store
        # 把当前快照同步到 StateStore (即便看门狗尚未启动)
        self._publish_watchdog_state()

    def configure_watchdog(
        self,
        enabled: Optional[bool] = None,
        interval_ms: Optional[int] = None,
        max_failures: Optional[int] = None,
        funcid: Optional[int] = None,
    ) -> None:
        """
        :brief 配置看门狗参数 (启动前调用; 启动后调用仅对未来周期生效)
        :param enabled: 是否启用看门狗
        :param interval_ms: 喂狗周期 (毫秒); 推荐 200, 不应 < 50 或 > 400
        :param max_failures: 连续失败阈值, 触达后发布 SubsystemErrorEvent
        :param funcid: 看门狗帧 FuncID (默认 0x7F, 需与固件团队确认)
        """
        if enabled is not None:
            self._wd_enabled = bool(enabled)
        if interval_ms is not None:
            interval_s = max(0.02, float(interval_ms) / 1000.0)
            self._wd_interval_s = interval_s
        if max_failures is not None and int(max_failures) > 0:
            self._wd_max_failures = int(max_failures)
        if funcid is not None:
            self._wd_funcid = int(funcid) & 0xFF

    def feed_watchdog(self, sub_cmd: int = int(WatchdogSubCommand.SUBCMD_HEARTBEAT)) -> bool:
        """
        :brief 立即向 STM32 发送一帧看门狗心跳
        :desc
            帧格式: 0xAA 0x55 <FuncID=0x7F> 0x01 <subcmd> <CRC8>
            写入失败 *不* 抛出异常 (符合 §10 反模式: 不跨模块 raise),
            而是计入失败统计、记录 warning, 并由喂狗线程在到达阈值时
            通过 EventBus 发布 SubsystemErrorEvent。
        :param sub_cmd: 子命令字节 (HEARTBEAT/RESET/ESTOP), 默认 HEARTBEAT
        :return: True 表示本次写入成功
        """
        if not self._port or not self._port.is_open:
            self._record_feed_failure("port_not_open")
            return False
        try:
            buf = [0xAA, 0x55, self._wd_funcid & 0xFF, 0x01, int(sub_cmd) & 0xFF]
            buf.append(checksum_crc8(bytes(buf[2:])))
            self._port.write(bytes(buf))
        except Exception as exc:
            self._record_feed_failure(f"serial_write_error:{exc}")
            return False

        # 成功路径
        self._wd_last_feed_ts = time.time()
        if self._wd_fail_count > 0:
            logger.info("[Watchdog] recovered after %d consecutive failure(s)", self._wd_fail_count)
        self._wd_fail_count = 0
        self._wd_error_published = False
        self._publish_watchdog_state()
        return True

    def start_watchdog(self) -> bool:
        """
        :brief 启动周期性喂狗线程
        :desc
            1) 若配置 enabled=False 则不启动, 仅记录 info 并返回 False
            2) 启动前发送一次 RESET 帧握手 (解除 STM32 上一次的急停闭锁)
            3) 周期 _wd_interval_s 调用 feed_watchdog()
        :return: True 表示线程已启动 (或已在运行)
        """
        if not self._wd_enabled:
            logger.info("[Watchdog] disabled by config, skip start")
            self._wd_active = False
            self._publish_watchdog_state()
            return False
        if self._wd_thread and self._wd_thread.is_alive():
            logger.debug("[Watchdog] already running")
            return True
        if not self._is_open:
            logger.warning("[Watchdog] cannot start: serial not open")
            return False

        # 握手: 解除 STM32 急停 (Recovery)
        ok = self.feed_watchdog(int(WatchdogSubCommand.SUBCMD_RESET))
        if not ok:
            logger.warning("[Watchdog] RESET handshake failed; will retry in feeder loop")

        self._wd_stop_evt.clear()
        self._wd_active = True
        self._wd_thread = threading.Thread(
            target=self._watchdog_feeder_loop,
            name="MotorDriver-Watchdog",
            daemon=True,
        )
        self._wd_thread.start()
        self._publish_watchdog_state()
        logger.info(
            "[Watchdog] feeder thread started (interval=%.0fms, funcid=0x%02X)",
            self._wd_interval_s * 1000.0,
            self._wd_funcid,
        )
        return True

    def stop_watchdog(self) -> None:
        """
        :brief 停止喂狗线程, 等待线程退出
        :desc
            幂等: 多次调用安全; 退出后清除 watchdog_active 状态键。
            注意: stop 之后不再发送任何看门狗帧, STM32 将在 ~500ms 后
            进入急停, 这是预期行为 (host 进程退出/崩溃保护)。
        """
        if not (self._wd_thread and self._wd_thread.is_alive()):
            self._wd_active = False
            self._publish_watchdog_state()
            return
        self._wd_stop_evt.set()
        self._wd_thread.join(timeout=2.0)
        if self._wd_thread.is_alive():
            logger.warning("[Watchdog] feeder thread did not stop within 2s")
        self._wd_thread = None
        self._wd_active = False
        self._publish_watchdog_state()
        logger.info("[Watchdog] feeder thread stopped")

    def _watchdog_feeder_loop(self) -> None:
        """
        :brief 看门狗喂狗线程主循环
        :desc 周期性调用 feed_watchdog(); 通过 Event.wait 实现可中断 sleep。
        """
        while not self._wd_stop_evt.is_set():
            self.feed_watchdog(int(WatchdogSubCommand.SUBCMD_HEARTBEAT))
            # 可中断的等待, 保证 stop_watchdog 能尽快回收线程
            self._wd_stop_evt.wait(timeout=self._wd_interval_s)
        logger.debug("[Watchdog] feeder loop exited")

    def _record_feed_failure(self, reason: str) -> None:
        """
        :brief 记录一次喂狗失败 (内部使用)
        :desc 串口 IO 失败不向上层 raise, 仅 warning + 计数 + 视情况发事件。
        """
        self._wd_fail_count += 1
        self._wd_total_fail_count += 1
        logger.warning("[Watchdog] feed failed (%d/%d): %s", self._wd_fail_count, self._wd_max_failures, reason)
        # 达到阈值且尚未发布过, 则发一次 SubsystemErrorEvent
        if (
            self._wd_fail_count >= self._wd_max_failures
            and not self._wd_error_published
            and self._event_bus is not None
        ):
            try:
                # 延迟导入避免循环依赖 (HAL 不应强依赖 core.pub)
                from core.pub.event.errors import SubsystemErrorEvent

                self._event_bus.publish(
                    SubsystemErrorEvent(
                        source="MotorDriver",
                        level="ERROR",
                        error_code="HAL_WD_FAIL",
                        message=f"看门狗喂狗连续失败 {self._wd_fail_count} 次",
                        detail=reason,
                        module="hal.motor_driver",
                    )
                )
                self._wd_error_published = True
            except Exception as exc:
                logger.error("[Watchdog] publish SubsystemErrorEvent failed: %s", exc)
        self._publish_watchdog_state()

    def _publish_watchdog_state(self) -> None:
        """
        :brief 把看门狗运行态写入 StateStore (若已注入)
        """
        if self._state_store is None:
            return
        try:
            self._state_store.set("hal.motor_driver.watchdog_active", bool(self._wd_active))
            self._state_store.set("hal.motor_driver.watchdog_last_feed_ts", float(self._wd_last_feed_ts))
            self._state_store.set("hal.motor_driver.watchdog_fail_count", int(self._wd_fail_count))
        except Exception as exc:
            logger.debug("[Watchdog] state_store update failed: %s", exc)

    # ============ 内部方法 ============

    def _buf_write(self, func: PacketFunction, data: Any) -> None:
        """
        :brief 发送数据包
        :param func: 功能码
        :param data: 数据（可以是 List[int] 或 bytes）
        """
        if not self._port or not self._port.is_open:
            return

        # 统一转换为列表
        if isinstance(data, bytes):
            data_list = list(data)
        else:
            data_list = list(data)

        buf = [0xAA, 0x55, int(func), len(data_list)]
        buf.extend(data_list)
        buf.append(checksum_crc8(bytes(buf[2:])))
        try:
            self._port.write(bytes(buf))
        except Exception as e:
            logger.error(f"Serial write failed: {e}")

    def _pwm_servo_read_and_unpack(self, servo_id: int, cmd: int, fmt: str) -> Optional[Any]:
        """
        :brief PWM舵机读取并解包
        """
        with self._pwm_servo_read_lock:
            self._buf_write(PacketFunction.PACKET_FUNC_PWM_SERVO, [cmd, servo_id])
            try:
                data = self._pwm_servo_queue.get(block=True, timeout=1.0)
                _, _, info = struct.unpack(fmt, data)
                return info
            except queue.Empty:
                return None

    def _bus_servo_read_and_unpack(self, servo_id: int, cmd: int, fmt: str) -> Optional[Tuple]:
        """
        :brief 总线舵机读取并解包
        """
        with self._servo_read_lock:
            self._buf_write(PacketFunction.PACKET_FUNC_BUS_SERVO, [cmd, servo_id])
            try:
                data = self._bus_servo_queue.get(block=True, timeout=1.0)
                _, _, success, *info = struct.unpack(fmt, data)
                if success == 0:
                    return tuple(info)
                return None
            except queue.Empty:
                return None

    # ============ 数据包报告处理 ============

    def _packet_report_sys(self, data: bytes) -> None:
        try:
            self._sys_queue.put_nowait(data)
        except queue.Full:
            pass

    def _packet_report_key(self, data: bytes) -> None:
        try:
            self._key_queue.put_nowait(data)
        except queue.Full:
            pass

    def _packet_report_imu(self, data: bytes) -> None:
        try:
            self._imu_queue.put_nowait(data)
        except queue.Full:
            pass

    def _packet_report_gamepad(self, data: bytes) -> None:
        try:
            self._gamepad_queue.put_nowait(data)
        except queue.Full:
            pass

    def _packet_report_bus_servo(self, data: bytes) -> None:
        try:
            self._bus_servo_queue.put_nowait(data)
        except queue.Full:
            pass

    def _packet_report_pwm_servo(self, data: bytes) -> None:
        try:
            self._pwm_servo_queue.put_nowait(data)
        except queue.Full:
            pass

    def _packet_report_sbus(self, data: bytes) -> None:
        try:
            self._sbus_queue.put_nowait(data)
        except queue.Full:
            pass

    def _recv_task(self) -> None:
        """
        :brief 串口接收任务
        """
        while self._running:
            if self._enable_recv and self._port and self._port.is_open:
                try:
                    recv_data = self._port.read()
                    if recv_data:
                        for dat in recv_data:
                            self._parse_byte(dat)
                except Exception as e:
                    logger.error(f"recv_task error: {e}")
                    time.sleep(0.01)
            else:
                time.sleep(0.01)

        logger.info("MotorDriver recv task ended")

    def _parse_byte(self, dat: int) -> None:
        """
        :brief 解析单字节数据
        """
        if self._state == PacketControllerState.PACKET_CONTROLLER_STATE_STARTBYTE1:
            if dat == 0xAA:
                self._state = PacketControllerState.PACKET_CONTROLLER_STATE_STARTBYTE2

        elif self._state == PacketControllerState.PACKET_CONTROLLER_STATE_STARTBYTE2:
            if dat == 0x55:
                self._state = PacketControllerState.PACKET_CONTROLLER_STATE_FUNCTION
            else:
                self._state = PacketControllerState.PACKET_CONTROLLER_STATE_STARTBYTE1

        elif self._state == PacketControllerState.PACKET_CONTROLLER_STATE_FUNCTION:
            if dat < int(PacketFunction.PACKET_FUNC_NONE):
                self._frame = [dat, 0]
                self._state = PacketControllerState.PACKET_CONTROLLER_STATE_LENGTH
            else:
                self._frame = []
                self._state = PacketControllerState.PACKET_CONTROLLER_STATE_STARTBYTE1

        elif self._state == PacketControllerState.PACKET_CONTROLLER_STATE_LENGTH:
            if dat > 200:
                logger.warning(f"Packet length too large: {dat}, resetting parser")
                self._frame = []
                self._state = PacketControllerState.PACKET_CONTROLLER_STATE_STARTBYTE1
                return
            self._frame[1] = dat
            self._recv_count = 0
            if dat == 0:
                self._state = PacketControllerState.PACKET_CONTROLLER_STATE_CHECKSUM
            else:
                self._state = PacketControllerState.PACKET_CONTROLLER_STATE_DATA

        elif self._state == PacketControllerState.PACKET_CONTROLLER_STATE_DATA:
            self._frame.append(dat)
            self._recv_count += 1
            if self._recv_count >= self._frame[1]:
                self._state = PacketControllerState.PACKET_CONTROLLER_STATE_CHECKSUM

        elif self._state == PacketControllerState.PACKET_CONTROLLER_STATE_CHECKSUM:
            crc8 = checksum_crc8(bytes(self._frame))
            if crc8 == dat:
                func = PacketFunction(self._frame[0])
                data = bytes(self._frame[2:])
                if func in self._parsers:
                    self._parsers[func](data)
            else:
                logger.warning("Packet checksum failed")
            self._state = PacketControllerState.PACKET_CONTROLLER_STATE_STARTBYTE1


# 向后兼容别名
Board = MotorDriver


__all__ = [
    "MotorDriver",
    "Board",  # 向后兼容
    "PacketFunction",
    "PacketReportKeyEvents",
    "SBusStatus",
]
