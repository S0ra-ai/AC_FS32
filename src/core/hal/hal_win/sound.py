'''
:brief Windows 平台音频硬件抽象层
:desc
    提供 Windows 平台下的音频输入输出设备管理和数据流处理功能。

:author k1d
:date 2025/12/28
:version 0.8.0
:history
    0.8.0 - 2026/03/23
        :brief _resample() 升级为 audioop.ratecv() 多相滤波器，保留线性插值兜底；
               消除 MainController 中的重复重采样，由 AudioOutput 统一处理
    0.7.0 - 2026/03/23
        :brief AudioOutput.write() 新增自动重采样：当设备采样率与请求不一致时线性插值
    0.6.0 - 2026/03/21
        :brief 修复6处except Exception: pass静默吞错, 改为logger.warning记录异常
    0.5.0 - 2026/03/21
        :brief 修复 AudioOutput.close() 调用 pa.terminate() 导致 PortAudio 段错误;
               close() 仅关闭流，新增 dispose() 用于最终释放
    0.4.0 - 2026/03/21
        :brief AudioOutput.open() 新增采样率自动降级与失败标记
    0.3.0 - 2026/03/20
        :brief AudioDeviceManager 继承基类，返回 DeviceInfo 统一接口
    0.2.0 - 2026/03/20
        :brief AudioInput/AudioOutput 继承 HAL 基类，统一参数命名
    0.1.0 - 2025/12/28
        :brief First Commit
'''
import logging
import struct
import threading
from typing import List, Dict, Optional, Tuple, Any

from ..base import AudioInputDevice, AudioOutputDevice, AudioDeviceManager as BaseAudioDeviceManager, DeviceInfo

try:
    import pyaudio
except ImportError:
    pyaudio = None  # type: ignore

logger = logging.getLogger(__name__)


def _require_pyaudio() -> None:
    if pyaudio is None:
        raise RuntimeError("PyAudio not installed, Windows audio HAL is unavailable")

class AudioDeviceManager(BaseAudioDeviceManager):
    '''
    :brief Windows PyAudio 音频设备管理器
    '''
    
    def __init__(self):
        _require_pyaudio()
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
        _require_pyaudio()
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
        :brief 关闭音频输入流（可重新 open）
        '''
        self.stop_capture()
        with self._lock:
            if self.stream:
                try:
                    self.stream.stop_stream()
                except Exception as e:
                    logger.warning(f"AudioInput stop_stream failed: {e}")
                try:
                    self.stream.close()
                except Exception as e:
                    logger.warning(f"AudioInput stream close failed: {e}")
                self.stream = None
            self._is_open = False
            logger.info(f"AudioInput {self._device_id} closed")

    def dispose(self) -> None:
        '''
        :brief 释放所有资源（仅在系统关闭时调用）
        :desc 关闭流并终止 PyAudio 实例，调用后不可再 open
        '''
        self.close()
        with self._lock:
            if self.pa:
                try:
                    self.pa.terminate()
                except Exception as e:
                    logger.warning(f"AudioInput PyAudio terminate failed: {e}")
                self.pa = None

class AudioOutput(AudioOutputDevice):
    '''
    :brief Windows PyAudio 音频输出设备
    :desc
        支持采样率自动降级: 如果请求的采样率不被设备支持,
        会依次尝试常见采样率 (44100/48000/22050/16000/8000/96000)。
        降级成功后调用方可通过 sample_rate 属性获取实际采样率,
        与 requested_sample_rate 对比判断是否需要重采样。
    '''

    _FALLBACK_RATES = [44100, 48000, 22050, 16000, 8000, 96000]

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
        _require_pyaudio()
        self.pa = pyaudio.PyAudio()
        self.stream = None
        self._requested_sample_rate = sample_rate
        self._last_working_rate: Optional[int] = None
        self._open_failed = False
        self._open_lock = threading.Lock()

    @property
    def requested_sample_rate(self) -> int:
        '''
        :brief 返回构造时请求的采样率 (可能与实际不同)
        '''
        return self._requested_sample_rate

    @property
    def open_failed(self) -> bool:
        '''
        :brief 所有采样率均尝试失败后为 True, 避免反复重试
        '''
        return self._open_failed

    def open(self) -> bool:
        '''
        :brief 打开音频输出流, 支持采样率自动降级
        :desc 线程安全; 首次降级后缓存成功的采样率, 后续 open 直接使用
        '''
        with self._open_lock:
            if self._is_open:
                return True
            if self._open_failed:
                return False

            # 优先使用上次成功的采样率
            rates_to_try = []
            if self._last_working_rate:
                rates_to_try.append(self._last_working_rate)
            if self._requested_sample_rate not in rates_to_try:
                rates_to_try.append(self._requested_sample_rate)
            for r in self._FALLBACK_RATES:
                if r not in rates_to_try:
                    rates_to_try.append(r)

            for rate in rates_to_try:
                try:
                    self.stream = self.pa.open(format=pyaudio.paInt16,
                                               channels=self._channels,
                                               rate=rate,
                                               output=True,
                                               output_device_index=self._device_id,
                                               frames_per_buffer=self._chunk_size)
                    if rate != self._requested_sample_rate and rate != self._last_working_rate:
                        logger.warning(
                            f"AudioOutput: 请求采样率 {self._requested_sample_rate} 不被支持, "
                            f"降级到 {rate}")
                    self._last_working_rate = rate
                    self._sample_rate = rate
                    self._is_open = True
                    logger.info(f"AudioOutput {self._device_id} opened, rate={rate}")
                    return True
                except Exception:
                    continue

            self._open_failed = True
            logger.error(
                f"AudioOutput {self._device_id}: 所有采样率均不被支持 "
                f"(尝试: {rates_to_try}), 放弃打开")
            return False

    def write(self, data: bytes) -> bool:
        '''
        :brief 写入音频数据，自动重采样
        :desc 当设备实际采样率与请求采样率不一致时，
              通过 audioop 多相滤波器自动重采样，确保音频音调和速度正确。
        :param data: 音频数据字节（int16 PCM）
        :return 成功返回 True
        '''
        if not self._is_open or self.stream is None:
            return False
        try:
            if self._sample_rate != self._requested_sample_rate:
                data = self._resample(data, self._requested_sample_rate,
                                      self._sample_rate, self._channels)
            self.stream.write(data)
            return True
        except Exception as e:
            logger.error(f"Error writing audio: {e}")
            return False

    @staticmethod
    def _resample(data: bytes, from_rate: int, to_rate: int, channels: int = 1) -> bytes:
        '''
        :brief 高质量重采样（audioop 多相滤波器 → 线性插值兜底）
        :param data: 原始 PCM int16 数据
        :param from_rate: 源采样率
        :param to_rate: 目标采样率
        :param channels: 通道数
        :return 重采样后的 PCM 数据
        '''
        if from_rate == to_rate:
            return data
        # 优先使用 audioop（多相滤波器，音质远优于线性插值）
        try:
            import audioop
            resampled, _ = audioop.ratecv(data, 2, channels, from_rate, to_rate, None)
            return resampled
        except ImportError:
            pass
        except Exception as e:
            logger.debug(f"audioop resample failed: {e}, falling back to linear")
        # 兜底：线性插值
        return AudioOutput._resample_linear(data, from_rate, to_rate, channels)

    @staticmethod
    def _resample_linear(data: bytes, from_rate: int, to_rate: int, channels: int = 1) -> bytes:
        '''
        :brief 线性插值重采样（兜底方案）
        '''
        sample_width = 2  # int16
        n_frames = len(data) // (sample_width * channels)
        if n_frames == 0:
            return data
        n_samples = n_frames * channels
        samples = struct.unpack(f'<{n_samples}h', data[:n_samples * sample_width])

        ratio = from_rate / to_rate
        new_n_frames = int(n_frames / ratio)
        result = []
        for i in range(new_n_frames):
            src_idx = i * ratio
            idx0 = int(src_idx)
            frac = src_idx - idx0
            idx1 = min(idx0 + 1, n_frames - 1)
            for ch in range(channels):
                s0 = samples[idx0 * channels + ch]
                s1 = samples[idx1 * channels + ch]
                val = int(s0 + (s1 - s0) * frac)
                val = max(-32768, min(32767, val))
                result.append(val)

        return struct.pack(f'<{len(result)}h', *result)

    def close(self) -> None:
        '''
        :brief 关闭音频输出流（可重新 open）
        :desc 仅关闭流，不终止 PyAudio 实例。
              解决: 之前每次 close 都调用 pa.terminate() 导致 PortAudio
              引用计数提前归零，AudioInput 再次 read 时触发段错误。
        '''
        with self._open_lock:
            if self.stream:
                try:
                    self.stream.stop_stream()
                except Exception as e:
                    logger.warning(f"AudioOutput stop_stream failed: {e}")
                try:
                    self.stream.close()
                except Exception as e:
                    logger.warning(f"AudioOutput stream close failed: {e}")
                self.stream = None
            self._is_open = False
            logger.info(f"AudioOutput {self._device_id} closed")

    def dispose(self) -> None:
        '''
        :brief 释放所有资源（仅在系统关闭时调用）
        :desc 关闭流并终止 PyAudio 实例，调用后不可再 open
        '''
        self.close()
        with self._open_lock:
            if self.pa:
                try:
                    self.pa.terminate()
                except Exception as e:
                    logger.warning(f"AudioOutput PyAudio terminate failed: {e}")
                self.pa = None
