'''
:brief Linux 平台音频设备驱动
:desc 基于 pyalsaaudio 的 ALSA 音频驱动实现

:author k1d
:date 2026/02/05
:version 1.0.0
:history
    1.0.0 - 2026/02/05
        :brief 初始版本
'''
from __future__ import annotations

import logging
import threading
from typing import Any, Dict, List, Optional

from ..base import AudioInputDevice, AudioOutputDevice, AudioDeviceManager as BaseAudioDeviceManager, DeviceInfo

logger = logging.getLogger(__name__)

# 尝试导入 alsaaudio
_ALSA_AVAILABLE = False
try:
    import alsaaudio
    _ALSA_AVAILABLE = True
except ImportError:
    alsaaudio = None  # type: ignore
    logger.warning("pyalsaaudio not available")


class AudioInput(AudioInputDevice):
    '''
    :brief Linux ALSA 音频输入设备
    '''
    
    def __init__(
        self,
        device_id: Any = "default",
        sample_rate: int = 44100,
        channels: int = 1,
        chunk_size: int = 1024
    ):
        super().__init__(device_id, sample_rate, channels, chunk_size)
        self._pcm = None
    
    def open(self) -> bool:
        '''
        :brief 打开音频输入设备
        '''
        if self._is_open:
            return True
        
        if not _ALSA_AVAILABLE:
            logger.error("pyalsaaudio not available")
            return False
        
        try:
            device_name = self._device_id if isinstance(self._device_id, str) else "default"
            
            self._pcm = alsaaudio.PCM(
                type=alsaaudio.PCM_CAPTURE,
                mode=alsaaudio.PCM_NORMAL,
                device=device_name
            )
            
            self._pcm.setchannels(self._channels)
            self._pcm.setrate(self._sample_rate)
            self._pcm.setformat(alsaaudio.PCM_FORMAT_S16_LE)
            self._pcm.setperiodsize(self._chunk_size)
            
            self._is_open = True
            logger.info(f"AudioInput opened: {device_name}, rate={self._sample_rate}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to open AudioInput: {e}")
            return False
    
    def close(self) -> None:
        '''
        :brief 关闭音频输入设备
        '''
        self.stop_capture()
        
        if self._pcm:
            self._pcm.close()
        
        self._pcm = None
        self._is_open = False
        logger.info("AudioInput closed")
    
    def read(self) -> Optional[bytes]:
        '''
        :brief 读取音频数据
        '''
        if not self._is_open or not self._pcm:
            return None
        
        try:
            length, data = self._pcm.read()
            if length > 0:
                return data
            return None
        except Exception as e:
            logger.error(f"Failed to read audio: {e}")
            return None


class AudioOutput(AudioOutputDevice):
    '''
    :brief Linux ALSA 音频输出设备
    '''
    
    def __init__(
        self,
        device_id: Any = "default",
        sample_rate: int = 44100,
        channels: int = 1,
        chunk_size: int = 1024
    ):
        super().__init__(device_id, sample_rate, channels, chunk_size)
        self._pcm = None
    
    def open(self) -> bool:
        '''
        :brief 打开音频输出设备
        '''
        if self._is_open:
            return True
        
        if not _ALSA_AVAILABLE:
            logger.error("pyalsaaudio not available")
            return False
        
        try:
            device_name = self._device_id if isinstance(self._device_id, str) else "default"
            
            self._pcm = alsaaudio.PCM(
                type=alsaaudio.PCM_PLAYBACK,
                mode=alsaaudio.PCM_NORMAL,
                device=device_name
            )
            
            self._pcm.setchannels(self._channels)
            self._pcm.setrate(self._sample_rate)
            self._pcm.setformat(alsaaudio.PCM_FORMAT_S16_LE)
            self._pcm.setperiodsize(self._chunk_size)
            
            self._is_open = True
            logger.info(f"AudioOutput opened: {device_name}, rate={self._sample_rate}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to open AudioOutput: {e}")
            return False
    
    def close(self) -> None:
        '''
        :brief 关闭音频输出设备
        '''
        if self._pcm:
            self._pcm.close()
        
        self._pcm = None
        self._is_open = False
        logger.info("AudioOutput closed")
    
    def write(self, data: bytes) -> bool:
        '''
        :brief 写入音频数据（分块写入，每块 periodsize 帧）
        :param data: PCM 音频数据 (int16 格式)
        '''
        if not self._is_open or not self._pcm:
            logger.warning("AudioOutput.write() called but device not open")
            return False
        
        try:
            # 每帧字节数: channels * 2 (int16)
            frame_bytes = self._channels * 2
            chunk_bytes = self._chunk_size * frame_bytes
            total_frames = len(data) // frame_bytes
            written_frames = 0
            offset = 0
            
            while offset < len(data):
                chunk = data[offset:offset + chunk_bytes]
                # 末尾不足一个 period 时补静音
                if len(chunk) < chunk_bytes:
                    chunk = chunk + b'\x00' * (chunk_bytes - len(chunk))
                self._pcm.write(chunk)
                written_frames += self._chunk_size
                offset += chunk_bytes
            
            logger.debug(f"AudioOutput wrote {total_frames} frames ({len(data)} bytes)")
            return True
        except Exception as e:
            logger.error(f"Failed to write audio: {e}")
            return False


class AudioDeviceManager(BaseAudioDeviceManager):
    '''
    :brief Linux ALSA 音频设备管理器
    '''
    
    def __init__(self):
        self._initialized = True
    
    def list_input_devices(self) -> List[DeviceInfo]:
        '''
        :brief 列出所有可用音频输入设备
        '''
        devices = []
        
        if not _ALSA_AVAILABLE:
            return devices
        
        try:
            # 获取 PCM 设备列表
            pcm_devices = alsaaudio.pcms(alsaaudio.PCM_CAPTURE)
            
            for i, name in enumerate(pcm_devices):
                devices.append(DeviceInfo(
                    id=name,
                    name=name,
                    device_type="microphone",
                    extra={"backend": "alsa", "rate": 44100}
                ))
        except Exception as e:
            logger.error(f"Failed to list input devices: {e}")
        
        return devices
    
    def list_output_devices(self) -> List[DeviceInfo]:
        '''
        :brief 列出所有可用音频输出设备
        '''
        devices = []
        
        if not _ALSA_AVAILABLE:
            return devices
        
        try:
            pcm_devices = alsaaudio.pcms(alsaaudio.PCM_PLAYBACK)
            
            for i, name in enumerate(pcm_devices):
                devices.append(DeviceInfo(
                    id=name,
                    name=name,
                    device_type="speaker",
                    extra={"backend": "alsa", "rate": 44100}
                ))
        except Exception as e:
            logger.error(f"Failed to list output devices: {e}")
        
        return devices
    
    def terminate(self) -> None:
        '''
        :brief 释放资源
        '''
        pass


__all__ = ['AudioInput', 'AudioOutput', 'AudioDeviceManager']
