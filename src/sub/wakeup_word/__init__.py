'''
:brief 唤醒词检测模块
:description
    提供唤醒词检测功能，支持唤醒词"小车"的识别。
    采用事件驱动架构，与系统其他模块解耦。
    所有配置从config/wakeup_word.json读取，无硬编码配置。
    支持两种唤醒方式：
    - software: 基于音频特征的软件 VAD 检测（默认）
    - wonderecho: WonderEchoPro 硬件串口唤醒
:author s0ra
:date 2026/01/06
:version 0.4.1
:history
    0.4.1 - 2026/03/21
        :brief 统一日志为 Logger.get_logger
    0.4.0 - 2026/05/19
        :brief 修复假唤醒Bug
        :details 新增启动冷静期(3s)防止TTS启动语音触发;订阅TTS事件,播放期间暂停VAD;增大默认VAD能量阈值0.01->0.05
    0.3.3 - 2026/03/21
        :brief np.frombuffer 前增加音频数据有效性校验
    0.3.2 - 2026/03/20
        :brief 修复 restart() 方法缺失定义
        :details 补充 restart() 方法签名，遵循 SubModule 基类要求的重启流程
    0.3.1 - 2026/03/18
        :brief 新增 WonderEchoPro 硬件唤醒支持
        :details 通过 wakeup_method 配置切换软件/硬件唤醒方式
    0.3.0 - 2026/01/07
        :brief 联调适配
        :details 去除噪声模块，并将唤醒词改为更宽松的判定
    0.2.0 - 2026/01/06
        :brief 优化配置读取逻辑
        :details 移除硬编码配置，所有配置从JSON文件读取；修复相对导入错误；优化代码结构；添加完善的日志记录。
    0.1.0 - 2026/01/06
        :brief First Commit
        :details 实现基本的唤醒词检测功能，支持VAD、降噪和音节检测。
'''
from __future__ import annotations
import logging
import threading
import time
from typing import TYPE_CHECKING, Any, Optional
import json
import queue
from pathlib import Path

if TYPE_CHECKING:
    pass

import numpy as np

# 串口依赖（WonderEchoPro 硬件唤醒）
try:
    import serial
    _SERIAL_AVAILABLE = True
except ImportError:
    _SERIAL_AVAILABLE = False
    logging.getLogger(__name__).debug("[Deps] serial 不可用，WonderEchoPro 硬件唤醒将禁用")

# 导入SubModule基类
from core.init.submod import SubModule
from sub.logger import Logger

# 导入默认配置和状态常量
from .states import (
    # 状态键
    KEY_WAKEUP_STATE,
    KEY_WAKEUP_WORD,
    KEY_WAKEUP_ENABLED,
    KEY_WAKEUP_SENSITIVITY,
    KEY_WAKEUP_SAMPLE_RATE,
    KEY_WAKEUP_CHANNELS,
    KEY_WAKEUP_CHUNK_SIZE,
    KEY_WAKEUP_IS_RUNNING,
    # 状态值
    STATE_WAKEUP_IDLE,
    STATE_WAKEUP_LISTENING,
    STATE_WAKEUP_DETECTED,
    # 默认配置值
    DEFAULT_WAKEUP_WORD,
    DEFAULT_WAKEUP_ENABLED,
    DEFAULT_WAKEUP_SENSITIVITY,
    DEFAULT_WAKEUP_SAMPLE_RATE,
    DEFAULT_WAKEUP_CHANNELS,
    DEFAULT_WAKEUP_CHUNK_SIZE,
    DEFAULT_WAKEUP_VAD_ENERGY_THRESHOLD,
    DEFAULT_WAKEUP_VAD_SILENCE_THRESHOLD,
    DEFAULT_WAKEUP_VAD_SPEECH_THRESHOLD,
    DEFAULT_WAKEUP_SPEECH_TIMEOUT,
    DEFAULT_WAKEUP_MIN_SYLLABLES,
    DEFAULT_WAKEUP_MAX_SYLLABLES,
    DEFAULT_WAKEUP_MIN_DURATION,
    DEFAULT_WAKEUP_MAX_DURATION,
    DEFAULT_WAKEUP_MIN_ENERGY,
    DEFAULT_WAKEUP_MAX_ENERGY,
    DEFAULT_WAKEUP_CONFIRMATION_NEEDED,
    DEFAULT_WAKEUP_COOLDOWN,
)

from .events import (
    WakeupDetectedEvent,
    WakeupStartEvent,
    WakeupStopEvent,
    WakeupStateChangeEvent,
    WakeupWordChangeEvent,
)

from sub.text_to_speech.events import TTSSpeakStartEvent, TTSSpeakEndEvent


logger = Logger.get_logger("WakeupWord")

# 直接使用states.py中从配置文件读取的默认值
# states.py已经处理了配置文件的读取和默认值设置
WAKEUP_WORD = DEFAULT_WAKEUP_WORD
WAKEUP_ENABLED = DEFAULT_WAKEUP_ENABLED
WAKEUP_SENSITIVITY = DEFAULT_WAKEUP_SENSITIVITY
WAKEUP_SAMPLE_RATE = DEFAULT_WAKEUP_SAMPLE_RATE
WAKEUP_CHANNELS = DEFAULT_WAKEUP_CHANNELS
WAKEUP_CHUNK_SIZE = DEFAULT_WAKEUP_CHUNK_SIZE
WAKEUP_VAD_ENERGY_THRESHOLD = DEFAULT_WAKEUP_VAD_ENERGY_THRESHOLD
WAKEUP_VAD_SILENCE_THRESHOLD = DEFAULT_WAKEUP_VAD_SILENCE_THRESHOLD
WAKEUP_VAD_SPEECH_THRESHOLD = DEFAULT_WAKEUP_VAD_SPEECH_THRESHOLD
WAKEUP_SPEECH_TIMEOUT = DEFAULT_WAKEUP_SPEECH_TIMEOUT
WAKEUP_MIN_SYLLABLES = DEFAULT_WAKEUP_MIN_SYLLABLES
WAKEUP_MAX_SYLLABLES = DEFAULT_WAKEUP_MAX_SYLLABLES
WAKEUP_MIN_DURATION = DEFAULT_WAKEUP_MIN_DURATION
WAKEUP_MAX_DURATION = DEFAULT_WAKEUP_MAX_DURATION
WAKEUP_MIN_ENERGY = DEFAULT_WAKEUP_MIN_ENERGY
WAKEUP_MAX_ENERGY = DEFAULT_WAKEUP_MAX_ENERGY
WAKEUP_CONFIRMATION_NEEDED = DEFAULT_WAKEUP_CONFIRMATION_NEEDED
WAKEUP_COOLDOWN = DEFAULT_WAKEUP_COOLDOWN


class WakeupController(SubModule):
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
        streamChannel
    ):
        '''
        :brief 初始化唤醒词检测模块

        :param eventBus: 事件总线
        :param stateStore: 状态存储
        :param dataBuffer: 数据缓冲区
        :param streamChannel: 流通道
        '''
        # 调用父类构造函数
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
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

        self._confirmation_frames: int = 0
        self._confirmation_needed: int = WAKEUP_CONFIRMATION_NEEDED
        self._last_detection_time: float = 0.0
        self._cooldown: float = WAKEUP_COOLDOWN
        self._energy_history: list = []
        self._energy_history_size: int = 5

        self._wakeup_pattern: dict[str, Any] = {}
        
        # 音频输入通道（从 MainController 获取 audio_input StreamChannel）
        self._audio_channel = None
        
        # 唤醒方式: "software" 或 "wonderecho"
        self._wakeup_method: str = "software"
        
        # WonderEchoPro 硬件唤醒相关
        self._wonderecho_port: str = "/dev/wonderecho"
        self._wonderecho_baudrate: int = 115200
        self._wonderecho_serial = None  # type: Any
        self._wonderecho_thread: Optional[threading.Thread] = None
        self._subscribed: bool = False
        self._audio_input_queue: queue.Queue = queue.Queue(maxsize=20)

        # 启动冷静期: 防止 TTS 启动语音泄漏触发假唤醒
        self._startup_grace_end: float = 0.0
        # TTS 播放标志: TTS 播放期间暂停 VAD 检测
        self._tts_speaking: bool = False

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

            logger.info(f"[Wakeup] 模块初始化完成: word='{self._wakeup_word}'")
            logger.debug(f"[Config] 唤醒词配置: enabled={self._enabled}, auto_start={kwargs.get('auto_start', False)}")

            auto_start = kwargs.get('auto_start', False)
            if self._enabled and auto_start:
                self.start()

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")
            self._initialized = False
            return False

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

            logger.info("[Wakeup] 模块已关闭")

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def restart(self, **kwargs) -> None:
        '''
        :brief 重启模块

        :param kwargs: 可选配置参数，会与保存的配置合并
        '''
        logger.info("[Wakeup] 正在重启唤醒词检测模块...")
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    def subscribe_events(self) -> None:
        '''
        :brief 订阅事件
        '''
        self.eventBus.subscribe(WakeupStartEvent, self._on_start_event)
        self.eventBus.subscribe(WakeupStopEvent, self._on_stop_event)
        self.eventBus.subscribe(WakeupWordChangeEvent, self._on_wakeup_word_change)
        # TTS 播放事件: 播放期间暂停 VAD 防止自身语音触发假唤醒
        self.eventBus.subscribe(TTSSpeakStartEvent, self._on_tts_start)
        self.eventBus.subscribe(TTSSpeakEndEvent, self._on_tts_end)

    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件
        '''
        self.eventBus.unsubscribe(WakeupStartEvent, self._on_start_event)
        self.eventBus.unsubscribe(WakeupStopEvent, self._on_stop_event)
        self.eventBus.unsubscribe(WakeupWordChangeEvent, self._on_wakeup_word_change)
        self.eventBus.unsubscribe(TTSSpeakStartEvent, self._on_tts_start)
        self.eventBus.unsubscribe(TTSSpeakEndEvent, self._on_tts_end)

    def _load_config(self) -> None:
        '''
        :brief 加载配置参数
        :desc 从 StateStore 加载唤醒词相关配置，使用默认值作为回退；
              同时加载唤醒方式和 WonderEchoPro 配置
        '''
        self._wakeup_word = self.stateStore.get(KEY_WAKEUP_WORD, WAKEUP_WORD)
        self._enabled = self.stateStore.get(KEY_WAKEUP_ENABLED, WAKEUP_ENABLED)
        self._sensitivity = self.stateStore.get(KEY_WAKEUP_SENSITIVITY, WAKEUP_SENSITIVITY)
        self._sample_rate = self.stateStore.get(KEY_WAKEUP_SAMPLE_RATE, WAKEUP_SAMPLE_RATE)
        self._channels = self.stateStore.get(KEY_WAKEUP_CHANNELS, WAKEUP_CHANNELS)
        self._chunk_size = self.stateStore.get(KEY_WAKEUP_CHUNK_SIZE, WAKEUP_CHUNK_SIZE)

        # 加载唤醒方式和 WonderEchoPro 配置
        try:
            from config import CONFIG_PATH
            config_file = CONFIG_PATH / "wakeup_word.json"
            if config_file.exists():
                with open(config_file, 'r', encoding='utf-8') as f:
                    file_config = json.load(f)
                self._wakeup_method = file_config.get("wakeup_method", "software")
                self._wonderecho_port = file_config.get("wonderecho_port", "/dev/wonderecho")
                self._wonderecho_baudrate = file_config.get("wonderecho_baudrate", 115200)
        except Exception as e:
            logger.debug(f"[Config] 加载唤醒方式配置失败: {e}，使用默认 software 模式")

        logger.debug(f"[Config] 唤醒词配置: word={self._wakeup_word}, enabled={self._enabled}, sensitivity={self._sensitivity}")
        logger.debug(f"[Config] 音频参数: rate={self._sample_rate}, channels={self._channels}, chunk={self._chunk_size}")
        logger.debug(f"[Config] 唤醒方式: method={self._wakeup_method}")

    def _setup_wakeup_pattern(self) -> None:
        '''
        :brief 设置唤醒词检测模式
        :desc 初始化唤醒词特征模式，包括音节数、时长、能量等参数
        '''
        # 如果唤醒词是单个字符串，转换为列表
        if isinstance(self._wakeup_word, str):
            self._wakeup_words = [self._wakeup_word]
        else:
            self._wakeup_words = self._wakeup_word
        
        self._wakeup_pattern = {
            'names': self._wakeup_words,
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
        :desc 根据 wakeup_method 选择：
              - software: 从 MainController 获取 audio_input StreamChannel
              - wonderecho: 打开 WonderEchoPro 串口
        '''
        if self._wakeup_method == "wonderecho":
            self._setup_wonderecho()
            return

        # software 模式：获取 audio_input StreamChannel
        try:
            if self._main_controller is not None:
                self._audio_channel = self._main_controller.get_channel("audio_input")
            if self._audio_channel is not None:
                logger.info("[Wakeup] 已获取 audio_input StreamChannel")
            else:
                logger.warning("[Wakeup] audio_input StreamChannel 不可用")
        except Exception as e:
            logger.warning(f"[Wakeup] 获取 audio_input StreamChannel 失败: {e}")
            self._audio_channel = None

    def _setup_wonderecho(self) -> None:
        '''
        :brief 初始化 WonderEchoPro 串口连接
        :desc 打开指定串口，用于接收硬件唤醒数据包
        :raises RuntimeError: pyserial 不可用或串口打开失败
        '''
        if not _SERIAL_AVAILABLE:
            self.handle_error(
                RuntimeError("[Wakeup] pyserial 不可用，请安装: pip install pyserial"),
                fatal=True, error_code="E2009",
            )
            return

        try:
            self._wonderecho_serial = serial.Serial(
                port=self._wonderecho_port,
                baudrate=self._wonderecho_baudrate,
                timeout=1.0
            )
            logger.info(f"[Wakeup] WonderEchoPro 串口已打开: {self._wonderecho_port} @ {self._wonderecho_baudrate}")
        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E2009")
            return

    def _init_states(self) -> None:
        '''
        :brief 初始化状态存储
        :desc 设置模块相关的 StateStore 状态键值
        '''
        self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_IDLE)
        self.stateStore.set(KEY_WAKEUP_WORD, self._wakeup_word)
        self.stateStore.set(KEY_WAKEUP_ENABLED, self._enabled)
        self.stateStore.set(KEY_WAKEUP_IS_RUNNING, False)

    def _cleanup_audio(self) -> None:
        '''
        :brief 清理音频资源
        :desc 取消 StreamChannel 订阅和释放 WonderEchoPro 串口
        '''
        # WonderEchoPro 串口清理
        if self._wonderecho_serial is not None:
            try:
                if self._wonderecho_serial.is_open:
                    self._wonderecho_serial.close()
                logger.debug("[Wakeup] WonderEchoPro 串口已关闭")
            except Exception as e:
                logger.debug(f"[Wakeup] 关闭 WonderEchoPro 串口错误: {e}")
            self._wonderecho_serial = None

        # 取消 StreamChannel 订阅
        if self._audio_channel:
            try:
                self._audio_channel.unsubscribe(self._on_audio_chunk)
            except Exception as e:
                logger.debug(f"[Cleanup] 取消音频订阅异常: {e}")
            self._audio_channel = None

    def start(self) -> bool:
        '''
        :brief 开始唤醒词检测
        :desc 根据 wakeup_method 选择对应的检测方式启动
        :return: 是否成功启动 (bool)
        '''
        if not self._enabled:
            logger.warning("[Wakeup] 检测未启用")
            return False

        if self._running:
            logger.warning("[Wakeup] 检测已在运行")
            return True

        try:
            if self._wakeup_method == "wonderecho":
                return self._start_wonderecho()

            # software 模式：清理旧队列数据并订阅 StreamChannel
            while not self._audio_input_queue.empty():
                try:
                    self._audio_input_queue.get_nowait()
                except queue.Empty:
                    break
            
            if self._audio_channel:
                if not self._subscribed:
                    self._audio_channel.subscribe(self._on_audio_chunk, maxsize=5)
                    self._subscribed = True
                    logger.debug("[Wakeup] 已订阅 audio_input StreamChannel")
            else:
                logger.warning("[Wakeup] audio_input StreamChannel 不可用，检测可能无数据")

            self._running = True
            self._startup_grace_end = time.time() + 3.0
            logger.info("[Wakeup] 启动冷静期: 3s 内不检测唤醒词")
            self._detect_thread = threading.Thread(target=self._detect_loop)
            self._detect_thread.daemon = True
            self._detect_thread.start()

            self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_LISTENING)
            self.stateStore.set(KEY_WAKEUP_IS_RUNNING, True)
            logger.info("[Wakeup] 检测已启动 (software 模式)")

            return True

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
            return False

    def _start_wonderecho(self) -> bool:
        '''
        :brief 启动 WonderEchoPro 硬件唤醒监听
        :desc 启动串口读取线程，持续监听唤醒数据包
        :return 是否成功启动
        '''
        if self._wonderecho_serial is None or not self._wonderecho_serial.is_open:
            try:
                self._setup_wonderecho()
            except Exception as e:
                logger.error(f"[Wakeup] WonderEchoPro 启动失败: {e}")
                return False

        self._running = True
        self._wonderecho_thread = threading.Thread(target=self._wonderecho_listen_loop)
        self._wonderecho_thread.daemon = True
        self._wonderecho_thread.start()

        self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_LISTENING)
        self.stateStore.set(KEY_WAKEUP_IS_RUNNING, True)
        logger.info(f"[Wakeup] 检测已启动 (wonderecho 模式, port={self._wonderecho_port})")
        return True

    def stop(self) -> bool:
        '''
        :brief 停止唤醒词检测
        :desc 停止检测线程（software 或 wonderecho），取消 StreamChannel 订阅，重置检测状态
        :return: 是否成功停止 (bool)
        '''
        if not self._running:
            return True

        try:
            self._running = False

            # 停止 software 模式线程
            if self._detect_thread:
                self._detect_thread.join(timeout=1.0)
                self._detect_thread = None

            # 停止 wonderecho 模式线程
            if self._wonderecho_thread:
                self._wonderecho_thread.join(timeout=2.0)
                self._wonderecho_thread = None

            # 取消 StreamChannel 订阅（software 模式）
            if self._wakeup_method != "wonderecho" and self._audio_channel:
                try:
                    self._audio_channel.unsubscribe(self._on_audio_chunk)
                except Exception as e:
                    logger.debug(f"[Cleanup] 取消音频订阅异常: {e}")
                self._subscribed = False

            self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_IDLE)
            self.stateStore.set(KEY_WAKEUP_IS_RUNNING, False)
            logger.info("[Wakeup] 检测已停止")

            return True

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
            return False

    def _on_audio_chunk(self, data):
        '''
        :brief StreamChannel 音频数据回调
        :desc 接收来自 audio_input 通道的音频数据块，
              放入内部队列供 _detect_loop 消费
        '''
        if not self._running:
            return
        try:
            self._audio_input_queue.put_nowait(data)
        except Exception:
            # 队列满时丢弃，保证实时性
            try:
                self._audio_input_queue.get_nowait()
                self._audio_input_queue.put_nowait(data)
            except Exception as e:
                logger.debug(f"[WakeupWord] 音频入队异常: {e}")

    def _detect_loop(self) -> None:
        '''
        :brief 唤醒词检测主循环
        :desc 从内部队列读取音频数据，进行 VAD 检测和唤醒词识别。
              音频数据由 _on_audio_chunk 回调从 StreamChannel 写入队列。
              当语音识别正在录音时，暂停处理以避免冲突。
        '''
        logger.info(f"[Wakeup] 开始监听唤醒词: '{self._wakeup_word}'")
        logger.debug(f"[Audio] 音频参数: rate={self._sample_rate}, channels={self._channels}, chunk={self._chunk_size}")

        while self._running:
            try:
                # 启动冷静期内不检测,防止 TTS 启动语音触发假唤醒
                if time.time() < self._startup_grace_end:
                    time.sleep(0.1)
                    continue

                # TTS 正在播放时暂停 VAD,防止自身语音触发假唤醒
                if self._tts_speaking:
                    time.sleep(0.1)
                    continue

                # 语音识别正在录音时，暂停处理以避免冲突
                if self.stateStore.get("vr.running", False):
                    time.sleep(0.1)
                    continue

                # 从内部队列读取音频数据
                try:
                    data = self._audio_input_queue.get(timeout=0.1)
                except queue.Empty:
                    continue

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
                self.handle_error(e, fatal=False, error_code="E6002")
                time.sleep(0.1)

            except Exception as e:
                self.handle_error(e, fatal=False, error_code="E6002")
                time.sleep(0.1)

    def _energy_vad_detect(self, audio_data: bytes) -> bool:
        '''
        :brief 基于能量的VAD检测
        :desc 计算音频帧的能量并与阈值比较，判断是否为语音
        :param audio_data: 音频数据 (bytes)
        :return: 是否为语音 (bool)
        '''
        if not audio_data or len(audio_data) < 2 or len(audio_data) % 2 != 0:
            return False
        audio_np = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32)
        energy = np.mean(np.abs(audio_np))

        # 应用灵敏度系数调整VAD能量阈值
        adjusted_vad_threshold = self._vad_energy_threshold / self._sensitivity
        
        if energy > adjusted_vad_threshold:
            self._vad_speech_count += 1
            self._vad_silence_count = 0
        else:
            self._vad_speech_count = 0
            self._vad_silence_count += 1

        return self._vad_speech_count >= self._vad_speech_threshold

    def _process_audio(self) -> None:
        '''
        :brief 处理收集到的音频数据
        :desc 对缓冲区中的音频数据进行唤醒词检测，如检测成功则发布事件
        '''
        if not self._audio_buffer:
            self._speech_active = False
            return

        try:
            audio_data = b''.join(self._audio_buffer)
            self._audio_buffer = []
            self._speech_active = False

            if self._detect_wakeup_word(audio_data):
                # 检测到唤醒词，使用第一个唤醒词作为识别结果
                detected_word = self._wakeup_words[0]
                self._on_wakeup_detected(detected_word)

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _detect_wakeup_word(self, audio_data: bytes) -> bool:
        '''
        :brief 基于音频特征检测唤醒词
        :desc 分析音频的时长、能量和音节数，判断是否匹配唤醒词模式
        :param audio_data: 音频数据 (bytes)
        :return: 是否检测到唤醒词 (bool)
        '''
        if not audio_data or len(audio_data) < 2 or len(audio_data) % 2 != 0:
            return False
        audio_np = np.frombuffer(audio_data, dtype=np.int16)
        duration = len(audio_np) / self._sample_rate
        energy = np.mean(np.abs(audio_np))

        self._energy_history.append(energy)
        if len(self._energy_history) > self._energy_history_size:
            self._energy_history.pop(0)
        smoothed_energy = np.mean(self._energy_history) if self._energy_history else energy

        syllable_count = self._detect_syllables(audio_np)

        pattern = self._wakeup_pattern
        
        # 应用灵敏度系数调整阈值
        sensitivity_factor = self._sensitivity
        
        # 根据灵敏度调整能量阈值
        adjusted_min_energy = pattern['min_energy'] / sensitivity_factor
        adjusted_max_energy = pattern['max_energy'] * sensitivity_factor
        
        # 根据灵敏度调整时长阈值
        adjusted_min_duration = pattern['min_duration'] * (1 - (sensitivity_factor - 1) * 0.2)
        adjusted_max_duration = pattern['max_duration'] * (1 + (sensitivity_factor - 1) * 0.2)

        if not (adjusted_min_duration < duration < adjusted_max_duration):
            self._confirmation_frames = 0
            return False

        if not (adjusted_min_energy < smoothed_energy < adjusted_max_energy):
            self._confirmation_frames = 0
            return False

        if not (pattern['min_syllables'] <= syllable_count <= pattern['max_syllables']):
            self._confirmation_frames = 0
            return False

        self._confirmation_frames += 1

        # 应用灵敏度系数调整确认次数
        adjusted_confirmation_needed = max(1, int(self._confirmation_needed / self._sensitivity))
        
        if self._confirmation_frames >= adjusted_confirmation_needed:
            current_time = time.time()
            if current_time - self._last_detection_time < self._cooldown:
                self._confirmation_frames = 0
                return False

            self._last_detection_time = current_time
            self._confirmation_frames = 0

            logger.info(f"[Wakeup] 检测成功: 音节数={syllable_count}, 时长={duration:.2f}s")
            logger.debug(f"[Audio] 音频特征: energy={smoothed_energy:.2f}, syllables={syllable_count}")
            return True

        return False

    def _detect_syllables(self, audio_np: np.ndarray) -> int:
        '''
        :brief 检测音频中的音节数量
        :desc 通过检测能量峰值来估计音节数
        :param audio_np: 音频数据 (np.ndarray)
        :return: 音节数 (int)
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
        
        # 直接计算语音阈值，不使用噪声估计
        avg_energy = np.mean(frame_energies) if frame_energies else 0
        
        # 应用灵敏度系数调整语音阈值
        speech_threshold = max(100, avg_energy * (2.0 / self._sensitivity))
        
        peaks = []
        for i in range(1, len(frame_energies) - 1):
            if (frame_energies[i] > frame_energies[i - 1] and
                frame_energies[i] > frame_energies[i + 1] and
                frame_energies[i] > speech_threshold):
                peaks.append(i)

        filtered_peaks = []
        for peak in peaks:
            # 应用灵敏度系数调整峰值过滤距离
            min_peak_distance = max(1, int(2 / self._sensitivity))
            if not filtered_peaks or peak - filtered_peaks[-1] > min_peak_distance:
                filtered_peaks.append(peak)

        return len(filtered_peaks)

    def _on_wakeup_detected(self, text: str) -> None:
        '''
        :brief 唤醒词检测成功回调
        :desc 发布唤醒词检测事件和状态变更事件，并恢复监听状态
        :param text: 识别文本 (str)
        '''
        old_state = self.stateStore.get(KEY_WAKEUP_STATE, STATE_WAKEUP_IDLE)
        self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_DETECTED)

        logger.debug(f"唤醒词检测流程: 状态变更 {old_state} -> {STATE_WAKEUP_DETECTED}")

        # 发布唤醒词检测事件
        wakeup_event = WakeupDetectedEvent(
            wakeup_word=text,
            source="wakeup_word"
        )
        self.eventBus.publish(wakeup_event)
        logger.debug(f"[Event] → WakeupDetectedEvent, word='{text}', 触发ASR介入")

        # 发布状态变更事件
        state_event = WakeupStateChangeEvent(
            old_state=old_state,
            new_state=STATE_WAKEUP_DETECTED
        )
        self.eventBus.publish(state_event)

        logger.info(f"[Wakeup] 成功! 检测到唤醒词: '{text}'")

        # 延迟后恢复监听状态
        time.sleep(0.5)
        if self._running:
            self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_LISTENING)

    def _on_start_event(self, event: WakeupStartEvent) -> None:
        '''
        :brief 处理启动事件
        :desc 接收到 WakeupStartEvent 后启动唤醒词检测
        :param event: 启动事件 (WakeupStartEvent)
        '''
        self.start()

    def _on_stop_event(self, event: WakeupStopEvent) -> None:
        '''
        :brief 处理停止事件
        :desc 接收到 WakeupStopEvent 后停止唤醒词检测
        :param event: 停止事件 (WakeupStopEvent)
        '''
        self.stop()

    def _on_wakeup_word_change(self, event: WakeupWordChangeEvent) -> None:
        '''
        :brief 处理唤醒词修改事件
        :desc 根据 mode 添加或替换唤醒词，更新运行时配置并持久化到 config 文件
        :param event: WakeupWordChangeEvent(word, mode)
        '''
        word = event.word.strip()
        if not word:
            logger.warning("[Wakeup] 收到空唤醒词，忽略")
            return

        if event.mode == "add":
            if word not in self._wakeup_words:
                self._wakeup_words.append(word)
                logger.info(f"[Wakeup] 新增唤醒词: '{word}' → {self._wakeup_words}")
            else:
                logger.info(f"[Wakeup] 唤醒词 '{word}' 已存在，跳过")
                return
        elif event.mode == "set":
            self._wakeup_words = [word]
            logger.info(f"[Wakeup] 唤醒词已替换为: ['{word}']")
        elif event.mode == "remove":
            if word in self._wakeup_words and len(self._wakeup_words) > 1:
                self._wakeup_words.remove(word)
                logger.info(f"[Wakeup] 已移除唤醒词: '{word}' → {self._wakeup_words}")
            else:
                logger.warning(f"[Wakeup] 无法移除唤醒词 '{word}'（不存在或仅剩一个）")
                return
        else:
            logger.warning(f"[Wakeup] 未知 mode: {event.mode}")
            return

        # 更新运行时状态
        self._wakeup_word = self._wakeup_words
        self._wakeup_pattern['names'] = self._wakeup_words
        self.stateStore.set(KEY_WAKEUP_WORD, self._wakeup_words)

        # 持久化到配置文件
        self._persist_wakeup_words()

    def _on_tts_start(self, event: TTSSpeakStartEvent) -> None:
        '''
        :brief TTS 开始播放,暂停 VAD 检测
        '''
        self._tts_speaking = True
        logger.debug("[Wakeup] TTS 开始播放,暂停 VAD 检测")

    def _on_tts_end(self, event: TTSSpeakEndEvent) -> None:
        '''
        :brief TTS 结束播放,恢复 VAD 检测(延迟0.5s避免残余音频)
        '''
        def _delayed_resume():
            time.sleep(0.5)
            self._tts_speaking = False
            logger.debug("[Wakeup] TTS 播放结束,恢复 VAD 检测")
        threading.Thread(target=_delayed_resume, daemon=True).start()

    def _persist_wakeup_words(self) -> None:
        '''
        :brief 将当前唤醒词列表写入 config/wakeup_word.json
        '''
        try:
            from config import CONFIG_PATH
            config_file = CONFIG_PATH / "wakeup_word.json"
            if config_file.exists():
                with open(config_file, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
            else:
                config_data = {}
            config_data["wakeup_word"] = self._wakeup_words

            import tempfile, os
            tmp_fd, tmp_path = tempfile.mkstemp(
                dir=str(CONFIG_PATH), suffix='.tmp'
            )
            with os.fdopen(tmp_fd, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, str(config_file))
            logger.info(f"[Wakeup] 唤醒词已持久化: {self._wakeup_words}")
        except Exception as e:
            logger.error(f"[Wakeup] 持久化唤醒词失败: {e}")

    def _wonderecho_listen_loop(self) -> None:
        '''
        :brief WonderEchoPro 硬件唤醒监听循环
        :desc 持续读取串口数据，解析唤醒事件行。
              协议：每行一个事件，格式为 "wakeup:<唤醒词>" 或 "wakeup"
              当语音识别正在录音时，忽略唤醒事件以避免冲突
        '''
        logger.info(f"[Wakeup] WonderEchoPro 开始监听: port={self._wonderecho_port}")

        while self._running:
            try:
                if self._wonderecho_serial is None or not self._wonderecho_serial.is_open:
                    logger.warning("[Wakeup] WonderEchoPro 串口未打开，尝试重连...")
                    time.sleep(1.0)
                    try:
                        self._setup_wonderecho()
                    except Exception:
                        continue

                # 语音识别正在录音时，忽略唤醒
                if self.stateStore.get("vr.running", False):
                    time.sleep(0.1)
                    continue

                # 读取一行数据
                line = self._wonderecho_serial.readline()
                if not line:
                    continue

                line_str = line.decode('utf-8', errors='ignore').strip()
                if not line_str:
                    continue

                logger.debug(f"[Wakeup] WonderEchoPro 收到: '{line_str}'")

                # 解析唤醒事件
                wakeup_word = self._parse_wonderecho_event(line_str)
                if wakeup_word:
                    # 冷却检查
                    current_time = time.time()
                    if current_time - self._last_detection_time < self._cooldown:
                        logger.debug(f"[Wakeup] WonderEchoPro 冷却中，忽略唤醒")
                        continue

                    self._last_detection_time = current_time
                    logger.info(f"[Wakeup] WonderEchoPro 检测到唤醒词: '{wakeup_word}'")
                    self._on_wakeup_detected(wakeup_word)

            except Exception as e:
                if self._running:
                    self.handle_error(e, fatal=False, error_code="E6002")
                    time.sleep(0.5)

        logger.info("[Wakeup] WonderEchoPro 监听已停止")

    def _parse_wonderecho_event(self, line: str) -> Optional[str]:
        '''
        :brief 解析 WonderEchoPro 串口事件行
        :desc 支持多种格式：
              - "wakeup:<唤醒词>" → 返回指定唤醒词
              - "wakeup" → 返回默认唤醒词
              - 包含 "wake" 关键词 → 返回默认唤醒词
        :param line: 串口接收到的文本行
        :return 唤醒词文本，非唤醒事件返回 None
        '''
        line_lower = line.lower().strip()

        # 格式: "wakeup:小车"
        if line_lower.startswith("wakeup:"):
            word = line[7:].strip()
            return word if word else self._wakeup_words[0]

        # 格式: "wakeup"
        if line_lower == "wakeup":
            return self._wakeup_words[0]

        # 兼容: 包含 "wake" 关键词
        if "wake" in line_lower:
            return self._wakeup_words[0]

        return None


__all__ = [
    'WakeupController',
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
