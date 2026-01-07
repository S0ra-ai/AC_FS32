'''
:brief 语音识别模块
:desc 提供基于Whisper的实时语音识别功能，支持多语言识别、音频增强、语音活动检测等
:author xwj
:date 2026/01/04
:version 1.0.0
'''
from typing import Any, Callable, Dict, List, Optional, Union
import time
import threading
import logging
import queue
import json
import numpy as np
import pyaudio
import torch
import whisper
import librosa
import scipy
import opencc
import uuid
from pathlib import Path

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
    :return: 配置字典
    '''
    config_file = CONFIG_PATH / "voice_recognition.json"
    default_config = {
        "model_name": "base",
        "model_size": "base",
        "device": "cpu",
        "language": "zh",
        "sample_rate": 16000,
        "channels": 1,
        "transcription_interval": 3.0,
        "audio_enhancement_enabled": True,
        "vad_enabled": True
    }
    
    if config_file.exists():
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                default_config.update(config)
                logger.info(f"Loaded config from {config_file}")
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
        
        # 唤醒词相关属性
        self.wakeup_detected = False
        self.current_data_id = None  # 由DataBuffer生成
        self.active_wakeup_word = None
        self.recognizing = False
        self.last_audio_time = time.time()
        self.recognize_timeout = 5.0  # 5秒超时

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
        self.eventBus.subscribe(VoiceRecognitionStopEvent, self._on_stop_event)
        self.eventBus.subscribe(VoiceRecognitionErrorEvent, self._on_error_event)
        self.eventBus.subscribe(VoiceRecognitionControlEvent, self._on_control_event)
        
        if WakeupDetectedEvent is not None:
            self.eventBus.subscribe(WakeupDetectedEvent, self._on_wakeup_detected)
            logger.info("Subscribed to WakeupDetectedEvent")
    
    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件
        :desc 取消订阅停止事件、错误事件和控制事件
        '''
        self.eventBus.unsubscribe(VoiceRecognitionStopEvent, self._on_stop_event)
        self.eventBus.unsubscribe(VoiceRecognitionErrorEvent, self._on_error_event)
        self.eventBus.unsubscribe(VoiceRecognitionControlEvent, self._on_control_event)
        
        if WakeupDetectedEvent is not None:
            self.eventBus.unsubscribe(WakeupDetectedEvent, self._on_wakeup_detected)

    def _load_model(self):
        '''
        :brief 加载Whisper模型
        :desc 通过ModelManager获取模型路径并加载Whisper模型，发布模型加载完成事件
        '''
        try:
            model_name = self.stateStore.get(KEY_VR_MODEL_NAME, "base")
            model_size = self.stateStore.get(KEY_VR_MODEL_SIZE, "base")
            device = self.stateStore.get(KEY_VR_DEVICE, "cpu")
            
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
            logger.info(f"Model path: {model_path or 'default'}")
            
            start_time = time.time()
            self.model = whisper.load_model(model_size, device=device, download_root=model_dir)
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
        :return: 是否成功启动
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
            logger.info(f"Generated new data_id: {self.current_data_id} for recording session")
            
            self.recording_thread = threading.Thread(target=self._recording_worker)
            self.recording_thread.daemon = True
            self.recording_thread.start()
            
            self.stateStore.set(KEY_VR_RUNNING, True)
            self.stateStore.set(KEY_VR_MICROPHONE_ACTIVE, True)
            
            logger.info(f"Recording started with data_id: {self.current_data_id}")
            
            sample_rate = self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000)
            channels = self.stateStore.get(KEY_VR_CHANNELS, 1)
            event = MicrophoneStartedEvent(sample_rate=sample_rate, channels=channels)
            self.eventBus.publish(event)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            self.handle_error(e, fatal=False)
            return False

    def stop_recording(self):
        '''
        :brief 停止录音
        :desc 停止录音线程，关闭音频流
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
            
            logger.info(f"Recording stopped (data_id: {self.current_data_id})")
            
            # 重置唤醒词检测状态，确保下次需要重新检测唤醒词
            self.wakeup_detected = False
            
            event = MicrophoneStoppedEvent(reason="user_requested")
            self.eventBus.publish(event)
            
        except Exception as e:
            logger.error(f"Error stopping recording: {e}")
            self.handle_error(e, fatal=False)

    def _on_stop_event(self, event: VoiceRecognitionStopEvent):
        '''
        :brief 处理停止事件
        :param event: 停止事件对象
        '''
        logger.info(f"Received stop event: {event.reason}")
        self.stop_recording()

    def _on_error_event(self, event: VoiceRecognitionErrorEvent):
        '''
        :brief 处理错误事件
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
        logger.info(f"Received control event: {event.action}")
        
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
        logger.info(f"Received WakeupDetectedEvent: {event.wakeup_word}")
        
        # 如果语音识别已经在运行，中断当前识别并重新开始
        if self.stateStore.get(KEY_VR_RUNNING, False):
            logger.info(f"Voice recognition already running, interrupting current session")
            
            # 发布被打断事件
            interrupted_event = ASRInterruptedEvent(data_id=self.current_data_id)
            self.eventBus.publish(interrupted_event)
            logger.info(f"Published ASRInterruptedEvent for data_id: {self.current_data_id}")
            
            # 停止当前录音
            self.stop_recording()
        
        # 首次启动语音识别
        logger.info(f"Starting voice recognition due to wakeup word detection")
        
        # 更新状态
        self.active_wakeup_word = event.wakeup_word
        self.wakeup_detected = True
        self.last_audio_time = time.time()  # 重置超时计时器
        
        # 启动录音
        self.start_recording()

    def _recording_worker(self):
        '''
        :brief 录音工作线程
        :desc 持续采集音频数据，定期进行语音识别
        '''
        p = pyaudio.PyAudio()
        stream = None
        
        try:
            sample_rate = self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000)
            chunk_size = 1024
            transcription_interval = self.stateStore.get(KEY_VR_TRANSCRIPTION_INTERVAL, 3.0)
            
            stream = p.open(
                format=pyaudio.paFloat32,
                channels=1,
                rate=sample_rate,
                input=True,
                frames_per_buffer=chunk_size,
                stream_callback=self._audio_callback
            )
            
            stream.start_stream()
            logger.info("Recording worker started")
            
            audio_buffer = []
            buffer_duration = 0
            chunk_count = 0
            
            while self.is_recording and not self.should_stop:
                try:
                    try:
                        audio_chunk = self.audio_queue.get(timeout=0.1)
                        audio_buffer.append(audio_chunk)
                        buffer_duration += len(audio_chunk) / (4 * sample_rate)
                        chunk_count += 1
                        self.last_audio_time = time.time()  # 更新最后音频时间
                        if chunk_count % 100 == 0:
                            logger.debug(f"Buffer duration: {buffer_duration:.2f}s, chunks: {chunk_count}")
                    except queue.Empty:
                        # 检查超时
                        current_time = time.time()
                        if current_time - self.last_audio_time > self.recognize_timeout:
                            logger.info(f"ASR timeout detected, no audio input for {current_time - self.last_audio_time:.1f}s")
                            # 发布超时事件
                            timeout_event = ASRTimeoutEvent(data_id=self.current_data_id)
                            self.eventBus.publish(timeout_event)
                            logger.info(f"Published ASRTimeoutEvent for data_id: {self.current_data_id}")
                            # 停止录音
                            self.stop_recording()
                            break
                        pass
                    
                    current_time = time.time()
                    if (buffer_duration >= 2.0 and 
                        current_time - self.last_transcription_time >= transcription_interval):
                        
                        logger.info(f"Processing audio buffer: {buffer_duration:.2f}s")
                        audio_data = b''.join(audio_buffer)
                        audio_np = np.frombuffer(audio_data, dtype=np.float32)
                        
                        self._process_audio(audio_np)
                        
                        self.last_transcription_time = current_time
                        audio_buffer = []
                        buffer_duration = 0
                        chunk_count = 0
                    
                    if buffer_duration > 10.0:
                        audio_buffer = []
                        buffer_duration = 0
                    
                    time.sleep(0.05)
                    
                except Exception as e:
                    logger.error(f"Recording worker error: {e}")
                    self.handle_error(e, fatal=False)
                    break
            
        except Exception as e:
            logger.error(f"Recording worker initialization error: {e}")
            self.handle_error(e, fatal=False)
            
        finally:
            if stream:
                stream.stop_stream()
                stream.close()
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
        :return: (输出数据, 继续标志)
        '''
        if self.is_recording:
            self.audio_queue.put(in_data)
        return (None, pyaudio.paContinue)

    def _process_audio(self, audio_data):
        '''
        :brief 处理音频数据
        :desc 对音频数据进行增强、VAD和转录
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
                self._publish_result(text, result)
            else:
                logger.debug("未识别到文本")
                    
        except Exception as e:
            logger.error(f"Audio processing error: {e}")
            self.handle_error(e, fatal=False)

    def _enhance_audio(self, audio_data):
        '''
        :brief 音频增强
        :desc 对音频进行归一化、高通滤波和预加重处理
        :param audio_data: 原始音频数据
        :return: 增强后的音频数据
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
            
            return audio_data
            
        except Exception as e:
            logger.warning(f"Audio enhancement failed: {e}")
            return audio_data

    def _voice_activity_detection(self, audio_data):
        '''
        :brief 语音活动检测
        :desc 检测音频中的语音片段，去除静音部分
        :param audio_data: 音频数据
        :return: 包含语音的音频片段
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
        :desc 使用Whisper模型将音频转换为文本
        :param audio_data: 音频数据
        :return: 转录结果字典，包含text、language等信息
        '''
        if not self.model:
            return None
        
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
            
            text = result["text"].strip()
            simplified_text = self._convert_to_simplified(text)
            
            return {
                "text": simplified_text,
                "original_text": text,
                "language": result.get("language", "unknown"),
                "processing_time": 0.0
            }
            
        except RuntimeError as e:
            # 捕获特定的张量尺寸不匹配错误
            if "size of tensor a" in str(e) and "must match" in str(e):
                logger.warning(f"跳过处理：Whisper模型出现张量尺寸不匹配错误: {e}")
                return None
            else:
                logger.error(f"转录错误: {e}")
                self.handle_error(e, fatal=False)
                return None
        except Exception as e:
            logger.error(f"转录错误: {e}")
            self.handle_error(e, fatal=False)
            return None

    def _convert_to_simplified(self, text):
        '''
        :brief 转换为简体中文
        :desc 使用OpenCC将繁体中文转换为简体中文
        :param text: 原始文本
        :return: 简体中文文本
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
        :param text: 识别文本
        :param result: 识别结果字典
        '''
        logger.info(f"Recognition result: {text} (data_id: {self.current_data_id})")
        
        # 将识别结果存储到data_buffer中，使用DataBuffer生成的data_id
        data_id = self.dataBuffer.put(text)
        logger.info(f"Stored recognition result in data_buffer with data_id: {data_id}")
        
        self.stateStore.set(KEY_VR_LAST_RESULT, text)
        self.stateStore.set(KEY_VR_LAST_RECOGNITION_TIME, time.time())
        
        count = self.stateStore.get(KEY_VR_RECOGNITION_COUNT, 0) + 1
        self.stateStore.set(KEY_VR_RECOGNITION_COUNT, count)
        
        # 发布ASRTextAvailableEvent事件，携带DataBuffer生成的data_id
        event = ASRTextAvailableEvent(data_id=data_id)
        self.eventBus.publish(event)
        logger.info(f"Published ASRTextAvailableEvent for data_id: {data_id}")
        
        # 也可以保留原来的事件，用于向后兼容
        legacy_event = VoiceRecognitionResultEvent(
            text=text,
            language=result.get("language", ""),
            confidence=0.0,
            processing_time=result.get("processing_time", 0.0),
            data_id=self.current_data_id
        )
        self.eventBus.publish(legacy_event)

    def transcribe_file(self, audio_path):
        '''
        :brief 转录音频文件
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
