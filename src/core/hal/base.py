'''
:brief 硬件抽象层基类定义
:description
    定义所有硬件设备的抽象接口，包括视频、音频、电机驱动、LiDAR等。
    所有平台特定实现必须继承这些基类。

:author k1d
:date 2026/02/05
:version 1.2.0
:history
    1.2.0 - 2026/03/22
        :brief MotorDriverBase 新增 servo_reset_to_home() 方法
    1.1.0 - 2026/03/18
        :brief 添加 LidarDevice、ScanPoint、LidarDeviceManager
    1.0.0 - 2026/02/05
        :brief 初始版本，定义核心硬件抽象接口
'''
from __future__ import annotations

import logging
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# 回调类型定义
FrameCallback = Callable[[Any], None]  # 视频帧回调
AudioCallback = Callable[[bytes], None]  # 音频数据回调


@dataclass
class DeviceInfo:
    '''
    :brief 设备信息数据类
    '''
    id: Any  # 设备ID（可能是 int 或 str）
    name: str  # 设备名称
    device_type: str  # 设备类型: camera, microphone, speaker, motor
    extra: Dict[str, Any] = field(default_factory=dict)  # 额外信息


class HALDevice(ABC):
    '''
    :brief 硬件设备抽象基类
    :desc
        所有硬件设备的公共接口，提供统一的生命周期管理和订阅机制。
    '''
    
    def __init__(self, device_id: Any, device_type: str):
        self._device_id = device_id
        self._device_type = device_type
        self._is_open = False
        self._subscribers: List[Callable] = []
        self._lock = threading.RLock()
    
    @property
    def device_id(self) -> Any:
        '''设备ID'''
        return self._device_id
    
    @property
    def device_type(self) -> str:
        '''设备类型'''
        return self._device_type
    
    @property
    def is_open(self) -> bool:
        '''设备是否已打开'''
        return self._is_open
    
    @abstractmethod
    def open(self) -> bool:
        '''
        :brief 打开设备
        :return: 成功返回 True，失败返回 False
        '''
        pass
    
    @abstractmethod
    def close(self) -> None:
        '''
        :brief 关闭设备
        '''
        pass
    
    def subscribe(self, callback: Callable) -> None:
        '''
        :brief 订阅设备数据
        :param callback: 数据回调函数
        '''
        with self._lock:
            if callback not in self._subscribers:
                self._subscribers.append(callback)
                logger.debug(f"Subscriber added to {self._device_type}:{self._device_id}")
    
    def unsubscribe(self, callback: Callable) -> None:
        '''
        :brief 取消订阅
        :param callback: 要移除的回调函数
        '''
        with self._lock:
            if callback in self._subscribers:
                self._subscribers.remove(callback)
                logger.debug(f"Subscriber removed from {self._device_type}:{self._device_id}")
    
    def _notify_subscribers(self, data: Any) -> None:
        '''
        :brief 通知所有订阅者
        :param data: 要广播的数据
        :attention 订阅者回调异常不会影响其他订阅者
        '''
        with self._lock:
            callbacks = self._subscribers.copy()
        
        for callback in callbacks:
            try:
                callback(data)
            except Exception as e:
                logger.error(
                    f"Error in subscriber callback for {self._device_type}:{self._device_id}: {e}"
                )


class VideoDevice(HALDevice):
    '''
    :brief 视频设备抽象基类
    :desc
        摄像头等视频采集设备的抽象接口。
        支持配置分辨率、帧率，提供帧数据订阅机制。
    '''
    
    def __init__(
        self,
        device_id: Any,
        width: int = 640,
        height: int = 480,
        fps: int = 30
    ):
        super().__init__(device_id, "camera")
        self._width = width
        self._height = height
        self._fps = fps
        self._capture_thread: Optional[threading.Thread] = None
        self._running = False
    
    @property
    def width(self) -> int:
        return self._width
    
    @width.setter
    def width(self, value: int):
        self._width = value
    
    @property
    def height(self) -> int:
        return self._height
    
    @height.setter
    def height(self, value: int):
        self._height = value
    
    @property
    def fps(self) -> int:
        return self._fps
    
    @fps.setter
    def fps(self, value: int):
        self._fps = value
    
    @abstractmethod
    def read(self) -> Tuple[bool, Optional[Any]]:
        '''
        :brief 读取一帧图像
        :return: (success, frame) 元组
        '''
        pass
    
    def start_capture(self) -> bool:
        '''
        :brief 启动连续采集模式
        :desc 启动后台线程持续采集并通知订阅者
        :return: 成功返回 True
        '''
        if self._running:
            return True
        
        if not self._is_open:
            if not self.open():
                return False
        
        self._running = True
        self._capture_thread = threading.Thread(
            target=self._capture_loop,
            name=f"VideoCapture-{self._device_id}",
            daemon=True
        )
        self._capture_thread.start()
        logger.info(f"Video capture started: {self._device_id}")
        return True
    
    def stop_capture(self) -> None:
        '''
        :brief 停止连续采集模式
        '''
        self._running = False
        if self._capture_thread and self._capture_thread.is_alive():
            self._capture_thread.join(timeout=2.0)
        self._capture_thread = None
        logger.info(f"Video capture stopped: {self._device_id}")
    
    def _capture_loop(self) -> None:
        '''
        :brief 采集循环（内部使用）
        '''
        import time
        frame_interval = 1.0 / self._fps
        
        while self._running:
            try:
                ret, frame = self.read()
                if ret and frame is not None:
                    self._notify_subscribers(frame)
                time.sleep(frame_interval)
            except Exception as e:
                logger.error(f"Error in video capture loop: {e}")
                time.sleep(0.1)


class AudioInputDevice(HALDevice):
    '''
    :brief 音频输入设备抽象基类
    :desc
        麦克风等音频采集设备的抽象接口。
        支持配置采样率、通道数、块大小，提供音频数据订阅机制。
    '''
    
    def __init__(
        self,
        device_id: Any,
        sample_rate: int = 44100,
        channels: int = 1,
        chunk_size: int = 1024
    ):
        super().__init__(device_id, "microphone")
        self._sample_rate = sample_rate
        self._channels = channels
        self._chunk_size = chunk_size
        self._capture_thread: Optional[threading.Thread] = None
        self._running = False
    
    @property
    def sample_rate(self) -> int:
        return self._sample_rate
    
    @property
    def channels(self) -> int:
        return self._channels
    
    @property
    def chunk_size(self) -> int:
        return self._chunk_size
    
    @abstractmethod
    def read(self) -> Optional[bytes]:
        '''
        :brief 读取一块音频数据
        :return: 音频数据字节，失败返回 None
        '''
        pass
    
    def start_capture(self) -> bool:
        '''
        :brief 启动连续采集模式
        :return: 成功返回 True
        '''
        if self._running:
            return True
        
        if not self._is_open:
            if not self.open():
                return False
        
        self._running = True
        self._capture_thread = threading.Thread(
            target=self._capture_loop,
            name=f"AudioCapture-{self._device_id}",
            daemon=True
        )
        self._capture_thread.start()
        logger.info(f"Audio capture started: {self._device_id}")
        return True
    
    def stop_capture(self) -> None:
        '''
        :brief 停止连续采集模式
        '''
        self._running = False
        if self._capture_thread and self._capture_thread.is_alive():
            self._capture_thread.join(timeout=2.0)
        self._capture_thread = None
        logger.info(f"Audio capture stopped: {self._device_id}")
    
    def _capture_loop(self) -> None:
        '''
        :brief 采集循环（内部使用）
        '''
        import time
        
        while self._running:
            try:
                data = self.read()
                if data:
                    self._notify_subscribers(data)
            except Exception as e:
                logger.error(f"Error in audio capture loop: {e}")
                time.sleep(0.01)


class AudioOutputDevice(HALDevice):
    '''
    :brief 音频输出设备抽象基类
    :desc
        扬声器等音频播放设备的抽象接口。
    '''
    
    def __init__(
        self,
        device_id: Any,
        sample_rate: int = 44100,
        channels: int = 1,
        chunk_size: int = 1024
    ):
        super().__init__(device_id, "speaker")
        self._sample_rate = sample_rate
        self._channels = channels
        self._chunk_size = chunk_size
    
    @property
    def sample_rate(self) -> int:
        return self._sample_rate
    
    @property
    def channels(self) -> int:
        return self._channels
    
    @property
    def chunk_size(self) -> int:
        return self._chunk_size
    
    @abstractmethod
    def write(self, data: bytes) -> bool:
        '''
        :brief 写入音频数据
        :param data: 音频数据字节
        :return: 成功返回 True
        '''
        pass


class MotorDriverBase(HALDevice):
    '''
    :brief 电机驱动抽象基类
    :desc
        小车底盘电机驱动的抽象接口。
        提供电机速度控制、舵机控制、传感器读取等功能。
    '''
    
    def __init__(self, device: str = "/dev/rrc", baudrate: int = 1000000):
        super().__init__(device, "motor")
        self._baudrate = baudrate
    
    @property
    def baudrate(self) -> int:
        return self._baudrate
    
    def is_connected(self) -> bool:
        '''
        :brief 检查是否已连接
        :return: 已连接返回 True
        '''
        return self._is_open
    
    # ============ 电机控制 ============
    
    @abstractmethod
    def set_motor_speed(self, speeds: List[List[int]]) -> bool:
        '''
        :brief 设置电机速度
        :param speeds: [[motor_id, speed], ...] 电机ID和速度列表
        :return: 成功返回 True
        '''
        pass
    
    @abstractmethod
    def set_motor_duty(self, duties: List[List[int]]) -> bool:
        '''
        :brief 设置电机占空比
        :param duties: [[motor_id, duty], ...] 电机ID和占空比列表
        :return: 成功返回 True
        '''
        pass
    
    # ============ PWM舵机控制 ============
    
    @abstractmethod
    def pwm_servo_set_position(self, duration: int, positions: List[List[int]]) -> bool:
        '''
        :brief 设置PWM舵机位置
        :param duration: 执行时间(ms)
        :param positions: [[servo_id, position], ...] 舵机ID和位置列表
        :return: 成功返回 True
        '''
        pass
    
    @abstractmethod
    def pwm_servo_set_offset(self, offsets: List[List[int]]) -> bool:
        '''
        :brief 设置PWM舵机偏移
        :param offsets: [[servo_id, offset], ...] 舵机ID和偏移列表
        :return: 成功返回 True
        '''
        pass
    
    # ============ 总线舵机控制 ============
    
    @abstractmethod
    def bus_servo_set_position(self, duration: int, positions: List[List[int]]) -> bool:
        '''
        :brief 设置总线舵机位置
        :param duration: 执行时间(ms)
        :param positions: [[servo_id, position], ...] 舵机ID和位置列表
        :return: 成功返回 True
        '''
        pass
    
    @abstractmethod
    def bus_servo_stop(self, servo_ids: List[int]) -> bool:
        '''
        :brief 停止总线舵机
        :param servo_ids: 要停止的舵机ID列表
        :return: 成功返回 True
        '''
        pass
    
    # ============ 传感器读取 ============
    
    @abstractmethod
    def get_imu(self) -> Optional[Tuple[float, float, float, float, float, float]]:
        '''
        :brief 获取IMU数据
        :return: (ax, ay, az, gx, gy, gz) 或 None
        '''
        pass
    
    @abstractmethod
    def get_battery(self) -> Optional[int]:
        '''
        :brief 获取电池电量
        :return: 电池电量(mV) 或 None
        '''
        pass
    
    @abstractmethod
    def get_button(self) -> Optional[Tuple[int, int]]:
        '''
        :brief 获取按键状态
        :return: (key_id, state) 或 None
        '''
        pass
    
    # ============ 舵机复位 ============
    
    def servo_reset_to_home(self, duration: int = 500,
                            home_positions: Optional[Dict[str, List[List[int]]]] = None) -> bool:
        '''
        :brief 所有舵机复位到初始位置
        :param duration: 执行时间(ms)
        :param home_positions: 初始位置配置 {"pwm": [[id, pos], ...], "bus": [[id, pos], ...]}
                              为 None 时使用默认中位 (PWM=1500, Bus=500)
        :return: 成功返回 True
        '''
        if home_positions is None:
            home_positions = {}
        
        success = True
        pwm_homes = home_positions.get("pwm", [])
        bus_homes = home_positions.get("bus", [])
        
        if pwm_homes:
            if not self.pwm_servo_set_position(duration, pwm_homes):
                success = False
        
        if bus_homes:
            if not self.bus_servo_set_position(duration, bus_homes):
                success = False
        
        return success
    
    # ============ 其他控制 ============
    
    @abstractmethod
    def set_buzzer(self, freq: int, duration: float) -> bool:
        '''
        :brief 设置蜂鸣器
        :param freq: 频率(Hz)
        :param duration: 持续时间(s)
        :return: 成功返回 True
        '''
        pass
    
    @abstractmethod
    def set_led(self, on: bool) -> bool:
        '''
        :brief 设置LED
        :param on: 开关状态
        :return: 成功返回 True
        '''
        pass


class VideoDeviceManager(ABC):
    '''
    :brief 视频设备管理器抽象基类
    '''
    
    @staticmethod
    @abstractmethod
    def list_devices() -> List[DeviceInfo]:
        '''
        :brief 列出所有可用视频设备
        :return: 设备信息列表
        '''
        pass


class AudioDeviceManager(ABC):
    '''
    :brief 音频设备管理器抽象基类
    '''
    
    @abstractmethod
    def list_input_devices(self) -> List[DeviceInfo]:
        '''
        :brief 列出所有可用音频输入设备
        :return: 设备信息列表
        '''
        pass
    
    @abstractmethod
    def list_output_devices(self) -> List[DeviceInfo]:
        '''
        :brief 列出所有可用音频输出设备
        :return: 设备信息列表
        '''
        pass
    
    @abstractmethod
    def terminate(self) -> None:
        '''
        :brief 释放音频管理器资源
        '''
        pass


@dataclass
class ScanPoint:
    '''
    :brief LiDAR 扫描点数据
    '''
    angle_deg: float = 0.0    # 角度 (度)
    distance_m: float = 0.0   # 距离 (米)
    quality: int = 0          # 信号质量/置信度


# 回调类型定义
ScanCallback = Callable[[List[ScanPoint]], None]  # LiDAR 扫描回调


class LidarDevice(HALDevice):
    '''
    :brief LiDAR 设备抽象基类
    :desc
        激光雷达设备的抽象接口。
        支持启动/停止扫描，提供扫描数据订阅机制。
    '''
    
    def __init__(self, device_id: Any, scan_frequency: int = 10):
        super().__init__(device_id, "lidar")
        self._scan_frequency = scan_frequency
        self._scan_thread: Optional[threading.Thread] = None
        self._running = False
        self._latest_scan: Optional[List[ScanPoint]] = None
    
    @property
    def scan_frequency(self) -> int:
        '''扫描频率 (Hz)'''
        return self._scan_frequency
    
    @scan_frequency.setter
    def scan_frequency(self, value: int):
        self._scan_frequency = value
    
    @abstractmethod
    def get_scan_data(self) -> Optional[List[ScanPoint]]:
        '''
        :brief 获取最新一圈完整扫描数据
        :return: ScanPoint 列表，无数据返回 None
        '''
        pass
    
    def start_scan(self) -> bool:
        '''
        :brief 启动连续扫描模式
        :desc 启动后台线程持续扫描并通知订阅者
        :return: 成功返回 True
        '''
        if self._running:
            return True
        
        if not self._is_open:
            if not self.open():
                return False
        
        self._running = True
        self._scan_thread = threading.Thread(
            target=self._scan_loop,
            name=f"LidarScan-{self._device_id}",
            daemon=True
        )
        self._scan_thread.start()
        logger.info(f"LiDAR scan started: {self._device_id}")
        return True
    
    def stop_scan(self) -> None:
        '''
        :brief 停止连续扫描模式
        '''
        self._running = False
        if self._scan_thread and self._scan_thread.is_alive():
            self._scan_thread.join(timeout=2.0)
        self._scan_thread = None
        logger.info(f"LiDAR scan stopped: {self._device_id}")
    
    def _scan_loop(self) -> None:
        '''
        :brief 扫描循环（内部使用）
        '''
        import time
        scan_interval = 1.0 / self._scan_frequency
        
        while self._running:
            try:
                scan = self.get_scan_data()
                if scan is not None:
                    with self._lock:
                        self._latest_scan = scan
                    self._notify_subscribers(scan)
                time.sleep(scan_interval)
            except Exception as e:
                logger.error(f"Error in LiDAR scan loop: {e}")
                time.sleep(0.1)


class LidarDeviceManager(ABC):
    '''
    :brief LiDAR 设备管理器抽象基类
    '''
    
    @staticmethod
    @abstractmethod
    def list_devices() -> List[DeviceInfo]:
        '''
        :brief 列出所有可用 LiDAR 设备
        :return: 设备信息列表
        '''
        pass


__all__ = [
    'DeviceInfo',
    'HALDevice',
    'VideoDevice',
    'AudioInputDevice',
    'AudioOutputDevice',
    'MotorDriverBase',
    'LidarDevice',
    'ScanPoint',
    'VideoDeviceManager',
    'AudioDeviceManager',
    'LidarDeviceManager',
    'FrameCallback',
    'AudioCallback',
    'ScanCallback',
]
