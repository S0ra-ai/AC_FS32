'''
:brief 唤醒词检测模块
:description
    提供唤醒词检测功能，支持唤醒词"小车"的识别。
    采用事件驱动架构，与系统其他模块解耦。

:author s0ra
:date 2026/01/06
:version 0.1.0
:history
    0.1.0 - 2026/01/06
        :brief First Commit
'''
from __future__ import annotations
import logging
import threading
import time
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    pass

import numpy as np

from config import (
    WAKEUP_WORD,
    WAKEUP_ENABLED,
    WAKEUP_SENSITIVITY,
    WAKEUP_SAMPLE_RATE,
    WAKEUP_CHANNELS,
    WAKEUP_CHUNK_SIZE,
    WAKEUP_VAD_ENERGY_THRESHOLD,
    WAKEUP_VAD_SILENCE_THRESHOLD,
    WAKEUP_VAD_SPEECH_THRESHOLD,
    WAKEUP_SPEECH_TIMEOUT,
    WAKEUP_NOISE_FRAMES_NEEDED,
    WAKEUP_MIN_SYLLABLES,
    WAKEUP_MAX_SYLLABLES,
    WAKEUP_MIN_DURATION,
    WAKEUP_MAX_DURATION,
    WAKEUP_MIN_ENERGY,
    WAKEUP_MAX_ENERGY,
    WAKEUP_CONFIRMATION_NEEDED,
    WAKEUP_COOLDOWN,
)

# 同时从config/wakeup_config.py读取参数（如果存在则覆盖）
import sys
import os
from pathlib import Path

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent

# 构建wakeup_config.py的绝对路径
wakeup_config_path = os.path.join(PROJECT_ROOT, "config", "wakeup_config.py")

# 如果配置文件存在，则读取并覆盖默认参数
if os.path.exists(wakeup_config_path):
    try:
        # 读取配置文件内容
        config_vars = {}
        exec(open(wakeup_config_path, encoding='utf-8').read(), config_vars)
        
        # 覆盖参数
        if 'WAKEUP_WORD' in config_vars:
            WAKEUP_WORD = config_vars['WAKEUP_WORD']
        if 'WAKEUP_ENABLED' in config_vars:
            WAKEUP_ENABLED = config_vars['WAKEUP_ENABLED']
        if 'WAKEUP_SENSITIVITY' in config_vars:
            WAKEUP_SENSITIVITY = config_vars['WAKEUP_SENSITIVITY']
        if 'WAKEUP_SAMPLE_RATE' in config_vars:
            WAKEUP_SAMPLE_RATE = config_vars['WAKEUP_SAMPLE_RATE']
        if 'WAKEUP_CHANNELS' in config_vars:
            WAKEUP_CHANNELS = config_vars['WAKEUP_CHANNELS']
        if 'WAKEUP_CHUNK_SIZE' in config_vars:
            WAKEUP_CHUNK_SIZE = config_vars['WAKEUP_CHUNK_SIZE']
        if 'WAKEUP_VAD_ENERGY_THRESHOLD' in config_vars:
            WAKEUP_VAD_ENERGY_THRESHOLD = config_vars['WAKEUP_VAD_ENERGY_THRESHOLD']
        if 'WAKEUP_VAD_SILENCE_THRESHOLD' in config_vars:
            WAKEUP_VAD_SILENCE_THRESHOLD = config_vars['WAKEUP_VAD_SILENCE_THRESHOLD']
        if 'WAKEUP_VAD_SPEECH_THRESHOLD' in config_vars:
            WAKEUP_VAD_SPEECH_THRESHOLD = config_vars['WAKEUP_VAD_SPEECH_THRESHOLD']
        if 'WAKEUP_SPEECH_TIMEOUT' in config_vars:
            WAKEUP_SPEECH_TIMEOUT = config_vars['WAKEUP_SPEECH_TIMEOUT']
        if 'WAKEUP_NOISE_FRAMES_NEEDED' in config_vars:
            WAKEUP_NOISE_FRAMES_NEEDED = config_vars['WAKEUP_NOISE_FRAMES_NEEDED']
        if 'WAKEUP_MIN_SYLLABLES' in config_vars:
            WAKEUP_MIN_SYLLABLES = config_vars['WAKEUP_MIN_SYLLABLES']
        if 'WAKEUP_MAX_SYLLABLES' in config_vars:
            WAKEUP_MAX_SYLLABLES = config_vars['WAKEUP_MAX_SYLLABLES']
        if 'WAKEUP_MIN_DURATION' in config_vars:
            WAKEUP_MIN_DURATION = config_vars['WAKEUP_MIN_DURATION']
        if 'WAKEUP_MAX_DURATION' in config_vars:
            WAKEUP_MAX_DURATION = config_vars['WAKEUP_MAX_DURATION']
        if 'WAKEUP_MIN_ENERGY' in config_vars:
            WAKEUP_MIN_ENERGY = config_vars['WAKEUP_MIN_ENERGY']
        if 'WAKEUP_MAX_ENERGY' in config_vars:
            WAKEUP_MAX_ENERGY = config_vars['WAKEUP_MAX_ENERGY']
        if 'WAKEUP_CONFIRMATION_NEEDED' in config_vars:
            WAKEUP_CONFIRMATION_NEEDED = config_vars['WAKEUP_CONFIRMATION_NEEDED']
        if 'WAKEUP_COOLDOWN' in config_vars:
            WAKEUP_COOLDOWN = config_vars['WAKEUP_COOLDOWN']
    except Exception as e:
        logger.warning(f"读取配置文件 {wakeup_config_path} 失败: {e}")

from .states import (
    KEY_WAKEUP_STATE,
    KEY_WAKEUP_WORD,
    KEY_WAKEUP_ENABLED,
    KEY_WAKEUP_SENSITIVITY,
    KEY_WAKEUP_SAMPLE_RATE,
    KEY_WAKEUP_CHANNELS,
    KEY_WAKEUP_CHUNK_SIZE,
    KEY_WAKEUP_IS_RUNNING,
    STATE_WAKEUP_IDLE,
    STATE_WAKEUP_LISTENING,
    STATE_WAKEUP_DETECTED,
)

from .stream import (
    AudioStreamChannel,
    AudioStreamPublisher,
    AudioStreamSubscriber,
)

from .events import (
    WakeupDetectedEvent,
    WakeupStartEvent,
    WakeupStopEvent,
    WakeupStateChangeEvent,
)


logger = logging.getLogger(__name__)


class WakeupController:
    '''
    :brief 唤醒词检测控制器

    :desc 负责唤醒词的检测、管理和事件发布。
    支持配置唤醒词、灵敏度等参数。

    :example 使用示例
        ```python
        wakeup = WakeupController(
            eventBus=event_bus,
            stateStore=state_store,
            dataBuffer=data_buffer,
            streamChannel=stream_channel
        )
        wakeup.initialize()
        wakeup.start()
        # ... 使用完毕后
        wakeup.shutdown()
        ```
    '''

    def __init__(
        self,
        eventBus,
        stateStore,
        dataBuffer,
        streamChannel: AudioStreamChannel
    ):
        '''
        :brief 初始化唤醒词检测模块

        :param eventBus: 事件总线
        :param stateStore: 状态存储
        :param dataBuffer: 数据缓冲区
        :param streamChannel: 流通道
        '''
        self.eventBus = eventBus
        self.stateStore = stateStore
        self.dataBuffer = dataBuffer
        self.streamChannel = streamChannel
        self.module_name = "WakeupController"

        self._wakeup_word: str = WAKEUP_WORD
        self._enabled: bool = WAKEUP_ENABLED
        self._sensitivity: float = WAKEUP_SENSITIVITY
        self._sample_rate: int = WAKEUP_SAMPLE_RATE
        self._channels: int = WAKEUP_CHANNELS
        self._chunk_size: int = WAKEUP_CHUNK_SIZE

        self._running: bool = False
        self._detect_thread: Optional[threading.Thread] = None
        self._audio_buffer: list = []
        self._speech_active: bool = False
        self._speech_start_time: float = 0.0
        self._speech_timeout: float = WAKEUP_SPEECH_TIMEOUT

        self._vad_energy_threshold: float = WAKEUP_VAD_ENERGY_THRESHOLD
        self._vad_silence_count: int = 0
        self._vad_speech_count: int = 0
        self._vad_silence_threshold: int = WAKEUP_VAD_SILENCE_THRESHOLD
        self._vad_speech_threshold: int = WAKEUP_VAD_SPEECH_THRESHOLD

        self._noise_estimated: bool = False
        self._noise_spectrum: Optional[np.ndarray] = None
        self._noise_frames_collected: int = 0
        self._noise_frames_needed: int = WAKEUP_NOISE_FRAMES_NEEDED
        self._noise_profile: np.ndarray = np.zeros(1024)

        self._confirmation_frames: int = 0
        self._confirmation_needed: int = WAKEUP_CONFIRMATION_NEEDED
        self._last_detection_time: float = 0.0
        self._cooldown: float = WAKEUP_COOLDOWN
        self._energy_history: list = []
        self._energy_history_size: int = 5

        self._wakeup_pattern: dict[str, Any] = {}
        self._pyaudio = None
        self._stream = None

    def initialize(self, **kwargs) -> None:
        '''
        :brief 初始化模块

        :param kwargs: 可选配置参数
        :raises Exception: 初始化失败时抛出异常
        '''
        try:
            self._load_config()
            self._setup_wakeup_pattern()
            self._setup_audio_system()
            self._init_states()
            self.subscribe_events()

            self._initialized = True
            self.stateStore.set(KEY_WAKEUP_IS_RUNNING, False)

            logger.info(f"唤醒词检测模块初始化完成 (唤醒词: '{self._wakeup_word}')")

            auto_start = kwargs.get('auto_start', False)
            if self._enabled and auto_start:
                self.start()

        except Exception as e:
            logger.error(f"唤醒词检测模块初始化失败: {e}")
            self._initialized = False
            raise

    def shutdown(self) -> None:
        '''
        :brief 关闭模块
        '''
        if not self._initialized:
            return

        try:
            self.stop()
            self.unsubscribe_events()
            self._cleanup_audio()

            self._initialized = False
            self.stateStore.set(KEY_WAKEUP_IS_RUNNING, False)

            logger.info("唤醒词检测模块已关闭")

        except Exception as e:
            logger.error(f"关闭唤醒词检测模块时出错: {e}")

    def restart(self, **kwargs) -> None:
        '''
        :brief 重启模块

        :param kwargs: 可选配置参数
        '''
        logger.info("正在重启唤醒词检测模块...")
        self.shutdown()
        self.initialize(**kwargs)

    def subscribe_events(self) -> None:
        '''
        :brief 订阅事件
        '''
        self.eventBus.subscribe(WakeupStartEvent, self._on_start_event)
        self.eventBus.subscribe(WakeupStopEvent, self._on_stop_event)

    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件
        '''
        self.eventBus.unsubscribe(WakeupStartEvent, self._on_start_event)
        self.eventBus.unsubscribe(WakeupStopEvent, self._on_stop_event)

    def _load_config(self) -> None:
        '''
        :brief 加载配置参数
        '''
        self._wakeup_word = self.stateStore.get(KEY_WAKEUP_WORD, WAKEUP_WORD)
        self._enabled = self.stateStore.get(KEY_WAKEUP_ENABLED, WAKEUP_ENABLED)
        self._sensitivity = self.stateStore.get(KEY_WAKEUP_SENSITIVITY, WAKEUP_SENSITIVITY)
        self._sample_rate = self.stateStore.get(KEY_WAKEUP_SAMPLE_RATE, WAKEUP_SAMPLE_RATE)
        self._channels = self.stateStore.get(KEY_WAKEUP_CHANNELS, WAKEUP_CHANNELS)
        self._chunk_size = self.stateStore.get(KEY_WAKEUP_CHUNK_SIZE, WAKEUP_CHUNK_SIZE)

        logger.debug(f"唤醒词配置: word={self._wakeup_word}, enabled={self._enabled}")

    def _setup_wakeup_pattern(self) -> None:
        '''
        :brief 设置唤醒词检测模式
        '''
        self._wakeup_pattern = {
            'name': self._wakeup_word,
            'min_syllables': WAKEUP_MIN_SYLLABLES,
            'max_syllables': WAKEUP_MAX_SYLLABLES,
            'min_duration': WAKEUP_MIN_DURATION,
            'max_duration': WAKEUP_MAX_DURATION,
            'min_energy': WAKEUP_MIN_ENERGY,
            'max_energy': WAKEUP_MAX_ENERGY
        }

    def _setup_audio_system(self) -> None:
        '''
        :brief 设置音频系统
        '''
        import pyaudio
        self._pyaudio = pyaudio.PyAudio()

    def _init_states(self) -> None:
        '''
        :brief 初始化状态存储
        '''
        self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_IDLE)
        self.stateStore.set(KEY_WAKEUP_WORD, self._wakeup_word)
        self.stateStore.set(KEY_WAKEUP_ENABLED, self._enabled)
        self.stateStore.set(KEY_WAKEUP_IS_RUNNING, False)

    def _cleanup_audio(self) -> None:
        '''
        :brief 清理音频资源
        '''
        if self._pyaudio:
            self._pyaudio.terminate()
            self._pyaudio = None

    def start(self) -> bool:
        '''
        :brief 开始唤醒词检测

        :return: 是否成功启动
        '''
        if not self._enabled:
            logger.warning("唤醒词检测未启用")
            return False

        if self._running:
            logger.warning("唤醒词检测已在运行")
            return True

        try:
            import pyaudio
            self._stream = self._pyaudio.open(
                format=pyaudio.paInt16,
                channels=self._channels,
                rate=self._sample_rate,
                input=True,
                frames_per_buffer=self._chunk_size
            )

            self._running = True
            self._detect_thread = threading.Thread(target=self._detect_loop)
            self._detect_thread.daemon = True
            self._detect_thread.start()

            self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_LISTENING)
            self.stateStore.set(KEY_WAKEUP_IS_RUNNING, True)
            logger.info("唤醒词检测已启动")

            return True

        except Exception as e:
            logger.error(f"启动唤醒词检测失败: {e}")
            return False

    def stop(self) -> bool:
        '''
        :brief 停止唤醒词检测

        :return: 是否成功停止
        '''
        if not self._running:
            return True

        try:
            self._running = False
            if self._detect_thread:
                self._detect_thread.join(timeout=1.0)

            if self._stream:
                self._stream.stop_stream()
                self._stream.close()
                self._stream = None

            self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_IDLE)
            self.stateStore.set(KEY_WAKEUP_IS_RUNNING, False)
            logger.info("唤醒词检测已停止")

            return True

        except Exception as e:
            logger.error(f"停止唤醒词检测失败: {e}")
            return False

    def _detect_loop(self) -> None:
        '''
        :brief 唤醒词检测主循环
        '''
        import pyaudio

        logger.info(f"开始监听唤醒词: '{self._wakeup_word}'")

        while self._running:
            try:
                data = self._stream.read(self._chunk_size, exception_on_overflow=False)

                is_speech = self._energy_vad_detect(data)

                if is_speech:
                    if not self._speech_active:
                        self._speech_active = True
                        self._speech_start_time = time.time()
                        self._audio_buffer = [data]
                        self._vad_silence_count = 0
                    else:
                        self._audio_buffer.append(data)
                        self._vad_silence_count = 0

                    if time.time() - self._speech_start_time > self._speech_timeout:
                        self._process_audio()
                else:
                    if self._speech_active:
                        self._vad_silence_count += 1
                        if self._vad_silence_count >= self._vad_silence_threshold:
                            self._process_audio()

            except Exception as e:
                logger.error(f"检测循环错误: {e}")
                time.sleep(0.1)

    def _energy_vad_detect(self, audio_data: bytes) -> bool:
        '''
        :brief 基于能量的VAD检测（带降噪）

        :param audio_data: 音频数据
        :return: 是否为语音
        '''
        audio_np = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32)
        energy = np.mean(np.abs(audio_np))

        if not self._noise_estimated:
            if energy < self._vad_energy_threshold * 0.5:
                self._noise_frames_collected += 1
                self._update_noise_profile(audio_np)

                if self._noise_frames_collected >= self._noise_frames_needed:
                    self._noise_estimated = True
                    logger.info("噪声估计完成，开始降噪处理")
            return False

        if self._noise_estimated:
            audio_np = self._spectral_subtraction(audio_np)
            energy = np.mean(np.abs(audio_np))

        if energy > self._vad_energy_threshold:
            self._vad_speech_count += 1
            self._vad_silence_count = 0
        else:
            self._vad_speech_count = 0
            self._vad_silence_count += 1

        return self._vad_speech_count >= self._vad_speech_threshold

    def _update_noise_profile(self, audio_np: np.ndarray) -> None:
        '''
        :brief 更新噪声谱估计

        :param audio_np: 音频数据
        '''
        frame_size = len(audio_np)
        if frame_size % 2 == 0:
            spectrum = np.fft.rfft(audio_np, n=frame_size)
            power_spectrum = np.abs(spectrum) ** 2
        else:
            spectrum = np.fft.rfft(audio_np, n=frame_size + 1)
            power_spectrum = np.abs(spectrum) ** 2

        if self._noise_spectrum is None:
            self._noise_spectrum = power_spectrum
        else:
            self._noise_spectrum = self._noise_spectrum * 0.9 + power_spectrum * 0.1

    def _spectral_subtraction(self, audio_np: np.ndarray) -> np.ndarray:
        '''
        :brief 谱减法降噪

        :param audio_np: 带噪音频数据
        :return: 降噪后的音频数据
        '''
        frame_size = len(audio_np)
        fft_size = 1
        while fft_size < frame_size * 2:
            fft_size *= 2

        spectrum = np.fft.rfft(audio_np, n=fft_size)
        magnitude = np.abs(spectrum)
        phase = np.angle(spectrum)

        noise_spectrum = np.zeros(fft_size // 2 + 1)
        if self._noise_spectrum is not None:
            min_len = min(len(self._noise_spectrum), len(noise_spectrum))
            noise_spectrum[:min_len] = self._noise_spectrum[:min_len]

        magnitude_cleaned = np.maximum(magnitude - noise_spectrum * 2.0, 0.01)

        snr = magnitude / (noise_spectrum + 1e-10)
        weight = np.minimum(1.0, np.power(snr, 0.3))
        magnitude_cleaned = magnitude_cleaned * weight + magnitude * (1 - weight) * 0.3

        spectrum_cleaned = magnitude_cleaned * np.exp(1j * phase)
        audio_cleaned = np.fft.irfft(spectrum_cleaned, n=fft_size)

        audio_cleaned = audio_cleaned[:frame_size]

        max_val = np.max(np.abs(audio_cleaned))
        if max_val > 32767:
            audio_cleaned = audio_cleaned * 32767 / max_val

        return audio_cleaned

    def _process_audio(self) -> None:
        '''
        :brief 处理收集到的音频数据
        '''
        if not self._audio_buffer:
            self._speech_active = False
            return

        try:
            audio_data = b''.join(self._audio_buffer)
            self._audio_buffer = []
            self._speech_active = False

            if self._detect_wakeup_word(audio_data):
                self._on_wakeup_detected(self._wakeup_word)

        except Exception as e:
            logger.error(f"处理音频数据错误: {e}")

    def _detect_wakeup_word(self, audio_data: bytes) -> bool:
        '''
        :brief 基于音频特征检测唤醒词

        :param audio_data: 音频数据
        :return: 是否检测到唤醒词
        '''
        audio_np = np.frombuffer(audio_data, dtype=np.int16)
        duration = len(audio_np) / self._sample_rate
        energy = np.mean(np.abs(audio_np))

        self._energy_history.append(energy)
        if len(self._energy_history) > self._energy_history_size:
            self._energy_history.pop(0)
        smoothed_energy = np.mean(self._energy_history) if self._energy_history else energy

        syllable_count = self._detect_syllables(audio_np)

        pattern = self._wakeup_pattern

        if not (pattern['min_duration'] < duration < pattern['max_duration']):
            self._confirmation_frames = 0
            return False

        if not (pattern['min_energy'] < smoothed_energy < pattern['max_energy']):
            self._confirmation_frames = 0
            return False

        if not (pattern['min_syllables'] <= syllable_count <= pattern['max_syllables']):
            self._confirmation_frames = 0
            return False

        self._confirmation_frames += 1

        if self._confirmation_frames >= self._confirmation_needed:
            current_time = time.time()
            if current_time - self._last_detection_time < self._cooldown:
                self._confirmation_frames = 0
                return False

            self._last_detection_time = current_time
            self._confirmation_frames = 0

            logger.info(f"唤醒词检测成功: 音节数={syllable_count}, 时长={duration:.2f}s")
            return True

        return False

    def _detect_syllables(self, audio_np: np.ndarray) -> int:
        '''
        :brief 检测音频中的音节数量

        :param audio_np: 音频数据
        :return: 音节数
        '''
        frame_size = int(self._sample_rate * 0.02)
        hop_size = int(frame_size * 0.5)

        frames = []
        for i in range(0, len(audio_np) - frame_size, hop_size):
            frame = audio_np[i:i + frame_size]
            frames.append(frame)

        if not frames:
            return 0

        frame_energies = [np.mean(np.abs(frame)) for frame in frames]
        noise_threshold = np.mean(frame_energies[:10]) if len(frame_energies) > 10 else 0
        speech_threshold = noise_threshold * 3.0

        peaks = []
        for i in range(1, len(frame_energies) - 1):
            if (frame_energies[i] > frame_energies[i - 1] and
                frame_energies[i] > frame_energies[i + 1] and
                frame_energies[i] > speech_threshold):
                peaks.append(i)

        filtered_peaks = []
        for peak in peaks:
            if not filtered_peaks or peak - filtered_peaks[-1] > 2:
                filtered_peaks.append(peak)

        return len(filtered_peaks)

    def _on_wakeup_detected(self, text: str) -> None:
        '''
        :brief 唤醒词检测成功回调

        :param text: 识别文本
        '''
        old_state = self.stateStore.get(KEY_WAKEUP_STATE, STATE_WAKEUP_IDLE)
        self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_DETECTED)

        self.eventBus.publish(WakeupDetectedEvent(
            wakeup_word=text,
            source="wakeup_word"
        ))

        self.eventBus.publish(WakeupStateChangeEvent(
            old_state=old_state,
            new_state=STATE_WAKEUP_DETECTED
        ))

        logger.info(f"唤醒成功! 检测到唤醒词: '{text}'")

        time.sleep(0.5)
        if self._running:
            self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_LISTENING)

    def _on_start_event(self, event: WakeupStartEvent) -> None:
        '''
        :brief 处理启动事件

        :param event: 启动事件
        '''
        self.start()

    def _on_stop_event(self, event: WakeupStopEvent) -> None:
        '''
        :brief 处理停止事件

        :param event: 停止事件
        '''
        self.stop()


__all__ = [
    'WakeupController',
    'AudioStreamChannel',
    'AudioStreamPublisher',
    'AudioStreamSubscriber',
    'KEY_WAKEUP_ENABLED',
    'KEY_WAKEUP_WORD',
    'KEY_WAKEUP_SENSITIVITY',
    'KEY_WAKEUP_SAMPLE_RATE',
    'KEY_WAKEUP_CHANNELS',
    'KEY_WAKEUP_CHUNK_SIZE',
    'KEY_WAKEUP_STATE',
    'KEY_WAKEUP_IS_RUNNING',
    'STATE_WAKEUP_IDLE',
    'STATE_WAKEUP_LISTENING',
    'STATE_WAKEUP_DETECTED',
    'WakeupDetectedEvent',
    'WakeupStartEvent',
    'WakeupStopEvent',
    'WakeupStateChangeEvent',
]
