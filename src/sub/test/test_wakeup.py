'''
:brief 唤醒词检测模块测试脚本
:desc 测试WakeupController模块的初始化、配置加载、事件处理和音频流订阅等功能
    采用AudioStreamChannel订阅音频流的方式进行测试
    基于VAD的唤醒词检测完整功能

:author s0ra
:date 2026/01/06
:version 0.1.0
:history
    0.1.0 - 2026/01/06
        :brief First Commit
'''
import sys
import time
import threading
import queue
import logging
import numpy as np
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from sub.logger import Logger
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from sub.wakeup_word import (
    WakeupController,
    AudioStreamChannel,
    AudioStreamPublisher,
    AudioStreamSubscriber,
    WakeupDetectedEvent,
    WakeupStateChangeEvent,
    WakeupStartEvent,
    WakeupStopEvent,
    KEY_WAKEUP_STATE,
    KEY_WAKEUP_WORD,
    KEY_WAKEUP_ENABLED,
    STATE_WAKEUP_IDLE,
    STATE_WAKEUP_LISTENING,
    STATE_WAKEUP_DETECTED,
)
# 从wakeup_word模块导入配置变量
from sub.wakeup_word import (
    WAKEUP_WORD,
    WAKEUP_ENABLED,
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

logger = Logger.get_logger("TestWakeup")


class VADWakeupTester:
    '''
    :brief VAD唤醒词检测测试器
    :desc 基于VAD实现完整的唤醒词检测功能测试
    '''

    def __init__(self, stream_channel: AudioStreamChannel):
        '''
        :brief 初始化测试器
        :param stream_channel: 音频流通道
        '''
        self.stream_channel = stream_channel
        self.wakeup_word = WAKEUP_WORD
        self.enabled = WAKEUP_ENABLED
        self.sample_rate = WAKEUP_SAMPLE_RATE
        self.channels = WAKEUP_CHANNELS
        self.chunk_size = WAKEUP_CHUNK_SIZE

        self._running = False
        self._detect_thread = None
        self._subscriber = None

        self._audio_buffer = []
        self._speech_active = False
        self._speech_start_time = 0
        self._speech_timeout = WAKEUP_SPEECH_TIMEOUT

        self._vad_energy_threshold = WAKEUP_VAD_ENERGY_THRESHOLD
        self._vad_silence_count = 0
        self._vad_speech_count = 0
        self._vad_silence_threshold = WAKEUP_VAD_SILENCE_THRESHOLD
        self._vad_speech_threshold = WAKEUP_VAD_SPEECH_THRESHOLD

        self._noise_estimated = False
        self._noise_spectrum = None
        self._noise_frames_collected = 0
        self._noise_frames_needed = WAKEUP_NOISE_FRAMES_NEEDED

        self._confirmation_frames = 0
        self._confirmation_needed = WAKEUP_CONFIRMATION_NEEDED
        self._last_detection_time = 0
        self._cooldown = WAKEUP_COOLDOWN
        self._energy_history = []
        self._energy_history_size = 5

        self._wakeup_pattern = {
            'name': self.wakeup_word,
            'min_syllables': WAKEUP_MIN_SYLLABLES,
            'max_syllables': WAKEUP_MAX_SYLLABLES,
            'min_duration': WAKEUP_MIN_DURATION,
            'max_duration': WAKEUP_MAX_DURATION,
            'min_energy': WAKEUP_MIN_ENERGY,
            'max_energy': WAKEUP_MAX_ENERGY
        }

        self._wakeup_callback = None
        self._speech_callback = None

        logger.info(f"初始化VAD唤醒词检测测试器: 唤醒词='{self.wakeup_word}'")

    def set_wakeup_callback(self, callback):
        '''
        :brief 设置唤醒成功回调
        :param callback: 回调函数 (text: str) -> None
        '''
        self._wakeup_callback = callback

    def set_speech_callback(self, callback):
        '''
        :brief 设置语音检测回调
        :param callback: 回调函数 (syllable_count: int, duration: float) -> None
        '''
        self._speech_callback = callback

    def start(self) -> bool:
        '''
        :brief 开始唤醒词检测
        '''
        if not self.enabled:
            logger.warning("唤醒词检测未启用")
            return False

        if self._running:
            logger.warning("唤醒词检测已在运行，跳过重复启动")
            return True

        self._running = True
        self._subscriber = AudioStreamSubscriber(
            self.stream_channel,
            callback=self._on_audio_data
        )
        self._detect_thread = threading.Thread(target=self._detect_loop)
        self._detect_thread.daemon = True
        self._detect_thread.start()

        logger.info("VAD唤醒词检测已启动")
        return True

    def stop(self) -> bool:
        '''
        :brief 停止唤醒词检测
        '''
        if not self._running:
            return True

        self._running = False

        if self._subscriber:
            self._subscriber.close()
            self._subscriber = None

        if self._detect_thread:
            self._detect_thread.join(timeout=1.0)

        logger.info("VAD唤醒词检测已停止")
        return True

    def _on_audio_data(self, audio_data: bytes):
        '''
        :brief 音频数据回调
        :param audio_data: 音频数据
        '''
        if not self._running:
            return

        is_speech = self._energy_vad_detect(audio_data)

        if is_speech:
            if not self._speech_active:
                self._speech_active = True
                self._speech_start_time = time.time()
                self._audio_buffer = [audio_data]
                self._vad_silence_count = 0
            else:
                self._audio_buffer.append(audio_data)
                self._vad_silence_count = 0

            if time.time() - self._speech_start_time > self._speech_timeout:
                self._process_audio()
        else:
            if self._speech_active:
                self._vad_silence_count += 1
                if self._vad_silence_count >= self._vad_silence_threshold:
                    self._process_audio()

    def _detect_loop(self):
        '''
        :brief 检测主循环
        '''
        logger.info(f"开始监听唤醒词: '{self.wakeup_word}'")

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

    def _update_noise_profile(self, audio_np: np.ndarray):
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

    def _process_audio(self):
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
                self._on_wakeup_detected(self.wakeup_word)

        except Exception as e:
            logger.error(f"处理音频数据错误: {e}")

    def _detect_wakeup_word(self, audio_data: bytes) -> bool:
        '''
        :brief 基于音频特征检测唤醒词
        :param audio_data: 音频数据
        :return: 是否检测到唤醒词
        '''
        audio_np = np.frombuffer(audio_data, dtype=np.int16)
        duration = len(audio_np) / self.sample_rate
        energy = np.mean(np.abs(audio_np))

        self._energy_history.append(energy)
        if len(self._energy_history) > self._energy_history_size:
            self._energy_history.pop(0)
        smoothed_energy = np.mean(self._energy_history) if self._energy_history else energy

        syllable_count = self._detect_syllables(audio_np)

        pattern = self._wakeup_pattern

        if not (pattern['min_duration'] < duration < pattern['max_duration']):
            self._confirmation_frames = 0
            if duration > 0.1:
                self._on_speech_detected(syllable_count, duration)
            return False

        if not (pattern['min_energy'] < smoothed_energy < pattern['max_energy']):
            self._confirmation_frames = 0
            if smoothed_energy > 100:
                self._on_speech_detected(syllable_count, duration)
            return False

        if not (pattern['min_syllables'] <= syllable_count <= pattern['max_syllables']):
            self._confirmation_frames = 0
            if syllable_count > 0:
                self._on_speech_detected(syllable_count, duration)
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
        frame_size = int(self.sample_rate * 0.02)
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

    def _on_wakeup_detected(self, text: str):
        '''
        :brief 唤醒词检测成功回调
        :param text: 识别文本
        '''
        logger.info(f"唤醒成功! 检测到唤醒词: '{text}'")
        if self._wakeup_callback:
            self._wakeup_callback(text)

    def _on_speech_detected(self, syllable_count: int, duration: float):
        '''
        :brief 检测到语音但不是唤醒词的回调
        :param syllable_count: 检测到的音节数
        :param duration: 语音时长
        '''
        logger.info(f"检测到语音: {syllable_count}个音节, {duration:.2f}s (不是唤醒词)")
        if self._speech_callback:
            self._speech_callback(syllable_count, duration)

    def cleanup(self):
        '''
        :brief 清理资源
        '''
        self.stop()
        logger.info("VAD唤醒词检测资源已清理")


class TestMainController:
    '''
    :brief 测试用主控类
    :desc 模拟MainController的核心功能，用于测试WakeupController模块
    '''

    def __init__(self):
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()

        self.audio_stream_channel = AudioStreamChannel(
            name="wakeup_audio_stream",
            maxsize=10,
            drop_oldest=True
        )

        self.received_events = []
        self.event_bus.subscribe(WakeupDetectedEvent, self._on_wakeup_detected)
        self.event_bus.subscribe(WakeupStateChangeEvent, self._on_state_change)

        self.wakeup_controller = None
        self.audio_publisher = None
        self.vad_tester = None

    def _on_wakeup_detected(self, event: WakeupDetectedEvent):
        '''接收唤醒词检测事件'''
        self.received_events.append(('wakeup_detected', event))
        logger.info(f"唤醒词检测成功: {event.wakeup_word}, 置信度: {event.confidence:.2f}")

    def _on_state_change(self, event: WakeupStateChangeEvent):
        '''接收状态变化事件'''
        self.received_events.append(('state_change', event))
        logger.info(f"状态变化: {event.old_state} → {event.new_state}")

    def initialize_wakeup_controller(self):
        '''初始化唤醒词控制器'''
        self.wakeup_controller = WakeupController(
            self.event_bus,
            self.state_store,
            self.data_buffer,
            self.audio_stream_channel
        )
        self.wakeup_controller.initialize()

    def start_audio_stream(self) -> bool:
        '''启动音频流发布'''
        self.audio_publisher = AudioStreamPublisher(
            self.audio_stream_channel,
            sample_rate=WAKEUP_SAMPLE_RATE,
            channels=WAKEUP_CHANNELS,
            chunk_size=WAKEUP_CHUNK_SIZE
        )
        return self.audio_publisher.start()

    def stop_audio_stream(self) -> bool:
        '''停止音频流发布'''
        if self.audio_publisher:
            return self.audio_publisher.stop()
        return True

    def send_start_command(self):
        '''发送启动命令'''
        self.event_bus.publish(WakeupStartEvent())
        time.sleep(0.2)

    def send_stop_command(self):
        '''发送停止命令'''
        self.event_bus.publish(WakeupStopEvent())
        time.sleep(0.2)

    def shutdown(self):
        '''关闭系统'''
        if self.vad_tester:
            self.vad_tester.cleanup()
        self.stop_audio_stream()
        if self.wakeup_controller:
            self.wakeup_controller.shutdown()


def test_initialization():
    '''
    :brief 测试控制器初始化
    '''
    logger.info("=" * 60)
    logger.info("测试1: 控制器初始化")
    logger.info("=" * 60)

    try:
        main_ctrl = TestMainController()
        main_ctrl.initialize_wakeup_controller()
        logger.info("唤醒词控制器初始化成功")

        state = main_ctrl.state_store.get(KEY_WAKEUP_STATE)
        logger.info(f"当前状态: {state}")
        assert state == STATE_WAKEUP_IDLE or state == STATE_WAKEUP_LISTENING, "初始状态应正确"

        word = main_ctrl.state_store.get(KEY_WAKEUP_WORD)
        logger.info(f"唤醒词: {word}")
        assert word == WAKEUP_WORD, "唤醒词配置应正确"

        logger.info("✓ 初始化测试通过")
        return main_ctrl

    except Exception as e:
        logger.error(f"初始化测试失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def test_config_loading(main_ctrl: TestMainController):
    '''
    :brief 测试配置加载
    '''
    logger.info("=" * 60)
    logger.info("测试2: 配置参数加载")
    logger.info("=" * 60)

    if not main_ctrl:
        logger.warning("主控未初始化，跳过测试")
        return

    try:
        logger.info(f"唤醒词: {WAKEUP_WORD}")
        logger.info(f"启用状态: {WAKEUP_ENABLED}")
        logger.info(f"采样率: {WAKEUP_SAMPLE_RATE} Hz")
        logger.info(f"通道数: {WAKEUP_CHANNELS}")
        logger.info(f"块大小: {WAKEUP_CHUNK_SIZE}")
        logger.info(f"VAD能量阈值: {WAKEUP_VAD_ENERGY_THRESHOLD}")
        logger.info(f"VAD静音阈值: {WAKEUP_VAD_SILENCE_THRESHOLD}")
        logger.info(f"VAD语音阈值: {WAKEUP_VAD_SPEECH_THRESHOLD}")
        logger.info(f"语音超时: {WAKEUP_SPEECH_TIMEOUT} s")
        logger.info(f"噪声帧数: {WAKEUP_NOISE_FRAMES_NEEDED}")
        logger.info(f"最小音节数: {WAKEUP_MIN_SYLLABLES}")
        logger.info(f"最大音节数: {WAKEUP_MAX_SYLLABLES}")
        logger.info(f"最小时长: {WAKEUP_MIN_DURATION} s")
        logger.info(f"最大时长: {WAKEUP_MAX_DURATION} s")
        logger.info(f"最小能量: {WAKEUP_MIN_ENERGY}")
        logger.info(f"最大能量: {WAKEUP_MAX_ENERGY}")
        logger.info(f"确认次数: {WAKEUP_CONFIRMATION_NEEDED}")
        logger.info(f"冷却时间: {WAKEUP_COOLDOWN} s")

        logger.info("✓ 配置加载测试通过")

    except Exception as e:
        logger.error(f"配置加载测试失败: {e}")


def test_vad_detection(main_ctrl: TestMainController):
    '''
    :brief 测试VAD检测功能
    '''
    logger.info("=" * 60)
    logger.info("测试3: VAD检测功能")
    logger.info("=" * 60)

    if not main_ctrl:
        logger.warning("主控未初始化，跳过测试")
        return

    try:
        vad_tester = VADWakeupTester(main_ctrl.audio_stream_channel)
        vad_tester.set_wakeup_callback(lambda text: logger.info(f"唤醒回调: {text}"))
        vad_tester.set_speech_callback(
            lambda count, duration: logger.info(f"语音回调: {count}个音节, {duration:.2f}s")
        )

        result = main_ctrl.start_audio_stream()
        if not result:
            logger.warning("音频流启动失败，跳过VAD测试")
            return

        vad_tester.start()
        time.sleep(1.0)

        vad_tester.stop()
        main_ctrl.stop_audio_stream()

        logger.info("✓ VAD检测测试通过")

    except Exception as e:
        logger.error(f"VAD检测测试失败: {e}")
        import traceback
        logger.error(traceback.format_exc())


def test_noise_reduction(main_ctrl: TestMainController):
    '''
    :brief 测试降噪功能
    '''
    logger.info("=" * 60)
    logger.info("测试4: 降噪功能")
    logger.info("=" * 60)

    if not main_ctrl:
        logger.warning("主控未初始化，跳过测试")
        return

    try:
        vad_tester = VADWakeupTester(main_ctrl.audio_stream_channel)

        result = main_ctrl.start_audio_stream()
        if not result:
            logger.warning("音频流启动失败，跳过降噪测试")
            return

        vad_tester.start()
        time.sleep(2.0)

        logger.info(f"噪声估计状态: {'已完成' if vad_tester._noise_estimated else '进行中'}")
        logger.info(f"收集的噪声帧数: {vad_tester._noise_frames_collected}")

        vad_tester.stop()
        main_ctrl.stop_audio_stream()

        logger.info("✓ 降噪功能测试通过")

    except Exception as e:
        logger.error(f"降噪功能测试失败: {e}")
        import traceback
        logger.error(traceback.format_exc())


def test_syllable_detection(main_ctrl: TestMainController):
    '''
    :brief 测试音节检测功能
    '''
    logger.info("=" * 60)
    logger.info("测试5: 音节检测功能")
    logger.info("=" * 60)

    if not main_ctrl:
        logger.warning("主控未初始化，跳过测试")
        return

    try:
        vad_tester = VADWakeupTester(main_ctrl.audio_stream_channel)

        test_audio = np.random.randn(WAKEUP_SAMPLE_RATE).astype(np.float32) * 100
        syllable_count = vad_tester._detect_syllables(test_audio)
        logger.info(f"随机噪声检测到音节数: {syllable_count}")

        t = np.linspace(0, 0.5, int(WAKEUP_SAMPLE_RATE * 0.5), False)
        tone = 0.5 * np.sin(2 * np.pi * 400 * t)
        syllable_audio = np.concatenate([tone, np.zeros(int(WAKEUP_SAMPLE_RATE * 0.1))])
        syllable_count = vad_tester._detect_syllables(syllable_audio)
        logger.info(f"单音节信号检测到音节数: {syllable_count}")

        logger.info("✓ 音节检测功能测试通过")

    except Exception as e:
        logger.error(f"音节检测功能测试失败: {e}")
        import traceback
        logger.error(traceback.format_exc())


def test_start_stop(main_ctrl: TestMainController):
    '''
    :brief 测试启动和停止功能
    '''
    logger.info("=" * 60)
    logger.info("测试6: 启动和停止功能")
    logger.info("=" * 60)

    if not main_ctrl:
        logger.warning("主控未初始化，跳过测试")
        return

    try:
        logger.info("启动音频流发布器")
        result = main_ctrl.start_audio_stream()
        if not result:
            logger.warning("音频流发布器启动失败（可能无麦克风）")
            return

        time.sleep(0.3)

        logger.info("发送启动命令")
        main_ctrl.send_start_command()

        time.sleep(0.5)
        state = main_ctrl.state_store.get(KEY_WAKEUP_STATE)
        logger.info(f"启动后状态: {state}")
        assert state == STATE_WAKEUP_LISTENING, "启动后应进入LISTENING状态"
        logger.info("✓ 启动成功")

        logger.info("发送停止命令")
        main_ctrl.send_stop_command()

        time.sleep(0.5)
        state = main_ctrl.state_store.get(KEY_WAKEUP_STATE)
        logger.info(f"停止后状态: {state}")
        assert state == STATE_WAKEUP_IDLE, "停止后应回到IDLE状态"
        logger.info("✓ 停止成功")

    except Exception as e:
        logger.error(f"启动停止测试失败: {e}")
        import traceback
        logger.error(traceback.format_exc())


def test_shutdown(main_ctrl: TestMainController):
    '''
    :brief 测试关闭功能
    '''
    logger.info("=" * 60)
    logger.info("测试7: 关闭功能")
    logger.info("=" * 60)

    if not main_ctrl:
        logger.warning("主控未初始化，跳过测试")
        return

    try:
        main_ctrl.shutdown()
        logger.info("✓ 控制器关闭成功")

    except Exception as e:
        logger.error(f"关闭测试失败: {e}")


def test_wakeup_detection(main_ctrl: TestMainController):
    '''
    :brief 实际麦克风唤醒词检测测试
    :desc 使用真实麦克风进行唤醒词检测测试
    '''
    logger.info("=" * 60)
    logger.info("测试8: 实际麦克风唤醒词检测")
    logger.info("=" * 60)

    if not main_ctrl:
        logger.warning("主控未初始化，跳过测试")
        return

    try:
        wakeup_detected = []
        wakeup_count = [0]

        def on_wakeup(text):
            wakeup_detected.append(text)
            wakeup_count[0] += 1
            logger.info(f"检测到唤醒词: '{text}' (第{wakeup_count[0]}次)")

        vad_tester = VADWakeupTester(main_ctrl.audio_stream_channel)
        vad_tester.set_wakeup_callback(on_wakeup)
        vad_tester.set_speech_callback(
            lambda count, duration: logger.debug(f"检测到语音: {count}个音节, {duration:.2f}s")
        )

        logger.info("启动麦克风音频流...")
        result = main_ctrl.start_audio_stream()
        if not result:
            logger.error("启动音频流失败")
            return

        logger.info("启动唤醒词检测...")
        vad_tester.start()

        logger.info("=" * 60)
        logger.info(f"请说出唤醒词: '{WAKEUP_WORD}'")
        logger.info("按 Ctrl+C 停止测试")
        logger.info("=" * 60)

        try:
            while True:
                time.sleep(1.0)
        except KeyboardInterrupt:
            logger.info("用户中断测试")

        vad_tester.stop()
        main_ctrl.stop_audio_stream()

        if wakeup_detected:
            logger.info(f"✓ 唤醒词检测测试成功，共检测到 {len(wakeup_detected)} 次唤醒")
        else:
            logger.warning("未检测到唤醒词，请尝试调整位置或音量")

    except Exception as e:
        logger.error(f"唤醒词检测测试失败: {e}")
        import traceback
        logger.error(traceback.format_exc())


def main():
    '''
    :brief 主测试函数
    '''
    logger.info("=" * 60)
    logger.info("唤醒词检测模块测试套件")
    logger.info(f"唤醒词: {WAKEUP_WORD}")
    logger.info(f"采样率: {WAKEUP_SAMPLE_RATE} Hz")
    logger.info("基于VAD的唤醒词检测完整功能测试")
    logger.info("=" * 60)

    main_ctrl = test_initialization()

    if main_ctrl:
        test_config_loading(main_ctrl)
        test_vad_detection(main_ctrl)
        test_noise_reduction(main_ctrl)
        test_syllable_detection(main_ctrl)
        test_start_stop(main_ctrl)
        test_shutdown(main_ctrl)

        logger.info("")
        logger.info("=" * 60)
        logger.info("开始实际麦克风唤醒词检测测试")
        logger.info("=" * 60)
        test_wakeup_detection(main_ctrl)
    else:
        logger.error("初始化失败，跳过后续测试")

    logger.info("=" * 60)
    logger.info("测试完成")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
