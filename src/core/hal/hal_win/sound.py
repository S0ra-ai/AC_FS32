'''
:brief Windows 平台音频硬件抽象层
:desc
    提供 Windows 平台下的音频输入输出设备管理和数据流处理功能。

:author k1d
:date 2025/12/28
:version 0.1.0
:history
    0.1.0 - 2025/12/28
        :brief First Commit
'''
import pyaudio
import logging
import threading
from typing import List, Dict, Optional, Tuple, Any

logger = logging.getLogger(__name__)

class AudioDeviceManager:
    def __init__(self):
        self.pa = pyaudio.PyAudio()

    def _get_wasapi_host_api_index(self) -> Optional[int]:
        """查找 Windows WASAPI 主机 API 的索引"""
        for i in range(self.pa.get_host_api_count()):
            api_info = self.pa.get_host_api_info_by_index(i)
            if api_info.get('type') == pyaudio.paWASAPI:
                return i
        return None

    def list_input_devices(self) -> List[Dict[str, Any]]:
        devices = []
        # 优先尝试获取 WASAPI 设备
        host_api_index = self._get_wasapi_host_api_index()
        
        # 如果找不到 WASAPI，则遍历所有设备（默认行为）
        # 这里为了简化，如果指定了 WASAPI，我们只列出该 API 下的设备
        # 否则列出默认 API 的设备
        
        target_api_index = host_api_index if host_api_index is not None else 0
        
        info = self.pa.get_host_api_info_by_index(target_api_index)
        num_devices = int(info.get('deviceCount', 0))
        
        for i in range(0, num_devices):
            # 注意：get_device_info_by_host_api_device_index 需要 host api index 和 该 api 下的 device index
            dev_info = self.pa.get_device_info_by_host_api_device_index(target_api_index, i)
            max_input_channels = int(dev_info.get('maxInputChannels', 0))
            if max_input_channels > 0:
                devices.append({
                    "id": dev_info.get("index"), # 使用全局索引
                    "name": dev_info.get("name"),
                    "channels": max_input_channels,
                    "rate": dev_info.get("defaultSampleRate"),
                    "host_api": "WASAPI" if host_api_index is not None else "Default"
                })
        return devices

    def list_output_devices(self) -> List[Dict[str, Any]]:
        devices = []
        host_api_index = self._get_wasapi_host_api_index()
        target_api_index = host_api_index if host_api_index is not None else 0
        
        info = self.pa.get_host_api_info_by_index(target_api_index)
        num_devices = int(info.get('deviceCount', 0))
        
        for i in range(0, num_devices):
            dev_info = self.pa.get_device_info_by_host_api_device_index(target_api_index, i)
            max_output_channels = int(dev_info.get('maxOutputChannels', 0))
            if max_output_channels > 0:
                devices.append({
                    "id": dev_info.get("index"),
                    "name": dev_info.get("name"),
                    "channels": max_output_channels,
                    "rate": dev_info.get("defaultSampleRate"),
                    "host_api": "WASAPI" if host_api_index is not None else "Default"
                })
        return devices
    
    def terminate(self):
        self.pa.terminate()

class AudioInput:
    def __init__(self, device_id: int, channels: int = 1, rate: int = 44100, chunk: int = 1024,
                 sample_rate: int = None, chunk_size: int = None):
        self.device_id = device_id
        self.channels = channels
        self.rate = sample_rate if sample_rate is not None else rate
        self.chunk = chunk_size if chunk_size is not None else chunk
        self.pa = pyaudio.PyAudio()
        self.stream = None
        self._is_open = False
        self._lock = threading.Lock()

    @property
    def is_open(self) -> bool:
        return self._is_open

    def open(self) -> bool:
        with self._lock:
            if self._is_open:
                return True
            try:
                self.stream = self.pa.open(format=pyaudio.paInt16,
                                           channels=self.channels,
                                           rate=self.rate,
                                           input=True,
                                           input_device_index=self.device_id,
                                           frames_per_buffer=self.chunk)
                self._is_open = True
                logger.info(f"Audio Input {self.device_id} opened.")
                return True
            except Exception as e:
                logger.error(f"Error opening audio input: {e}")
                return False

    def read(self) -> bytes:
        with self._lock:
            if not self._is_open or self.stream is None:
                return b''
            try:
                return self.stream.read(self.chunk, exception_on_overflow=False)
            except Exception as e:
                logger.error(f"Error reading audio: {e}")
                return b''

    def close(self):
        with self._lock:
            if self.stream:
                self.stream.stop_stream()
                self.stream.close()
                self.stream = None
            self._is_open = False
            logger.info(f"Audio Input {self.device_id} closed.")

class AudioOutput:
    def __init__(self, device_id: int, channels: int = 1, rate: int = 44100, chunk: int = 1024):
        self.device_id = device_id
        self.channels = channels
        self.rate = rate
        self.chunk = chunk
        self.pa = pyaudio.PyAudio()
        self.stream = None
        self._is_open = False

    @property
    def is_open(self) -> bool:
        return self._is_open

    def open(self) -> bool:
        try:
            self.stream = self.pa.open(format=pyaudio.paInt16,
                                       channels=self.channels,
                                       rate=self.rate,
                                       output=True,
                                       output_device_index=self.device_id,
                                       frames_per_buffer=self.chunk)
            self._is_open = True
            logger.info(f"Audio Output {self.device_id} opened.")
            return True
        except Exception as e:
            logger.error(f"Error opening audio output: {e}")
            return False

    def write(self, data: bytes):
        if not self._is_open or self.stream is None:
            return
        try:
            self.stream.write(data)
        except Exception as e:
            logger.error(f"Error writing audio: {e}")

    def close(self):
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
        self.pa.terminate()
        self._is_open = False
