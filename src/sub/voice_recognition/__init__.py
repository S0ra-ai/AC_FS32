'''
:brief 语音识别模块
:desc 提供基于Whisper的实时语音识别功能，支持多语言识别、音频增强、语音活动检测等

:author xwj
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
'''
from typing import Any, Callable, Dict, List, Optional, Union
import time
import threading
import logging
import queue
import json
import uuid
from pathlib import Path

try:
    import numpy as np
    import pyaudio
    import torch
    import whisper
    import librosa
    import scipy
    import opencc
    _VR_DEPS_AVAILABLE = True
except ImportError as _e:
    _VR_DEPS_AVAILABLE = False
    _VR_DEPS_ERROR = str(_e)

from core.init.submod import SubModule
from core.ModelManager import get_model_manager
from config import CONFIG_PATH

from .events import (
    MicrophoneStartedEvent,
    MicrophoneStoppedEvent,
    VoiceRecognitionResultEvent,
    VoiceRecognitionStopEvent,
    VoiceRecognitionErrorEvent,
    VoiceRecognitionControlEvent,
    ModelLoadedEvent,
    ModelLoadErrorEvent,
    ASRInterruptedEvent,
    ASRTimeoutEvent,
    ASRTextAvailableEvent,
    ASRCompletedEvent,
    ASRNoSpeechDetectedEvent,
)

try:
    from sub.wakeup_word.events import WakeupDetectedEvent
except ImportError:
    WakeupDetectedEvent = None
from .states import (
    KEY_VR_MODEL_NAME,
    KEY_VR_MODEL_SIZE,
    KEY_VR_DEVICE,
    KEY_VR_LANGUAGE,
    KEY_VR_SAMPLE_RATE,
    KEY_VR_CHANNELS,
    KEY_VR_MICROPHONE_ACTIVE,
    KEY_VR_RUNNING,
    KEY_VR_MODEL_LOADED,
    KEY_VR_MODEL_LOAD_TIME,
    KEY_VR_LAST_RESULT,
    KEY_VR_LAST_RECOGNITION_TIME,
    KEY_VR_RECOGNITION_COUNT,
    KEY_VR_ERROR_COUNT,
    KEY_VR_TRANSCRIPTION_INTERVAL,
    KEY_VR_AUDIO_ENHANCEMENT_ENABLED,
    KEY_VR_VAD_ENABLED,
)

logger = logging.getLogger("VoiceRecognition")


def _load_config():
    '''
    :brief 加载语音识别配置文件
    :desc 优先使用 ConfigManager，回退到直接读取 JSON 文件
    :return: 配置字典
    '''
    default_config = {
        "model_name": "base",
        "model_size": "base",
        "device": "cpu",
        "language": "zh",
        "sample_rate": 16000,
        "channels": 1,
        "transcription_interval": 3.0,
        "audio_enhancement_enabled": True,
        "vad_enabled": True,
        "recognize_timeout": 5.0,
        "silence_timeout": 2.0,
        "min_audio_length": 1.0,
        "max_audio_length": 30.0
    }
    
    # 尝试使用 ConfigManager
    try:
        from core.ConfigManager import get_config_manager
        config_mgr = get_config_manager()
        if config_mgr._config_path:
            config = config_mgr.load_with_defaults("voice_recognition", default_config)
            logger.debug("使用 ConfigManager 加载语音识别配置")
            return config
    except Exception as e:
        logger.debug(f"ConfigManager 不可用: {e}")
    
    # 回退：直接读取配置文件
    config_file = CONFIG_PATH / "voice_recognition.json"
    if config_file.exists():
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                default_config.update(config)
                logger.debug(f"Loaded config from {config_file}")
        except Exception as e:
            logger.warning(f"Failed to load config file: {e}, using defaults")
    else:
        logger.warning(f"Config file not found: {config_file}, using defaults")
    
    return default_config


class VoiceRecognition(SubModule):
    '''
    :brief 语音识别管理器
    :desc 继承自SubModule，提供完整的语音识别功能，包括模型加载、音频采集、语音识别等
    '''
    
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        '''
        :brief 子模块构造函数
        :param eventBus: 事件总线实例
        :param stateStore: 状态存储实例
        :param dataBuffer: 数据缓冲区实例
        :param streamChannel: 流通道实例
        '''
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "VoiceRecognition"
        
        self.model = None
        self.is_recording = False
        self.audio_queue = queue.Queue()
        self.recording_thread = None
        self.last_transcription_time = 0
        self.should_stop = False
        
        # 存储streamChannel作为音频输入通道
        self.audio_channel = streamChannel
        
        # HAL 音频设备 (优先使用)
        self._hal_mic = None
        self._use_hal: bool = False
        self._pyaudio_instance = None
        
        # 唤醒词相关属性
        self.wakeup_detected = False
        self.current_data_id = None
        self.active_wakeup_word = None
        self.recognizing = False
        self.last_audio_time = time.time()
        
        # 配置相关属性（在initialize中加载）
        self.recognize_timeout = 5.0
        self.silence_timeout = 2.0
        self.min_audio_length = 1.0
        self.max_audio_length = 30.0

    def initialize(
        self,
        model_name=None,
        model_size=None,
        device=None,
        language=None,
        sample_rate=None,
        channels=None,
        transcription_interval=None,
        audio_enhancement_enabled=None,
        vad_enabled=None,
        **kwargs
    ):
        '''
        :brief 初始化模块
        :param model_name: 模型名称
        :param model_size: 模型尺寸
        :param device: 计算设备（cpu/cuda）
        :param language: 语言代码
        :param sample_rate: 采样率
        :param channels: 声道数
        :param transcription_interval: 转录间隔（秒）
        :param audio_enhancement_enabled: 是否启用音频增强
        :param vad_enabled: 是否启用VAD
        '''
        try:
            if not _VR_DEPS_AVAILABLE:
                raise ImportError(f"Voice recognition dependencies not available: {_VR_DEPS_ERROR}")
            
            logger.info("Initializing Voice Recognition module...")
            
            config = _load_config()
            
            model_name = model_name or config.get("model_name", "base")
            model_size = model_size or config.get("model_size", "base")
            device = device or config.get("device", "cpu")
            language = language or config.get("language", "zh")
            sample_rate = sample_rate or config.get("sample_rate", 16000)
            channels = channels or config.get("channels", 1)
            transcription_interval = transcription_interval or config.get("transcription_interval", 3.0)
            audio_enhancement_enabled = audio_enhancement_enabled if audio_enhancement_enabled is not None else config.get("audio_enhancement_enabled", True)
            vad_enabled = vad_enabled if vad_enabled is not None else config.get("vad_enabled", True)
            
            # 加载新增配置项
            self.recognize_timeout = kwargs.get('recognize_timeout') or config.get("recognize_timeout", 5.0)
            self.silence_timeout = kwargs.get('silence_timeout') or config.get("silence_timeout", 2.0)
            self.min_audio_length = kwargs.get('min_audio_length') or config.get("min_audio_length", 1.0)
            self.max_audio_length = kwargs.get('max_audio_length') or config.get("max_audio_length", 30.0)
            
            logger.debug(f"[Config] recognize_timeout={self.recognize_timeout}s, silence_timeout={self.silence_timeout}s")
            logger.debug(f"[Config] min_audio={self.min_audio_length}s, max_audio={self.max_audio_length}s")
            
            self.stateStore.set(KEY_VR_MODEL_NAME, model_name)
            self.stateStore.set(KEY_VR_MODEL_SIZE, model_size)
            self.stateStore.set(KEY_VR_DEVICE, device)
            self.stateStore.set(KEY_VR_LANGUAGE, language)
            self.stateStore.set(KEY_VR_SAMPLE_RATE, sample_rate)
            self.stateStore.set(KEY_VR_CHANNELS, channels)
            self.stateStore.set(KEY_VR_MICROPHONE_ACTIVE, False)
            self.stateStore.set(KEY_VR_RUNNING, False)
            self.stateStore.set(KEY_VR_MODEL_LOADED, False)
            self.stateStore.set(KEY_VR_RECOGNITION_COUNT, 0)
            self.stateStore.set(KEY_VR_ERROR_COUNT, 0)
            self.stateStore.set(KEY_VR_TRANSCRIPTION_INTERVAL, transcription_interval)
            self.stateStore.set(KEY_VR_AUDIO_ENHANCEMENT_ENABLED, audio_enhancement_enabled)
            self.stateStore.set(KEY_VR_VAD_ENABLED, vad_enabled)
            
            # 设置 HAL 音频设备
            self._setup_audio_device()
            
            self._load_model()
            
            self.subscribe_events()
            
            self._initialized = True
            
            logger.info("Voice Recognition module initialized successfully")
            
        except Exception as e:
            self.handle_error(e, fatal=True)
            raise

    def shutdown(self) -> None:
        '''
        :brief 关闭模块
        :desc 停止录音，释放模型资源，取消事件订阅
        '''
        if not self._initialized:
            return

        try:
            logger.info("Shutting down Voice Recognition module...")
            
            self.stop_recording()
            
            # 清理音频设备
            self._cleanup_audio_device()
            
            if self.model is not None:
                del self.model
                self.model = None
                if self.stateStore.get(KEY_VR_DEVICE) == "cuda":
                    torch.cuda.empty_cache()
            
            self.stateStore.set(KEY_VR_MODEL_LOADED, False)
            self.stateStore.set(KEY_VR_RUNNING, False)
            self.stateStore.set(KEY_VR_MICROPHONE_ACTIVE, False)
            
            self.unsubscribe_events()
            
            self._initialized = False
            
            logger.info("Voice Recognition module shutdown complete")
            
        except Exception as e:
            self.handle_error(e, fatal=False)

    def restart(self, **kwargs) -> None:
        '''
        :brief 重启模块
        :desc 先关闭模块，再使用新参数重新初始化
        :param kwargs: 重启时的初始化参数
        '''
        config = _load_config()
        
        model_name = kwargs.get('model_name') or self.stateStore.get(KEY_VR_MODEL_NAME, config.get("model_name", "base"))
        model_size = kwargs.get('model_size') or self.stateStore.get(KEY_VR_MODEL_SIZE, config.get("model_size", "base"))
        device = kwargs.get('device') or self.stateStore.get(KEY_VR_DEVICE, config.get("device", "cpu"))
        language = kwargs.get('language') or self.stateStore.get(KEY_VR_LANGUAGE, config.get("language", "zh"))
        sample_rate = kwargs.get('sample_rate') or self.stateStore.get(KEY_VR_SAMPLE_RATE, config.get("sample_rate", 16000))
        channels = kwargs.get('channels') or self.stateStore.get(KEY_VR_CHANNELS, config.get("channels", 1))
        transcription_interval = kwargs.get('transcription_interval') or self.stateStore.get(KEY_VR_TRANSCRIPTION_INTERVAL, config.get("transcription_interval", 3.0))
        audio_enhancement_enabled = kwargs.get('audio_enhancement_enabled') if kwargs.get('audio_enhancement_enabled') is not None else self.stateStore.get(KEY_VR_AUDIO_ENHANCEMENT_ENABLED, config.get("audio_enhancement_enabled", True))
        vad_enabled = kwargs.get('vad_enabled') if kwargs.get('vad_enabled') is not None else self.stateStore.get(KEY_VR_VAD_ENABLED, config.get("vad_enabled", True))
        
        self.shutdown()
        self.initialize(
            model_name=model_name,
            model_size=model_size,
            device=device,
            language=language,
            sample_rate=sample_rate,
            channels=channels,
            transcription_interval=transcription_interval,
            audio_enhancement_enabled=audio_enhancement_enabled,
            vad_enabled=vad_enabled
        )
    
    def subscribe_events(self) -> None:
        '''
        :brief 订阅需要处理的事件
        :desc 订阅停止事件、错误事件和控制事件
        '''
        logger.debug("[Event] 订阅事件...")
        
        self.eventBus.subscribe(VoiceRecognitionStopEvent, self._on_stop_event)
        logger.debug("[Event] ✓ Subscribed: VoiceRecognitionStopEvent")
        
        self.eventBus.subscribe(VoiceRecognitionErrorEvent, self._on_error_event)
        logger.debug("[Event] ✓ Subscribed: VoiceRecognitionErrorEvent")
        
        self.eventBus.subscribe(VoiceRecognitionControlEvent, self._on_control_event)
        logger.debug("[Event] ✓ Subscribed: VoiceRecognitionControlEvent")
        
        if WakeupDetectedEvent is not None:
            self.eventBus.subscribe(WakeupDetectedEvent, self._on_wakeup_detected)
            logger.debug("[Event] ✓ Subscribed: WakeupDetectedEvent")
        
        logger.debug("[Event] 事件订阅完成")
    
    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件
        :desc 取消订阅停止事件、错误事件和控制事件
        '''
        logger.debug("[Event] 取消订阅事件...")
        
        self.eventBus.unsubscribe(VoiceRecognitionStopEvent, self._on_stop_event)
        self.eventBus.unsubscribe(VoiceRecognitionErrorEvent, self._on_error_event)
        self.eventBus.unsubscribe(VoiceRecognitionControlEvent, self._on_control_event)
        
        if WakeupDetectedEvent is not None:
            self.eventBus.unsubscribe(WakeupDetectedEvent, self._on_wakeup_detected)
        
        logger.debug("[Event] 事件取消订阅完成")

    def _setup_audio_device(self) -> None:
        '''
        :brief 设置音频采集设备
        :desc 优先使用 HAL 设备，如不可用则回退到 PyAudio
        '''
        # 尝试获取 HAL 麦克风设备
        try:
            self._hal_mic = self.get_hal_device("microphone")
            if self._hal_mic is not None:
                self._use_hal = True
                logger.info("Using HAL AudioInput device for voice recognition")
                return
        except Exception as e:
            logger.debug(f"Failed to get HAL device: {e}")
        
        # 回退到 PyAudio
        self._use_hal = False
        logger.info("HAL device not available, using PyAudio fallback")
        try:
            import pyaudio
            self._pyaudio_instance = pyaudio.PyAudio()
        except Exception as e:
            logger.error(f"Failed to initialize PyAudio: {e}")
            raise

    def _cleanup_audio_device(self) -> None:
        '''
        :brief 清理音频设备资源
        :desc HAL 设备为共享实例，仅释放引用，不关闭设备
        '''
        if self._use_hal:
            self._hal_mic = None
        
        if self._pyaudio_instance:
            try:
                self._pyaudio_instance.terminate()
            except Exception as e:
                logger.debug(f"Error terminating PyAudio: {e}")
            self._pyaudio_instance = None

    def _load_model(self):
        '''
        :brief 加载Whisper模型
        :desc 通过ModelManager获取模型路径并加载Whisper模型，发布模型加载完成事件
        :raises Exception: 模型加载失败时抛出异常
        '''
        try:
            model_name = self.stateStore.get(KEY_VR_MODEL_NAME, "base")
            model_size = self.stateStore.get(KEY_VR_MODEL_SIZE, "base")
            device = self.stateStore.get(KEY_VR_DEVICE, "cpu")
            
            # CUDA 不可用时自动回退到 CPU
            if device == "cuda" and not torch.cuda.is_available():
                logger.warning("CUDA not available, falling back to CPU")
                device = "cpu"
                self.stateStore.set(KEY_VR_DEVICE, device)
            
            model_manager = get_model_manager()
            model_path = model_manager.get_model_path("model_whisper", model_size) if model_manager else None
            
            model_dir = None
            if model_path is None or not model_path.exists():
                logger.warning(f"Model file not found: {model_path}, using Whisper's default download mechanism")
                # 使用Whisper的默认下载机制
                model_dir = None
            else:
                model_dir = str(model_path.parent)
            
            logger.info(f"Loading Whisper model: {model_name}, size: {model_size}, device: {device}")
            logger.debug(f"Model path: {model_path or 'default'}")
            
            start_time = time.time()
            # model_dir 可能为 None，whisper.load_model 接受 Optional[str]
            self.model = whisper.load_model(model_size, device=device, download_root=model_dir)  # type: ignore
            load_time = time.time() - start_time
            
            self.stateStore.set(KEY_VR_MODEL_LOADED, True)
            self.stateStore.set(KEY_VR_MODEL_LOAD_TIME, load_time)
            
            logger.info(f"Model loaded successfully in {load_time:.2f}s")
            
            event = ModelLoadedEvent(
                model_name=model_name,
                model_size=model_size,
                load_time=load_time
            )
            self.eventBus.publish(event)
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            self.stateStore.set(KEY_VR_MODEL_LOADED, False)
            
            event = ModelLoadErrorEvent(
                model_name=self.stateStore.get(KEY_VR_MODEL_NAME, "unknown"),
                error_message=str(e)
            )
            self.eventBus.publish(event)
            
            self.handle_error(e, fatal=True)
            raise

    def start_recording(self):
        '''
        :brief 开始录音和识别
        :desc 启动录音线程，开始音频采集和语音识别
        :return: 是否成功启动 (bool)
        '''
        if not self._initialized:
            logger.error("Voice Recognition not initialized")
            return False
        
        if self.stateStore.get(KEY_VR_RUNNING, False):
            logger.warning("Voice Recognition already running")
            return False
        
        try:
            self.is_recording = True
            self.should_stop = False
            self.audio_queue = queue.Queue()
            self.last_transcription_time = 0
            self.last_audio_time = time.time()  # 重置超时计时器
            
            # 生成新的data_id
            self.current_data_id = str(uuid.uuid4())
            logger.debug(f"Generated new data_id: {self.current_data_id} for recording session")
            
            self.recording_thread = threading.Thread(target=self._recording_worker)
            self.recording_thread.daemon = True
            self.recording_thread.start()
            
            self.stateStore.set(KEY_VR_RUNNING, True)
            self.stateStore.set(KEY_VR_MICROPHONE_ACTIVE, True)
            
            logger.info(f"Recording started with data_id: {self.current_data_id}")
            logger.debug(f"[Session] 录音线程已启动, data_id: {self.current_data_id}")
            
            sample_rate = self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000)
            channels = self.stateStore.get(KEY_VR_CHANNELS, 1)
            event = MicrophoneStartedEvent(sample_rate=sample_rate, channels=channels)
            self.eventBus.publish(event)
            logger.debug(f"[Event] → MicrophoneStartedEvent, rate={sample_rate}, ch={channels}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            self.handle_error(e, fatal=False)
            return False

    def stop_recording(self):
        '''
        :brief 停止录音
        :desc 停止录音线程，关闭音频流，重置唤醒词检测状态
        '''
        if not self.is_recording:
            return
        
        try:
            self.is_recording = False
            self.should_stop = True
            
            if self.recording_thread:
                self.recording_thread.join(timeout=3)
            
            self.stateStore.set(KEY_VR_RUNNING, False)
            self.stateStore.set(KEY_VR_MICROPHONE_ACTIVE, False)
            
            logger.info(f"[Recording] 已停止 (data_id: {self.current_data_id})")
            logger.debug(f"[State] VR_RUNNING=False, VR_MICROPHONE_ACTIVE=False")
            
            # 重置唤醒词检测状态，确保下次需要重新检测唤醒词
            self.wakeup_detected = False
            
            event = MicrophoneStoppedEvent(reason="user_requested")
            self.eventBus.publish(event)
            logger.debug(f"[Event] → MicrophoneStoppedEvent, reason=user_requested")
            
        except Exception as e:
            logger.error(f"Error stopping recording: {e}")
            self.handle_error(e, fatal=False)

    def _on_stop_event(self, event: VoiceRecognitionStopEvent):
        '''
        :brief 处理停止事件
        :desc 接收到停止事件后停止录音
        :param event: 停止事件对象
        '''
        logger.debug(f"Received stop event: {event.reason}")
        self.stop_recording()

    def _on_error_event(self, event: VoiceRecognitionErrorEvent):
        '''
        :brief 处理错误事件
        :desc 接收到错误事件后，根据严重程度调用 handle_error
        :param event: 错误事件对象
        '''
        logger.error(f"Received error event: {event.error_type} - {event.error_message}")
        if event.is_fatal:
            self.handle_error(Exception(event.error_message), fatal=True)

    def _on_control_event(self, event: VoiceRecognitionControlEvent):
        '''
        :brief 处理控制事件
        :desc 根据action参数执行start、stop或restart操作
        :param event: 控制事件对象
        '''
        logger.debug(f"Received control event: {event.action}")
        
        if event.action == "start":
            self.start_recording()
        elif event.action == "stop":
            self.stop_recording()
        elif event.action == "restart":
            self.restart(
                model_name=event.model_name,
                model_size=event.model_size,
                device=event.device,
                language=event.language,
                sample_rate=event.sample_rate,
                channels=event.channels,
                transcription_interval=event.transcription_interval,
                audio_enhancement_enabled=event.audio_enhancement_enabled,
                vad_enabled=event.vad_enabled
            )

    def _on_wakeup_detected(self, event):
        '''
        :brief 处理唤醒词检测事件
        :desc 当检测到唤醒词时，启动或重置语音识别
        :param event: 唤醒词检测事件对象
        '''
        logger.info(f"[Wakeup] 检测到唤醒词: '{event.wakeup_word}'")
        logger.debug(f"[Event] ← WakeupDetectedEvent, word='{event.wakeup_word}', source={event.source}")
        
        # 如果语音识别已经在运行，中断当前识别并重新开始
        if self.stateStore.get(KEY_VR_RUNNING, False):
            logger.warning(f"[ASR] 正在运行中，被新唤醒词中断")
            logger.debug(f"[Session] 被中断的data_id: {self.current_data_id}")
            
            # 发布被打断事件
            interrupted_event = ASRInterruptedEvent(data_id=self.current_data_id or "")
            self.eventBus.publish(interrupted_event)
            logger.debug(f"[Event] → ASRInterruptedEvent, data_id: {self.current_data_id}")
            
            # 停止当前录音
            self.stop_recording()
        
        # 首次启动语音识别
        logger.debug(f"[ASR] 准备介入: 启动语音识别会话")
        
        # 更新状态
        self.active_wakeup_word = event.wakeup_word
        self.wakeup_detected = True
        self.last_audio_time = time.time()
        logger.debug(f"[State] wakeup_detected=True, word='{event.wakeup_word}'")
        
        # 启动录音
        self.start_recording()

    def _recording_worker(self):
        '''
        :brief 录音工作线程
        :desc 持续采集音频数据，定期进行语音识别，检测超时
              支持 HAL 音频设备和 PyAudio 两种模式
        '''
        p = None
        stream = None
        
        try:
            sample_rate = self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000)
            chunk_size = 1024
            transcription_interval = self.stateStore.get(KEY_VR_TRANSCRIPTION_INTERVAL, 3.0)
            
            # 根据是否使用 HAL 选择不同的初始化方式
            if self._use_hal and self._hal_mic:
                # HAL 模式：打开设备
                if not self._hal_mic._is_open:
                    if not self._hal_mic.open():
                        raise RuntimeError("Failed to open HAL microphone")
                logger.info("Recording worker started (HAL mode)")
            else:
                # PyAudio 模式
                p = pyaudio.PyAudio()
                stream = p.open(
                    format=pyaudio.paFloat32,
                    channels=1,
                    rate=sample_rate,
                    input=True,
                    frames_per_buffer=chunk_size,
                    stream_callback=self._audio_callback
                )
                stream.start_stream()
                logger.info("Recording worker started (PyAudio mode)")
            
            audio_buffer = []
            buffer_duration = 0
            chunk_count = 0
            silence_start_time = None
            has_speech = False
            
            while self.is_recording and not self.should_stop:
                try:
                    # HAL 模式：直接从设备读取
                    if self._use_hal and self._hal_mic:
                        audio_chunk = self._hal_mic.read()
                        if audio_chunk:
                            # HAL 返回的是 int16，转换为 float32
                            audio_np = np.frombuffer(audio_chunk, dtype=np.int16).astype(np.float32) / 32768.0
                            audio_chunk = audio_np.tobytes()
                            audio_buffer.append(audio_chunk)
                            buffer_duration += len(audio_np) / sample_rate
                            chunk_count += 1
                            self.last_audio_time = time.time()
                            has_speech = True
                            silence_start_time = None
                            
                            if chunk_count % 100 == 0:
                                logger.debug(f"[Audio] Buffer: {buffer_duration:.2f}s, chunks: {chunk_count}")
                        else:
                            # 无数据，检查超时
                            current_time = time.time()
                            if not has_speech and current_time - self.last_audio_time > self.recognize_timeout:
                                silence_duration = current_time - self.last_audio_time
                                logger.info(f"[ASR] 未检测到语音: {silence_duration:.1f}s")
                                no_speech_event = ASRNoSpeechDetectedEvent(
                                    data_id=self.current_data_id or "",
                                    duration=silence_duration
                                )
                                self.eventBus.publish(no_speech_event)
                                self.stop_recording()
                                break
                            time.sleep(0.01)
                            continue
                    else:
                        # PyAudio 模式：从队列读取
                        try:
                            audio_chunk = self.audio_queue.get(timeout=0.1)
                            audio_buffer.append(audio_chunk)
                            buffer_duration += len(audio_chunk) / (4 * sample_rate)
                            chunk_count += 1
                            self.last_audio_time = time.time()
                            has_speech = True
                            silence_start_time = None  # 重置静默计时
                        
                            if chunk_count % 100 == 0:
                                logger.debug(f"[Audio] Buffer: {buffer_duration:.2f}s, chunks: {chunk_count}")
                            
                        except queue.Empty:
                            current_time = time.time()
                            
                            # 检查是否有有效语音
                            if not has_speech and current_time - self.last_audio_time > self.recognize_timeout:
                                silence_duration = current_time - self.last_audio_time
                                logger.info(f"[ASR] 未检测到语音: {silence_duration:.1f}s")
                                logger.debug(f"[Event] 发布 ASRNoSpeechDetectedEvent, data_id: {self.current_data_id}")
                                
                                # 发布无语音检测事件
                                no_speech_event = ASRNoSpeechDetectedEvent(
                                    data_id=self.current_data_id or "",
                                    duration=silence_duration
                                )
                                self.eventBus.publish(no_speech_event)
                                self.stop_recording()
                                break
                            
                            # 检查静默超时（说话完毕）
                            if has_speech and buffer_duration > self.min_audio_length:
                                if silence_start_time is None:
                                    silence_start_time = current_time
                                elif current_time - silence_start_time > self.silence_timeout:
                                    logger.info(f"[ASR] 检测到静默，用户已说完")
                                    logger.debug(f"[Audio] 总时长: {buffer_duration:.2f}s, 静默: {current_time - silence_start_time:.1f}s")
                                    # 处理最后的音频缓冲
                                    if audio_buffer:
                                        audio_data = b''.join(audio_buffer)
                                        audio_np = np.frombuffer(audio_data, dtype=np.float32)
                                        self._process_audio(audio_np)
                                    
                                    self.stop_recording()
                                    break
                            continue
                    
                    # 公共处理逻辑：定期转录和最大时长检查
                    # HAL 模式也需要检查静默超时
                    if self._use_hal and has_speech and buffer_duration > self.min_audio_length:
                        current_time = time.time()
                        if silence_start_time is None:
                            silence_start_time = current_time
                        elif current_time - silence_start_time > self.silence_timeout:
                            logger.info(f"[ASR] 检测到静默，用户已说完 (HAL)")
                            if audio_buffer:
                                audio_data = b''.join(audio_buffer)
                                audio_np = np.frombuffer(audio_data, dtype=np.float32)
                                self._process_audio(audio_np)
                            self.stop_recording()
                            break
                    
                    current_time = time.time()
                    # 定期转录处理
                    if (buffer_duration >= 2.0 and 
                        current_time - self.last_transcription_time >= transcription_interval):
                        
                        logger.debug(f"[Process] 处理音频缓冲: {buffer_duration:.2f}s")
                        audio_data = b''.join(audio_buffer)
                        audio_np = np.frombuffer(audio_data, dtype=np.float32)
                        
                        self._process_audio(audio_np)
                        
                        self.last_transcription_time = current_time
                        audio_buffer = []
                        buffer_duration = 0
                        chunk_count = 0
                    
                    # 检查最大时长
                    if buffer_duration > self.max_audio_length:
                        logger.warning(f"[Audio] 超过最大时长 {self.max_audio_length}s，强制处理")
                        audio_data = b''.join(audio_buffer)
                        audio_np = np.frombuffer(audio_data, dtype=np.float32)
                        self._process_audio(audio_np)
                        
                        audio_buffer = []
                        buffer_duration = 0
                        chunk_count = 0
                    
                    time.sleep(0.05)
                    
                except Exception as e:
                    logger.error(f"Recording worker error: {e}")
                    self.handle_error(e, fatal=False)
                    break
            
        except Exception as e:
            logger.error(f"Recording worker initialization error: {e}")
            self.handle_error(e, fatal=False)
            
        finally:
            # 清理音频资源（仅清理 PyAudio 模式的资源，HAL 设备由拥有者管理）
            if not self._use_hal:
                if stream:
                    stream.stop_stream()
                    stream.close()
                if p:
                    p.terminate()
            logger.info("Recording worker terminated")

    def _audio_callback(self, in_data, frame_count, time_info, status):
        '''
        :brief 音频回调函数
        :desc PyAudio的回调函数，将音频数据放入队列
        :param in_data: 音频数据
        :param frame_count: 帧数
        :param time_info: 时间信息
        :param status: 状态
        :return: (输出数据, 继续标志) (tuple)
        '''
        if self.is_recording:
            self.audio_queue.put(in_data)
        return (None, pyaudio.paContinue)

    def _process_audio(self, audio_data):
        '''
        :brief 处理音频数据
        :desc 对音频数据进行增强、VAD和转录，发布识别结果
        :param audio_data: 音频数据（numpy数组）
        '''
        try:
            # 测试模式下，忽略唤醒词检测
            if not self.wakeup_detected:
                logger.debug("测试模式：忽略唤醒词检测，直接处理音频")
                # 设置唤醒词检测为True，以便处理音频
                self.wakeup_detected = True
            
            if self.stateStore.get(KEY_VR_AUDIO_ENHANCEMENT_ENABLED, True):
                audio_data = self._enhance_audio(audio_data)
            
            if self.stateStore.get(KEY_VR_VAD_ENABLED, True):
                audio_data = self._voice_activity_detection(audio_data)
            
            if len(audio_data) == 0:
                logger.debug("音频数据为空，跳过处理")
                return
            
            # 检查音频数据长度，确保至少有1秒的有效音频（16000采样率下为16000个样本）
            sample_rate = self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000)
            min_samples = sample_rate  # 至少1秒
            if len(audio_data) < min_samples:
                logger.debug(f"音频数据过短（{len(audio_data)}样本），小于最小要求（{min_samples}样本），跳过处理")
                return
            
            logger.debug(f"处理音频数据，长度：{len(audio_data)}")
            result = self._transcribe(audio_data)
            
            if result and result.get("text", "").strip():
                text = result["text"].strip()
                logger.info(f"识别到文本：{text}")
                logger.debug(f"ASR识别成功: text='{text}', language={result.get('language', 'unknown')}")
                self._publish_result(text, result)
            else:
                logger.debug("未识别到文本或文本为空")
                    
        except Exception as e:
            logger.error(f"Audio processing error: {e}")
            self.handle_error(e, fatal=False)

    def _enhance_audio(self, audio_data):
        '''
        :brief 音频增强
        :desc 对音频进行归一化、高通滤波和预加重处理
        :param audio_data: 原始音频数据 (np.ndarray)
        :return: 增强后的音频数据 (np.ndarray)
        '''
        try:
            audio_data = librosa.util.normalize(audio_data).astype(np.float32)
            
            sample_rate = self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000)
            nyquist = 0.5 * sample_rate
            normal_cutoff = 80 / nyquist
            b, a = scipy.signal.butter(4, normal_cutoff, btype='high', analog=False)
            audio_data = scipy.signal.filtfilt(b, a, audio_data).astype(np.float32)
            
            pre_emphasis = 0.97
            audio_data = np.append(audio_data[0], audio_data[1:] - pre_emphasis * audio_data[:-1]).astype(np.float32)
            
            logger.debug(f"[Process] 音频增强完成: shape={audio_data.shape}")
            return audio_data
            
        except Exception as e:
            logger.warning(f"[Process] 音频增强失败: {e}")
            return audio_data

    def _voice_activity_detection(self, audio_data):
        '''
        :brief 语音活动检测
        :desc 检测音频中的语音片段，去除静音部分
        :param audio_data: 音频数据 (np.ndarray)
        :return: 包含语音的音频片段 (np.ndarray)
        '''
        try:
            sample_rate = self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000)
            frame_length = int(0.025 * sample_rate)
            hop_length = int(0.010 * sample_rate)
            
            rms = librosa.feature.rms(y=audio_data, frame_length=frame_length, hop_length=hop_length)[0]
            energy_threshold = 0.01
            
            voice_frames = rms > energy_threshold
            
            if not np.any(voice_frames):
                return np.array([], dtype=np.float32)
            
            voice_indices = np.where(voice_frames)[0]
            start_frame = voice_indices[0]
            end_frame = voice_indices[-1]
            
            start_sample = start_frame * hop_length
            end_sample = min((end_frame + 1) * hop_length, len(audio_data))
            
            return audio_data[start_sample:end_sample].astype(np.float32)
            
        except Exception as e:
            logger.warning(f"VAD failed: {e}")
            return audio_data.astype(np.float32)

    def _transcribe(self, audio_data):
        '''
        :brief 转录音频
        :desc 使用Whisper模型将音频转换为文本，并转换为简体中文
        :param audio_data: 音频数据 (np.ndarray)
        :return: 转录结果字典，包含text、language等信息 (dict)
        '''
        if not self.model:
            return None
        
        duration = len(audio_data)/16000
        logger.debug(f"[ASR] 转录开始: 音频长度={len(audio_data)}样本, 时长={duration:.2f}s")
        
        try:
            language = self.stateStore.get(KEY_VR_LANGUAGE, "zh")
            device = self.stateStore.get(KEY_VR_DEVICE, "cpu")
            
            result = self.model.transcribe(
                audio_data,
                language=language if language != "auto" else None,
                fp16=(device == "cuda"),
                temperature=0.0,
                best_of=5,
                beam_size=5,
                condition_on_previous_text=False  # 禁用基于之前文本的条件生成，减少张量不匹配问题
            )
            
            text = str(result["text"]).strip()
            simplified_text = self._convert_to_simplified(text)
            
            logger.debug(f"[ASR] 转录完成: text='{simplified_text[:50]}{'...' if len(simplified_text) > 50 else ''}', lang={result.get('language', 'unknown')}")
            
            return {
                "text": simplified_text,
                "original_text": text,
                "language": result.get("language", "unknown"),
                "processing_time": 0.0
            }
            
        except RuntimeError as e:
            # 捕获特定的张量尺寸不匹配错误
            if "size of tensor a" in str(e) and "must match" in str(e):
                logger.warning(f"[ASR] 跳过处理: Whisper张量尺寸不匹配错误")
                return None
            else:
                logger.error(f"[ASR] 转录错误: {e}")
                self.handle_error(e, fatal=False)
                return None
        except Exception as e:
            logger.error(f"[ASR] 转录错误: {e}")
            self.handle_error(e, fatal=False)
            return None

    def _convert_to_simplified(self, text):
        '''
        :brief 转换为简体中文
        :desc 使用OpenCC将繁体中文转换为简体中文
        :param text: 原始文本 (str)
        :return: 简体中文文本 (str)
        '''
        try:
            converter = opencc.OpenCC('t2s.json')
            return converter.convert(text)
        except Exception as e:
            logger.warning(f"OpenCC conversion failed: {e}")
            return text

    def _publish_result(self, text, result):
        '''
        :brief 发布识别结果事件
        :desc 将识别结果存储到DataBuffer并发布相关事件，包括完成事件
        :param text: 识别文本 (str)
        :param result: 识别结果字典 (dict)
        '''
        logger.info(f"[ASR] 识别结果: {text}")
        logger.debug(f"[ASR] data_id: {self.current_data_id}, language: {result.get('language', 'unknown')}")
        
        # 将识别结果存储到data_buffer中
        data_id = self.dataBuffer.put(text)
        logger.debug(f"[Data] 结果已存储, buffer_id: {data_id}")
        
        self.stateStore.set(KEY_VR_LAST_RESULT, text)
        self.stateStore.set(KEY_VR_LAST_RECOGNITION_TIME, time.time())
        
        count = self.stateStore.get(KEY_VR_RECOGNITION_COUNT, 0) + 1
        self.stateStore.set(KEY_VR_RECOGNITION_COUNT, count)
        
        # 发布文本可用事件
        text_event = ASRTextAvailableEvent(data_id=data_id)
        self.eventBus.publish(text_event)
        logger.debug(f"[Event] → ASRTextAvailableEvent, buffer_id: {data_id}")
        
        # 发布完成事件
        completed_event = ASRCompletedEvent(
            data_id=self.current_data_id or "",
            has_result=True,
            text=text
        )
        self.eventBus.publish(completed_event)
        logger.debug(f"[Event] → ASRCompletedEvent, has_result=True, text='{text[:20]}...'")
        
        # 向后兼容的事件
        legacy_event = VoiceRecognitionResultEvent(
            text=text,
            language=result.get("language", ""),
            confidence=0.0,
            processing_time=result.get("processing_time", 0.0),
            data_id=self.current_data_id or ""
        )
        self.eventBus.publish(legacy_event)

    def transcribe_file(self, audio_path):
        '''
        :brief 转录音频文件
        :desc 从文件加载音频并进行转录
        :param audio_path: 音频文件路径 (str)
        :return: 转录结果或错误信息 (dict)
        '''
        if not self.model:
            logger.error("Model not loaded")
            return {"error": "Model not loaded"}
        
        try:
            audio, sr = librosa.load(audio_path, sr=self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000))
            result = self._transcribe(audio)
            return result
        except Exception as e:
            logger.error(f"File transcription error: {e}")
            self.handle_error(e, fatal=False)
            return {"error": str(e)}


__all__ = ["VoiceRecognition"]
