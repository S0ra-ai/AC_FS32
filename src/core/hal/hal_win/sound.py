'''
:brief Windows 平台音频硬件抽象层
:desc
    提供 Windows 平台下的音频输入输出设备管理和数据流处理功能。

:author k1d
:date 2025/12/28
:version 0.3.0
:history
    0.3.0 - 2026/03/20
        :brief AudioDeviceManager 继承基类，返回 DeviceInfo 统一接口
    0.2.0 - 2026/03/20
        :brief AudioInput/AudioOutput 继承 HAL 基类，统一参数命名
    0.1.0 - 2025/12/28
        :brief First Commit
'''
import pyaudio
import logging
import threading
from typing import List, Dict, Optional, Tuple, Any

from ..base import AudioInputDevice, AudioOutputDevice, AudioDeviceManager as BaseAudioDeviceManager, DeviceInfo

logger = logging.getLogger(__name__)

class AudioDeviceManager(BaseAudioDeviceManager):
    '''
    :brief Windows PyAudio 音频设备管理器
    '''
    
    def __init__(self):
        self.pa = pyaudio.PyAudio()

    def _get_wasapi_host_api_index(self) -> Optional[int]:
        '''
        :brief 查找 Windows WASAPI 主机 API 的索引
        '''
        for i in range(self.pa.get_host_api_count()):
            api_info = self.pa.get_host_api_info_by_index(i)
            if api_info.get('type') == pyaudio.paWASAPI:
                return i
        return None

    def list_input_devices(self) -> List[DeviceInfo]:
        '''
        :brief 列出所有可用音频输入设备
        '''
        devices = []
        host_api_index = self._get_wasapi_host_api_index()
        target_api_index = host_api_index if host_api_index is not None else 0
        
        info = self.pa.get_host_api_info_by_index(target_api_index)
        num_devices = int(info.get('deviceCount', 0))
        
        for i in range(0, num_devices):
            dev_info = self.pa.get_device_info_by_host_api_device_index(target_api_index, i)
            max_input_channels = int(dev_info.get('maxInputChannels', 0))
            if max_input_channels > 0:
                devices.append(DeviceInfo(
                    id=dev_info.get("index"),
                    name=dev_info.get("name", ""),
                    device_type="microphone",
                    extra={
                        "channels": max_input_channels,
                        "rate": dev_info.get("defaultSampleRate", 44100),
                        "host_api": "WASAPI" if host_api_index is not None else "Default"
                    }
                ))
        return devices

    def list_output_devices(self) -> List[DeviceInfo]:
        '''
        :brief 列出所有可用音频输出设备
        '''
        devices = []
        host_api_index = self._get_wasapi_host_api_index()
        target_api_index = host_api_index if host_api_index is not None else 0
        
        info = self.pa.get_host_api_info_by_index(target_api_index)
        num_devices = int(info.get('deviceCount', 0))
        
        for i in range(0, num_devices):
            dev_info = self.pa.get_device_info_by_host_api_device_index(target_api_index, i)
            max_output_channels = int(dev_info.get('maxOutputChannels', 0))
            if max_output_channels > 0:
                devices.append(DeviceInfo(
                    id=dev_info.get("index"),
                    name=dev_info.get("name", ""),
                    device_type="speaker",
                    extra={
                        "channels": max_output_channels,
                        "rate": dev_info.get("defaultSampleRate", 44100),
                        "host_api": "WASAPI" if host_api_index is not None else "Default"
                    }
                ))
        return devices
    
    def terminate(self):
        '''
        :brief 释放 PyAudio 资源
        '''
        self.pa.terminate()

class AudioInput(AudioInputDevice):
    '''
    :brief Windows PyAudio 音频输入设备
    '''

    def __init__(
        self,
        device_id: int = 0,
        sample_rate: int = 44100,
        channels: int = 1,
        chunk_size: int = 1024
    ):
        '''
        :brief 初始化音频输入设备
        :param device_id: PyAudio 设备索引
        :param sample_rate: 采样率
        :param channels: 通道数
        :param chunk_size: 每次读取的帧数
        '''
        super().__init__(device_id, sample_rate, channels, chunk_size)
        self.pa = pyaudio.PyAudio()
        self.stream = None
        self._lock = threading.Lock()

    def open(self) -> bool:
        '''
        :brief 打开音频输入流
        '''
        with self._lock:
            if self._is_open:
                return True
            try:
                self.stream = self.pa.open(format=pyaudio.paInt16,
                                           channels=self._channels,
                                           rate=self._sample_rate,
                                           input=True,
                                           input_device_index=self._device_id,
                                           frames_per_buffer=self._chunk_size)
                self._is_open = True
                logger.info(f"AudioInput {self._device_id} opened, rate={self._sample_rate}")
                return True
            except Exception as e:
                logger.error(f"Error opening audio input: {e}")
                return False

    def read(self) -> Optional[bytes]:
        '''
        :brief 读取一块音频数据
        :return 音频数据字节，失败返回 None
        '''
        with self._lock:
            if not self._is_open or self.stream is None:
                return None
            try:
                return self.stream.read(self._chunk_size, exception_on_overflow=False)
            except Exception as e:
                logger.error(f"Error reading audio: {e}")
                return None

    def close(self) -> None:
        '''
        :brief 关闭音频输入流
        '''
        self.stop_capture()
        with self._lock:
            if self.stream:
                self.stream.stop_stream()
                self.stream.close()
                self.stream = None
            self._is_open = False
            logger.info(f"AudioInput {self._device_id} closed")

class AudioOutput(AudioOutputDevice):
    '''
    :brief Windows PyAudio 音频输出设备
    '''

    def __init__(
        self,
        device_id: int = 0,
        sample_rate: int = 44100,
        channels: int = 1,
        chunk_size: int = 1024
    ):
        '''
        :brief 初始化音频输出设备
        :param device_id: PyAudio 设备索引
        :param sample_rate: 采样率
        :param channels: 通道数
        :param chunk_size: 每次写入的帧数
        '''
        super().__init__(device_id, sample_rate, channels, chunk_size)
        self.pa = pyaudio.PyAudio()
        self.stream = None

    def open(self) -> bool:
        '''
        :brief 打开音频输出流
        '''
        if self._is_open:
            return True
        try:
            self.stream = self.pa.open(format=pyaudio.paInt16,
                                       channels=self._channels,
                                       rate=self._sample_rate,
                                       output=True,
                                       output_device_index=self._device_id,
                                       frames_per_buffer=self._chunk_size)
            self._is_open = True
            logger.info(f"AudioOutput {self._device_id} opened, rate={self._sample_rate}")
            return True
        except Exception as e:
            logger.error(f"Error opening audio output: {e}")
            return False

    def write(self, data: bytes) -> bool:
        '''
        :brief 写入音频数据
        :param data: 音频数据字节
        :return 成功返回 True
        '''
        if not self._is_open or self.stream is None:
            return False
        try:
            self.stream.write(data)
            return True
        except Exception as e:
            logger.error(f"Error writing audio: {e}")
            return False

    def close(self) -> None:
        '''
        :brief 关闭音频输出流
        '''
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None
        self.pa.terminate()
        self._is_open = False
        logger.info(f"AudioOutput {self._device_id} closed")
