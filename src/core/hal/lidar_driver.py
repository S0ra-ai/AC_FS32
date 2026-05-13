"""
:brief LiDAR 设备驱动
:desc MS200/LD19/A1/G4 等 LiDAR 设备的串口通信驱动

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本，支持 MS200 LiDAR
"""

from __future__ import annotations

import time
import struct
import threading
import logging
from typing import List, Optional

from .base import LidarDevice, ScanPoint

logger = logging.getLogger(__name__)

# MS200 协议常量
MS200_HEADER = 0x54
MS200_POINTS_PER_PACKET = 12
MS200_PACKET_SIZE = (
    47  # 1(header) + 1(ver_len) + 2(speed) + 2(start_angle) + 36(12×3) + 2(end_angle) + 2(timestamp) + 1(crc)
)
MS200_DEFAULT_BAUDRATE = 230400

# CRC8 校验表（MS200 协议）
_CRC8_TABLE = [
    0x00,
    0x4D,
    0x9A,
    0xD7,
    0x79,
    0x34,
    0xE3,
    0xAE,
    0xF2,
    0xBF,
    0x68,
    0x25,
    0x8B,
    0xC6,
    0x11,
    0x5C,
    0xA9,
    0xE4,
    0x33,
    0x7E,
    0xD0,
    0x9D,
    0x4A,
    0x07,
    0x5B,
    0x16,
    0xC1,
    0x8C,
    0x22,
    0x6F,
    0xB8,
    0xF5,
    0x1F,
    0x52,
    0x85,
    0xC8,
    0x66,
    0x2B,
    0xFC,
    0xB1,
    0xED,
    0xA0,
    0x77,
    0x3A,
    0x94,
    0xD9,
    0x0E,
    0x43,
    0xB6,
    0xFB,
    0x2C,
    0x61,
    0xCF,
    0x82,
    0x55,
    0x18,
    0x44,
    0x09,
    0xDE,
    0x93,
    0x3D,
    0x70,
    0xA7,
    0xEA,
    0x3E,
    0x73,
    0xA4,
    0xE9,
    0x47,
    0x0A,
    0xDD,
    0x90,
    0xCC,
    0x81,
    0x56,
    0x1B,
    0xB5,
    0xF8,
    0x2F,
    0x62,
    0x97,
    0xDA,
    0x0D,
    0x40,
    0xEE,
    0xA3,
    0x74,
    0x39,
    0x65,
    0x28,
    0xFF,
    0xB2,
    0x1C,
    0x51,
    0x86,
    0xCB,
    0x21,
    0x6C,
    0xBB,
    0xF6,
    0x58,
    0x15,
    0xC2,
    0x8F,
    0xD3,
    0x9E,
    0x49,
    0x04,
    0xAA,
    0xE7,
    0x30,
    0x7D,
    0x88,
    0xC5,
    0x12,
    0x5F,
    0xF1,
    0xBC,
    0x6B,
    0x26,
    0x7A,
    0x37,
    0xE0,
    0xAD,
    0x03,
    0x4E,
    0x99,
    0xD4,
    0x7C,
    0x31,
    0xE6,
    0xAB,
    0x05,
    0x48,
    0x9F,
    0xD2,
    0x8E,
    0xC3,
    0x14,
    0x59,
    0xF7,
    0xBA,
    0x6D,
    0x20,
    0xD5,
    0x98,
    0x4F,
    0x02,
    0xAC,
    0xE1,
    0x36,
    0x7B,
    0x27,
    0x6A,
    0xBD,
    0xF0,
    0x5E,
    0x13,
    0xC4,
    0x89,
    0x63,
    0x2E,
    0xF9,
    0xB4,
    0x1A,
    0x57,
    0x80,
    0xCD,
    0x91,
    0xDC,
    0x0B,
    0x46,
    0xE8,
    0xA5,
    0x72,
    0x3F,
    0xCA,
    0x87,
    0x50,
    0x1D,
    0xB3,
    0xFE,
    0x29,
    0x64,
    0x38,
    0x75,
    0xA2,
    0xEF,
    0x41,
    0x0C,
    0xDB,
    0x96,
    0x42,
    0x0F,
    0xD8,
    0x95,
    0x3B,
    0x76,
    0xA1,
    0xEC,
    0xB0,
    0xFD,
    0x2A,
    0x67,
    0xC9,
    0x84,
    0x53,
    0x1E,
    0xEB,
    0xA6,
    0x71,
    0x3C,
    0x92,
    0xDF,
    0x08,
    0x45,
    0x19,
    0x54,
    0x83,
    0xCE,
    0x60,
    0x2D,
    0xFA,
    0xB7,
    0x5D,
    0x10,
    0xC7,
    0x8A,
    0x24,
    0x69,
    0xBE,
    0xF3,
    0xAF,
    0xE2,
    0x35,
    0x78,
    0xD6,
    0x9B,
    0x4C,
    0x01,
    0xF4,
    0xB9,
    0x6E,
    0x23,
    0x8D,
    0xC0,
    0x17,
    0x5A,
    0x06,
    0x4B,
    0x9C,
    0xD1,
    0x7F,
    0x32,
    0xE5,
    0xA8,
]


def _crc8(data: bytes) -> int:
    """
    :brief CRC8 校验计算 (MS200 协议)
    :param data: 数据字节
    :return: CRC8 校验值
    """
    crc = 0
    for b in data:
        crc = _CRC8_TABLE[(crc ^ b) & 0xFF]
    return crc


class LidarDriver(LidarDevice):
    """
    :brief 串口 LiDAR 驱动
    :desc
        支持 MS200/LD19/A1/G4 LiDAR 的串口通信驱动。
        通过串口接收点云数据包，解析并累积为完整的 360° 扫描。

    :attention
        - MS200/LD19/G4 波特率默认 230400，A1 波特率默认 115200
        - 数据包格式: Header(0x54) + VerLen + Speed(2B) + StartAngle(2B) +
          12×(Distance(2B)+Confidence(1B)) + EndAngle(2B) + Timestamp(2B) + CRC(1B)
    """

    # 支持的 LiDAR 类型配置
    SUPPORTED_TYPES = {
        "MS200": {"baudrate": 230400, "points_per_packet": 12},
        "LD19": {"baudrate": 230400, "points_per_packet": 12},
        "A1": {"baudrate": 115200, "points_per_packet": 12},
        "G4": {"baudrate": 230400, "points_per_packet": 12},
    }

    def __init__(
        self,
        port: str,
        baudrate: int = MS200_DEFAULT_BAUDRATE,
        lidar_type: str = "MS200",
        scan_frequency: int = 10,
    ):
        """
        :brief 初始化 LiDAR 驱动
        :param port: 串口设备路径 (如 "/dev/ttyUSB0" 或 "COM3")
        :param baudrate: 波特率
        :param lidar_type: LiDAR 型号 ("MS200", "LD19", "A1", "G4")
        :param scan_frequency: 目标扫描频率 (Hz)
        """
        super().__init__(port, scan_frequency)
        self._baudrate = baudrate
        self._lidar_type = lidar_type
        self._port = None  # serial.Serial 实例
        self._timeout = 0.5

        # 接收线程
        self._recv_thread: Optional[threading.Thread] = None

        # 扫描数据累积
        self._accumulator: List[ScanPoint] = []
        self._last_angle: float = -1.0
        self._complete_scan: Optional[List[ScanPoint]] = None
        self._scan_lock = threading.RLock()

        # 重连参数
        self._max_reconnect_attempts = 3
        self._reconnect_interval = 2.0

        if lidar_type not in self.SUPPORTED_TYPES:
            logger.warning(f"Unknown LiDAR type '{lidar_type}', using MS200 defaults")

    @property
    def lidar_type(self) -> str:
        """LiDAR 型号"""
        return self._lidar_type

    @property
    def baudrate(self) -> int:
        """波特率"""
        return self._baudrate

    # ============ HAL 基类方法实现 ============

    def open(self) -> bool:
        """
        :brief 打开串口连接并启动接收线程
        :return: 成功返回 True
        """
        if self._is_open:
            return True

        try:
            import serial

            self._port = serial.Serial(
                port=self._device_id,
                baudrate=self._baudrate,
                timeout=self._timeout,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
            )

            self._is_open = True
            self._running = True

            # 启动接收线程
            self._recv_thread = threading.Thread(
                target=self._recv_loop,
                name=f"LidarDriver-Recv-{self._device_id}",
                daemon=True,
            )
            self._recv_thread.start()

            time.sleep(0.3)  # 等待串口稳定
            logger.info(f"LidarDriver opened: {self._device_id} ({self._lidar_type})")
            return True

        except Exception as e:
            logger.error(f"Failed to open LidarDriver on {self._device_id}: {e}")
            self._is_open = False
            return False

    def close(self) -> None:
        """
        :brief 关闭串口连接
        """
        self._running = False

        if self._recv_thread and self._recv_thread.is_alive():
            self._recv_thread.join(timeout=2.0)
        self._recv_thread = None

        if self._port and self._port.is_open:
            self._port.close()

        self._port = None
        self._is_open = False
        logger.info(f"LidarDriver closed: {self._device_id}")

    def get_scan_data(self) -> Optional[List[ScanPoint]]:
        """
        :brief 获取最新一圈完整扫描数据
        :return: ScanPoint 列表，无数据返回 None
        """
        with self._scan_lock:
            if self._complete_scan is not None:
                scan = self._complete_scan
                self._complete_scan = None
                return scan
        return None

    # ============ 数据接收 ============

    def _recv_loop(self) -> None:
        """
        :brief 串口数据接收循环
        :desc 持续读取串口数据，查找包头并解析数据包
        """
        buf = bytearray()
        reconnect_count = 0

        while self._running:
            try:
                if self._port is None or not self._port.is_open:
                    if not self._try_reconnect(reconnect_count):
                        break
                    reconnect_count += 1
                    continue

                # 读取可用数据
                data = self._port.read(MS200_PACKET_SIZE * 4)
                if not data:
                    continue

                reconnect_count = 0  # 成功读取，重置重连计数
                buf.extend(data)

                # 查找并解析数据包
                while len(buf) >= MS200_PACKET_SIZE:
                    # 查找包头
                    header_idx = buf.find(MS200_HEADER)
                    if header_idx < 0:
                        buf.clear()
                        break

                    if header_idx > 0:
                        buf = buf[header_idx:]

                    if len(buf) < MS200_PACKET_SIZE:
                        break

                    packet = bytes(buf[:MS200_PACKET_SIZE])
                    buf = buf[MS200_PACKET_SIZE:]

                    self._parse_packet(packet)

            except OSError as e:
                logger.error(f"Serial read error: {e}")
                if self._running:
                    time.sleep(self._reconnect_interval)
            except Exception as e:
                logger.error(f"Error in LiDAR recv loop: {e}")
                time.sleep(0.01)

    def _try_reconnect(self, attempt: int) -> bool:
        """
        :brief 尝试重新连接串口
        :param attempt: 当前重连次数
        :return: 是否应继续尝试
        """
        if attempt >= self._max_reconnect_attempts:
            logger.error(f"LiDAR reconnect failed after {self._max_reconnect_attempts} attempts")
            return False

        logger.warning(f"LiDAR reconnecting ({attempt + 1}/{self._max_reconnect_attempts})...")
        time.sleep(self._reconnect_interval)

        try:
            import serial

            if self._port:
                try:
                    self._port.close()
                except Exception as e:
                    logger.debug(f"[Cleanup] 关闭串口异常: {e}")

            self._port = serial.Serial(
                port=self._device_id,
                baudrate=self._baudrate,
                timeout=self._timeout,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
            )
            self._is_open = True
            logger.info(f"LiDAR reconnected: {self._device_id}")
            return True
        except Exception as e:
            logger.error(f"LiDAR reconnect attempt failed: {e}")
            return True  # 继续重试

    # ============ MS200 协议解析 ============

    def _parse_packet(self, packet: bytes) -> None:
        """
        :brief 解析 MS200 数据包
        :desc
            包格式 (47 bytes):
            [0]    Header: 0x54
            [1]    VerLen: 版本+点数 (高3位版本, 低5位点数=12)
            [2:4]  Speed: 转速 (度/秒, little-endian)
            [4:6]  StartAngle: 起始角度 (0.01°, little-endian)
            [6:42] Points: 12 × (Distance(2B) + Confidence(1B))
            [42:44] EndAngle: 结束角度 (0.01°, little-endian)
            [44:46] Timestamp: 时间戳 (ms, little-endian)
            [46]   CRC8
        :param packet: 原始数据包字节
        """
        if len(packet) != MS200_PACKET_SIZE:
            return

        if packet[0] != MS200_HEADER:
            return

        # CRC 校验
        calc_crc = _crc8(packet[:-1])
        if calc_crc != packet[-1]:
            logger.debug("LiDAR packet CRC mismatch")
            return

        # 解析角度
        start_angle = struct.unpack_from("<H", packet, 4)[0] * 0.01
        end_angle = struct.unpack_from("<H", packet, 42)[0] * 0.01

        # 计算角度步进
        if end_angle >= start_angle:
            angle_span = end_angle - start_angle
        else:
            angle_span = 360.0 - start_angle + end_angle

        if MS200_POINTS_PER_PACKET > 1:
            angle_step = angle_span / (MS200_POINTS_PER_PACKET - 1)
        else:
            angle_step = 0.0

        # 解析测量点
        points: List[ScanPoint] = []
        for i in range(MS200_POINTS_PER_PACKET):
            offset = 6 + i * 3
            distance_mm = struct.unpack_from("<H", packet, offset)[0]
            confidence = packet[offset + 2]

            angle = start_angle + angle_step * i
            if angle >= 360.0:
                angle -= 360.0

            points.append(
                ScanPoint(
                    angle_deg=round(angle, 2),
                    distance_m=round(distance_mm / 1000.0, 4),
                    quality=confidence,
                )
            )

        self._accumulate_points(points, start_angle)

    def _accumulate_points(self, points: List[ScanPoint], start_angle: float) -> None:
        """
        :brief 累积扫描点，检测完整 360° 扫描
        :param points: 当前包的扫描点
        :param start_angle: 当前包起始角度
        """
        with self._scan_lock:
            # 检测是否跨过 0° (新的一圈开始)
            if self._last_angle > 270.0 and start_angle < 90.0 and self._accumulator:
                # 完成一圈，保存并重置
                self._complete_scan = sorted(self._accumulator, key=lambda p: p.angle_deg)
                self._accumulator = []

            self._accumulator.extend(points)
            self._last_angle = start_angle
