'''
:brief 语音识别模块

:features 主要功能
    - 实时语音识别
    - Whisper 模型集成
    - 语音活动检测（VAD）
    - 音频增强
    - 唤醒词检测
    - 音频文件转录

:author xwj
:date 2026/01/04
:version 1.0.0
:history
    0.1.0 - 2025/12/28
        :brief First Commit
    1.0.0 - 2026/01/04
        :brief 继承 SubModule 基类，规范化模块接口
'''
from typing import * # type: ignore
import logging
import time
import threading
import queue
import numpy as np
import pyaudio
import torch
import whisper
import librosa
from pathlib import Path

try:
    from rich.logging import RichHandler
except ImportError:
    RichHandler = None

from core.init.submod import SubModule
from config import CONFIG_PATH, MODEL_PATH

from .events import (
    WakeWordDetectedEvent,
    MicrophoneStartedEvent,
    MicrophoneStoppedEvent,
    VoiceRecognitionResultEvent,
    VoiceRecognitionStopEvent,
    VoiceRecognitionErrorEvent,
    ModelLoadedEvent,
    ModelLoadErrorEvent,
    VoiceRecognitionControlEvent,
)
from .states import (
    KEY_VR_MODEL_NAME,
    KEY_VR_MODEL_SIZE,
    KEY_VR_DEVICE,
    KEY_VR_LANGUAGE,
    KEY_VR_SAMPLE_RATE,
    KEY_VR_CHANNELS,
    KEY_VR_WAKE_WORD,
    KEY_VR_WAKE_WORD_THRESHOLD,
    KEY_VR_MICROPHONE_ACTIVE,
    KEY_VR_RUNNING,
    KEY_VR_MODEL_LOADED,
    KEY_VR_MODEL_LOAD_TIME,
    KEY_VR_LAST_RESULT,
    KEY_VR_LAST_RECOGNITION_TIME,
    KEY_VR_RECOGNITION_COUNT,
    KEY_VR_ERROR_COUNT,
    KEY_VR_LAST_ERROR,
    KEY_VR_BUFFER_SIZE,
    KEY_VR_TRANSCRIPTION_INTERVAL,
    KEY_VR_AUDIO_ENHANCEMENT_ENABLED,
    KEY_VR_VAD_ENABLED,
    KEY_VR_MODEL_DIR,
    KEY_VR_CONFIG_PATH,
)

logger = logging.getLogger("voice-recognition")


class VoiceRecognition(SubModule):
    '''
    :brief 语音识别管理器
    
    提供实时语音识别功能，支持 Whisper 模型、语音活动检测和音频增强。
    继承自 SubModule 基类，符合标准子模块接口规范。
    '''
    
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        '''
        :brief 子模块构造函数
        
        :param eventBus: 事件总线，用于发布和订阅事件
        :param stateStore: 状态存储，用于持久化模块状态
        :param dataBuffer: 数据缓冲区，用于模块间数据交换
        :param streamChannel: 流通道，用于实时数据流传输
        '''
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "VoiceRecognition"
        
        self.model = None
        self.is_recording = False
        self.audio_queue = queue.Queue()
        self.recording_thread = None
        self.last_transcription_time = 0
        self.wake_word_detected = False
        self.should_stop = False

    def initialize(
        self,
        model_name="base",
        model_size="base",
        device=None,
        language="zh",
        sample_rate=16000,
        channels=1,
        wake_word="",
        wake_word_threshold=0.5,
        transcription_interval=3.0,
        audio_enhancement_enabled=True,
        vad_enabled=True,
        **kwargs
    ):
        '''
        :brief 初始化模块
        
        子类必须实现此方法，执行以下操作：
        1. 加载配置文件
        2. 初始化内部状态
        3. 订阅所需的事件
        4. 设置 self._initialized = True
        
        :param model_name: 模型名称
        :param model_size: 模型尺寸
        :param device: 运行设备（cpu/cuda）
        :param language: 识别语言
        :param sample_rate: 采样率
        :param channels: 声道数
        :param wake_word: 唤醒词
        :param wake_word_threshold: 唤醒词阈值
        :param transcription_interval: 转录间隔（秒）
        :param audio_enhancement_enabled: 是否启用音频增强
        :param vad_enabled: 是否启用语音活动检测
        :param kwargs: 模块特定的初始化参数
        :raises Exception: 初始化失败时抛出异常
        '''
        try:
            logger.info("Initializing Voice Recognition module...")
            
            device = device or ("cuda" if torch.cuda.is_available() else "cpu")
            
            self.stateStore.set(KEY_VR_MODEL_NAME, model_name)
            self.stateStore.set(KEY_VR_MODEL_SIZE, model_size)
            self.stateStore.set(KEY_VR_DEVICE, device)
            self.stateStore.set(KEY_VR_LANGUAGE, language)
            self.stateStore.set(KEY_VR_SAMPLE_RATE, sample_rate)
            self.stateStore.set(KEY_VR_CHANNELS, channels)
            self.stateStore.set(KEY_VR_WAKE_WORD, wake_word)
            self.stateStore.set(KEY_VR_WAKE_WORD_THRESHOLD, wake_word_threshold)
            self.stateStore.set(KEY_VR_MICROPHONE_ACTIVE, False)
            self.stateStore.set(KEY_VR_RUNNING, False)
            self.stateStore.set(KEY_VR_MODEL_LOADED, False)
            self.stateStore.set(KEY_VR_RECOGNITION_COUNT, 0)
            self.stateStore.set(KEY_VR_ERROR_COUNT, 0)
            self.stateStore.set(KEY_VR_TRANSCRIPTION_INTERVAL, transcription_interval)
            self.stateStore.set(KEY_VR_AUDIO_ENHANCEMENT_ENABLED, audio_enhancement_enabled)
            self.stateStore.set(KEY_VR_VAD_ENABLED, vad_enabled)
            
            self.stateStore.set(KEY_VR_CONFIG_PATH, str(CONFIG_PATH))
            self.stateStore.set(KEY_VR_MODEL_DIR, str(MODEL_PATH / "whisper"))
            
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
        
        子类必须实现此方法，执行以下操作：
        1. 取消订阅所有事件
        2. 释放资源（文件句柄、网络连接等）
        3. 保存必要的状态
        4. 设置 self._initialized = False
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
        
        子类必须实现此方法，通常的实现为：
        1. 调用 shutdown() 关闭模块
        2. 调用 initialize(**kwargs) 重新初始化
        
        :param kwargs: 重启时的初始化参数，如果未提供则使用默认值
        '''
        model_name = kwargs.get('model_name', self.stateStore.get(KEY_VR_MODEL_NAME, "base"))
        model_size = kwargs.get('model_size', self.stateStore.get(KEY_VR_MODEL_SIZE, "base"))
        device = kwargs.get('device', self.stateStore.get(KEY_VR_DEVICE, "cpu"))
        language = kwargs.get('language', self.stateStore.get(KEY_VR_LANGUAGE, "zh"))
        sample_rate = kwargs.get('sample_rate', self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000))
        channels = kwargs.get('channels', self.stateStore.get(KEY_VR_CHANNELS, 1))
        wake_word = kwargs.get('wake_word', self.stateStore.get(KEY_VR_WAKE_WORD, ""))
        wake_word_threshold = kwargs.get('wake_word_threshold', self.stateStore.get(KEY_VR_WAKE_WORD_THRESHOLD, 0.5))
        transcription_interval = kwargs.get('transcription_interval', self.stateStore.get(KEY_VR_TRANSCRIPTION_INTERVAL, 3.0))
        audio_enhancement_enabled = kwargs.get('audio_enhancement_enabled', self.stateStore.get(KEY_VR_AUDIO_ENHANCEMENT_ENABLED, True))
        vad_enabled = kwargs.get('vad_enabled', self.stateStore.get(KEY_VR_VAD_ENABLED, True))
        
        self.shutdown()
        self.initialize(
            model_name=model_name,
            model_size=model_size,
            device=device,
            language=language,
            sample_rate=sample_rate,
            channels=channels,
            wake_word=wake_word,
            wake_word_threshold=wake_word_threshold,
            transcription_interval=transcription_interval,
            audio_enhancement_enabled=audio_enhancement_enabled,
            vad_enabled=vad_enabled
        )
    
    def subscribe_events(self) -> None:
        '''
        :brief 订阅需要处理的事件
        '''
        self.eventBus.subscribe(VoiceRecognitionStopEvent, self._on_stop_event)
        self.eventBus.subscribe(VoiceRecognitionControlEvent, self._on_control_event)
    
    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件
        '''
        self.eventBus.unsubscribe(VoiceRecognitionStopEvent, self._on_stop_event)
        self.eventBus.unsubscribe(VoiceRecognitionControlEvent, self._on_control_event)

    def _on_control_event(self, event: VoiceRecognitionControlEvent):
        '''
        :brief 处理语音识别控制事件
        
        :param event: 控制事件
        '''
        logger.info(f"Received control event: {event.action}")
        
        if event.action == "start":
            if not self._initialized:
                logger.info("Module not initialized, initializing...")
                self.initialize(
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
            
            self.start_recording()
            
        elif event.action == "stop":
            self.stop_recording()

    def _load_model(self):
        '''
        :brief 加载Whisper模型
        '''
        try:
            model_name = self.stateStore.get(KEY_VR_MODEL_NAME, "base")
            model_size = self.stateStore.get(KEY_VR_MODEL_SIZE, "base")
            device = self.stateStore.get(KEY_VR_DEVICE, "cpu")
            model_dir = self.stateStore.get(KEY_VR_MODEL_DIR)
            
            logger.info(f"Loading Whisper model: {model_name}, size: {model_size}, device: {device}")
            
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
            self.wake_word_detected = False
            self.audio_queue = queue.Queue()
            self.last_transcription_time = 0
            
            self.recording_thread = threading.Thread(target=self._recording_worker)
            self.recording_thread.daemon = True
            self.recording_thread.start()
            
            self.stateStore.set(KEY_VR_RUNNING, True)
            self.stateStore.set(KEY_VR_MICROPHONE_ACTIVE, True)
            
            logger.info("Recording started")
            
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
            
            logger.info("Recording stopped")
            
            event = MicrophoneStoppedEvent(reason="user_requested")
            self.eventBus.publish(event)
            
        except Exception as e:
            logger.error(f"Error stopping recording: {e}")
            self.handle_error(e, fatal=False)

    def _on_stop_event(self, event: VoiceRecognitionStopEvent):
        '''
        :brief 处理停止事件
        
        :param event: 停止事件
        '''
        logger.info(f"Received stop event: {event.reason}")
        self.stop_recording()

    def _recording_worker(self):
        '''
        :brief 录音工作线程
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
            
            while self.is_recording and not self.should_stop:
                try:
                    try:
                        audio_chunk = self.audio_queue.get(timeout=0.1)
                        audio_buffer.append(audio_chunk)
                        buffer_duration += len(audio_chunk) / (4 * sample_rate)
                    except queue.Empty:
                        pass
                    
                    current_time = time.time()
                    if (buffer_duration >= 2.0 and 
                        current_time - self.last_transcription_time >= transcription_interval):
                        
                        audio_data = b''.join(audio_buffer)
                        audio_np = np.frombuffer(audio_data, dtype=np.float32)
                        
                        self._process_audio(audio_np)
                        
                        self.last_transcription_time = current_time
                        audio_buffer = []
                        buffer_duration = 0
                    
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
        '''
        if self.is_recording:
            audio_np = np.frombuffer(in_data, dtype=np.float32)
            self.audio_queue.put(audio_np.tobytes())
        return (None, pyaudio.paContinue)

    def _process_audio(self, audio_data):
        '''
        :brief 处理音频数据
        '''
        try:
            if self.stateStore.get(KEY_VR_AUDIO_ENHANCEMENT_ENABLED, True):
                audio_data = self._enhance_audio(audio_data)
            
            if self.stateStore.get(KEY_VR_VAD_ENABLED, True):
                audio_data = self._voice_activity_detection(audio_data)
            
            if len(audio_data) == 0:
                return
            
            result = self._transcribe(audio_data.astype(np.float32))
            
            if result and result.get("text", "").strip():
                text = result["text"].strip()
                
                wake_word = self.stateStore.get(KEY_VR_WAKE_WORD, "")
                if wake_word and wake_word in text:
                    self._handle_wake_word(text)
                else:
                    self._publish_result(text, result)
                    
        except Exception as e:
            logger.error(f"Audio processing error: {e}")
            self.handle_error(e, fatal=False)

    def _enhance_audio(self, audio_data):
        '''
        :brief 音频增强
        '''
        try:
            audio_data = librosa.util.normalize(audio_data).astype(np.float32)
            
            try:
                import scipy.signal
                sample_rate = self.stateStore.get(KEY_VR_SAMPLE_RATE, 16000)
                nyquist = 0.5 * sample_rate
                normal_cutoff = 80 / nyquist
                b, a = scipy.signal.butter(4, normal_cutoff, btype='high', analog=False)
                audio_data = scipy.signal.filtfilt(b, a, audio_data).astype(np.float32)
            except ImportError:
                pass
            
            pre_emphasis = 0.97
            audio_data = np.append(audio_data[0], audio_data[1:] - pre_emphasis * audio_data[:-1]).astype(np.float32)
            
            return audio_data
            
        except Exception as e:
            logger.warning(f"Audio enhancement failed: {e}")
            return audio_data.astype(np.float32)

    def _voice_activity_detection(self, audio_data):
        '''
        :brief 语音活动检测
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
        '''
        if not self.model:
            return None
        
        try:
            language = self.stateStore.get(KEY_VR_LANGUAGE, "zh")
            device = self.stateStore.get(KEY_VR_DEVICE, "cpu")
            
            audio_data = audio_data.astype(np.float32)
            logger.debug(f"Audio data shape: {audio_data.shape}, dtype: {audio_data.dtype}")
            
            result = self.model.transcribe(
                audio_data,
                language=language if language != "auto" else None,
                fp16=(device == "cuda"),
                temperature=0.0,
                best_of=5,
                beam_size=5
            )
            
            text = result["text"].strip()
            simplified_text = self._convert_to_simplified(text)
            
            return {
                "text": simplified_text,
                "original_text": text,
                "language": result.get("language", "unknown"),
                "processing_time": 0.0
            }
            
        except Exception as e:
            logger.error(f"Transcription error: {e}")
            self.handle_error(e, fatal=False)
            return None

    def _convert_to_simplified(self, text):
        '''
        :brief 转换为简体中文
        '''
        try:
            import opencc
            converter = opencc.OpenCC('t2s.json')
            return converter.convert(text)
        except ImportError:
            return text

    def _handle_wake_word(self, text):
        '''
        :brief 处理唤醒词
        
        :param text: 识别文本
        '''
        logger.info(f"Wake word detected: {text}")
        
        wake_word = self.stateStore.get(KEY_VR_WAKE_WORD, "")
        threshold = self.stateStore.get(KEY_VR_WAKE_WORD_THRESHOLD, 0.5)
        
        event = WakeWordDetectedEvent(wake_word=wake_word, confidence=threshold)
        self.eventBus.publish(event)
        
        if self.wake_word_detected:
            logger.info("Wake word detected again, restarting...")
            self.stop_recording()
            time.sleep(0.5)
            self.start_recording()
        else:
            self.wake_word_detected = True

    def _publish_result(self, text, result):
        '''
        :brief 发布识别结果
        
        :param text: 识别文本
        :param result: 转录结果
        '''
        logger.info(f"Recognition result: {text}")
        
        self.stateStore.set(KEY_VR_LAST_RESULT, text)
        self.stateStore.set(KEY_VR_LAST_RECOGNITION_TIME, time.time())
        
        count = self.stateStore.get(KEY_VR_RECOGNITION_COUNT, 0) + 1
        self.stateStore.set(KEY_VR_RECOGNITION_COUNT, count)
        
        event = VoiceRecognitionResultEvent(
            text=text,
            language=result.get("language", ""),
            confidence=0.0,
            processing_time=result.get("processing_time", 0.0)
        )
        self.eventBus.publish(event)

    def transcribe_file(self, audio_path):
        '''
        :brief 转录音频文件
        
        :param audio_path: 音频文件路径
        :return: 转录结果字典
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
