'''
:brief 文字转语音模块

:desc
    提供基于Piper TTS的文字转语音功能
    实现了离线语音合成，支持自动模型下载和管理，采用事件驱动架构

:author xwj
:date 2026/01/09
:version 1.0.0
:history
    1.0.0 - 2026/01/09
        :brief 初始版本
        :details 实现基本的TTS功能，支持Piper TTS引擎
'''
from __future__ import annotations
import logging
import threading
from typing import TYPE_CHECKING, Any, Optional
import uuid
import time
from pathlib import Path

# 第三方库
import numpy as np

# 核心组件
from core import EventBus, StateStore, DataBuffer, StreamChannel
from core.pub.event import SystemStoppingEvent
from core.init.submod import SubModule
from core.ModelManager import get_model_manager

# 日志系统
from sub.logger import Logger

# 注册初始化器
from core.init import register_initializer

# 本模块定义
from .states import (
    KEY_TTS_ENABLED,
    KEY_TTS_ENGINE,
    KEY_TTS_RATE,
    KEY_TTS_VOLUME,
    KEY_TTS_MODEL,
    KEY_TTS_STATE,
    KEY_TTS_IS_SPEAKING,
    KEY_TTS_SAMPLE_RATE,
    KEY_TTS_CHANNELS,
    KEY_TTS_CHUNK_SIZE,
    KEY_TTS_BUFFER_SIZE,
    KEY_TTS_LANGUAGE,
    KEY_TTS_VOICE,
    KEY_TTS_PITCH,
    KEY_TTS_SPEED,
    STATE_TTS_IDLE,
    STATE_TTS_SPEAKING,
    STATE_TTS_ERROR,
    DEFAULT_TTS_ENABLED,
    DEFAULT_TTS_ENGINE,
    DEFAULT_TTS_RATE,
    DEFAULT_TTS_VOLUME,
    DEFAULT_TTS_MODEL,
    DEFAULT_TTS_SAMPLE_RATE,
    DEFAULT_TTS_CHANNELS,
    DEFAULT_TTS_CHUNK_SIZE,
    DEFAULT_TTS_BUFFER_SIZE,
    DEFAULT_TTS_LANGUAGE,
    DEFAULT_TTS_VOICE,
    DEFAULT_TTS_PITCH,
    DEFAULT_TTS_SPEED,
)

from .events import (
    TTSRequestEvent,
    TTSStateChangeEvent,
    TTSSpeakStartEvent,
    TTSSpeakEndEvent,
    TTSEngineConfigEvent,
)

# Piper TTS相关导入
from piper.voice import PiperVoice

# 模型加载器
from src.model.piper import PiperModelLoader

if TYPE_CHECKING:
    pass

class TextToSpeechController(SubModule):
    '''文字转语音控制器'''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "TextToSpeechController"
        self.logger = Logger.get_logger(self.module_name)

        self._enabled = DEFAULT_TTS_ENABLED
        self._engine = "piper"  # 强制使用Piper TTS
        self._rate = DEFAULT_TTS_RATE
        self._volume = DEFAULT_TTS_VOLUME
        self._model = "zh_CN-huayan-medium"  # 强制使用指定模型
        self._sample_rate = DEFAULT_TTS_SAMPLE_RATE
        self._channels = DEFAULT_TTS_CHANNELS
        self._chunk_size = DEFAULT_TTS_CHUNK_SIZE
        self._buffer_size = DEFAULT_TTS_BUFFER_SIZE
        self._language = DEFAULT_TTS_LANGUAGE
        self._voice = DEFAULT_TTS_VOICE
        self._pitch = DEFAULT_TTS_PITCH
        self._speed = DEFAULT_TTS_SPEED

        self._running = False
        self._state = STATE_TTS_IDLE
        self._is_speaking = False
        self._current_request_id = None
        self._current_text = ""
        self._tts_engine_instance = None
        self._tts_engine_lock = threading.Lock()
        self._speak_thread = None
        self._shutdown_event = threading.Event()

        self._audio_output_channel = streamChannel

    def initialize(self, **kwargs):
        try:
            self._load_config()
            self._initialize_engine()
            self._init_states()
            self.subscribe_events()
            self._initialized = True
            self.logger.info(f"TTS模块初始化完成 (引擎: {self._engine}, 模型: {self._model})")
            return True
        except Exception as e:
            self.handle_error(e, fatal=True)
            self._initialized = False
            self.logger.exception("TTS模块初始化失败")
            return False

    def shutdown(self):
        if not self._initialized:
            return
        try:
            self.stop()
            self.unsubscribe_events()
            self._cleanup_engine()
            self._reset_states()
            self._initialized = False
            self.logger.info("TTS模块已关闭")
        except Exception as e:
            self.handle_error(e, fatal=False)
            self.logger.exception("TTS模块关闭异常")

    def restart(self, **kwargs):
        self.logger.info("正在重启TTS模块...")
        self.shutdown()
        self.initialize(**kwargs)

    def subscribe_events(self):
        self.eventBus.subscribe(SystemStoppingEvent, self._on_system_stopping)
        self.eventBus.subscribe(TTSRequestEvent, self._on_tts_request)
        self.eventBus.subscribe(TTSEngineConfigEvent, self._on_engine_config)
    
    def unsubscribe_events(self):
        self.eventBus.unsubscribe(SystemStoppingEvent, self._on_system_stopping)
        self.eventBus.unsubscribe(TTSRequestEvent, self._on_tts_request)
        self.eventBus.unsubscribe(TTSEngineConfigEvent, self._on_engine_config)

    def start(self):
        if not self._enabled:
            self.logger.warning("[TTS] 模块未启用")
            return False
        if self._running:
            self.logger.warning("TTS模块已在运行")
            return True
        try:
            self._running = True
            self._set_state(STATE_TTS_IDLE, "模块启动")
            self.logger.info("TTS模块已启动")
            return True
        except Exception as e:
            self.handle_error(e, fatal=False)
            return False

    def stop(self):
        if not self._running:
            return True
        try:
            self._running = False
            self._shutdown_event.set()
            if self._is_speaking:
                self._stop_speaking()
            self._set_state(STATE_TTS_IDLE, "模块停止")
            self.logger.info("TTS模块已停止")
            return True
        except Exception as e:
            self.handle_error(e, fatal=False)
            return False

    def _load_config(self):
        '''
        :brief 加载配置参数
        '''
        # 从配置文件加载配置
        import json
        from pathlib import Path
        
        config_path = Path(__file__).parent.parent.parent.parent / "config" / "text_to_speech.json"
        config_data = {}
        
        # 检查配置文件是否存在
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                self.logger.info(f"成功从 {config_path} 加载TTS配置")
            except Exception as e:
                self.logger.error(f"[Config] 加载TTS配置文件失败: {e}")
                config_data = {}
        else:
            self.logger.warning(f"TTS配置文件 {config_path} 不存在，使用默认配置")
        
        # 从配置文件或默认值设置参数
        self._enabled = config_data.get("TTS_ENABLED", DEFAULT_TTS_ENABLED)
        # 始终使用Piper TTS
        self._engine = "piper"
        self._rate = config_data.get("TTS_RATE", DEFAULT_TTS_RATE)
        self._volume = config_data.get("TTS_VOLUME", DEFAULT_TTS_VOLUME)
        # 始终使用指定的中文模型
        self._model = "zh_CN-huayan-medium"
        self._sample_rate = config_data.get("TTS_SAMPLE_RATE", DEFAULT_TTS_SAMPLE_RATE)
        self._channels = config_data.get("TTS_CHANNELS", DEFAULT_TTS_CHANNELS)
        self._chunk_size = config_data.get("TTS_CHUNK_SIZE", DEFAULT_TTS_CHUNK_SIZE)
        self._buffer_size = config_data.get("TTS_BUFFER_SIZE", DEFAULT_TTS_BUFFER_SIZE)
        self._language = config_data.get("TTS_LANGUAGE", DEFAULT_TTS_LANGUAGE)
        self._voice = config_data.get("TTS_VOICE", DEFAULT_TTS_VOICE)
        self._pitch = config_data.get("TTS_PITCH", DEFAULT_TTS_PITCH)
        self._speed = config_data.get("TTS_SPEED", DEFAULT_TTS_SPEED)
        
        self.logger.debug(f"[Config] TTS配置: enabled={self._enabled}, engine={self._engine}, model={self._model}, sample_rate={self._sample_rate}")

    def _init_states(self):
        self.stateStore.set(KEY_TTS_ENABLED, self._enabled)
        self.stateStore.set(KEY_TTS_ENGINE, self._engine)
        self.stateStore.set(KEY_TTS_RATE, self._rate)
        self.stateStore.set(KEY_TTS_VOLUME, self._volume)
        self.stateStore.set(KEY_TTS_MODEL, self._model)
        self.stateStore.set(KEY_TTS_SAMPLE_RATE, self._sample_rate)
        self.stateStore.set(KEY_TTS_CHANNELS, self._channels)
        self.stateStore.set(KEY_TTS_CHUNK_SIZE, self._chunk_size)
        self.stateStore.set(KEY_TTS_BUFFER_SIZE, self._buffer_size)
        self.stateStore.set(KEY_TTS_LANGUAGE, self._language)
        self.stateStore.set(KEY_TTS_VOICE, self._voice)
        self.stateStore.set(KEY_TTS_PITCH, self._pitch)
        self.stateStore.set(KEY_TTS_SPEED, self._speed)
        self._set_state(STATE_TTS_IDLE, "初始化")

    def _reset_states(self):
        self.stateStore.set(KEY_TTS_ENABLED, False)
        self.stateStore.set(KEY_TTS_IS_SPEAKING, False)
        self._set_state(STATE_TTS_IDLE, "重置")

    def _set_state(self, new_state, reason):
        old_state = self._state
        self._state = new_state
        self.stateStore.set(KEY_TTS_STATE, new_state)
        self.eventBus.publish(TTSStateChangeEvent(old_state=old_state, new_state=new_state, reason=reason))
        self.logger.debug(f"TTS状态变更: {old_state} -> {new_state} (原因: {reason})")

    def _set_speaking(self, is_speaking):
        self._is_speaking = is_speaking
        self.stateStore.set(KEY_TTS_IS_SPEAKING, is_speaking)

    def _initialize_engine(self):
        try:
            self.logger.info(f"[Model] 初始化Piper TTS引擎 (模型: {self._model})")
            # Piper TTS不需要预初始化，直接使用即可
            self._tts_engine_instance = None  # 不需要存根，直接在使用时加载
            self.logger.info(f"Piper TTS引擎初始化完成")
        except Exception as e:
            self.logger.error(f"[Model] 初始化TTS引擎失败: {e}")
            raise

    def _cleanup_engine(self):
        with self._tts_engine_lock:
            if self._tts_engine_instance is not None:
                try:
                    # Piper TTS没有特殊的清理需求
                    self._tts_engine_instance = None
                    self.logger.info("Piper TTPiper TTS引擎资源已清理")
                except Exception as e:
                    self.logger.error(f"源失败: {e}")
                    # 强制设置为None，确保资源释放
                    self._tts_engine_instance = None

    def _synthesize_speech(self, text, **kwargs):
        with self._tts_engine_lock:
            if self._tts_engine_instance is None:
                self._initialize_engine()
            try:
                self.logger.info(f"[Process] Piper TTS合成语音: {text}")
                
                # 智能计算超时时间：根据文本长度动态调整
                text_length = len(text)
                estimated_time = text_length / 3 + 3.0
                self.logger.debug(f"{text_length} 汉字，预计播放时间: {estimated_time:.1f}秒")
                
                try:
                    # 通过ModelManager获取模型路径
                    model_manager = get_model_manager()
                    
                    # 尝试获取模型路径
                    model_path = None
                    config_path = None
                    
                    if model_manager and model_manager.is_registered("model_piper"):
                        model_path = model_manager.get_model_path("model_piper", self._model, ".onnx")
                        config_path = model_manager.get_model_path("model_piper", self._model, ".onnx.json")
                    
                    # 如果ModelManager不可用或模型未注册，使用默认路径
                    if model_path is None or config_path is None:
                        model_dir = Path(__file__).parent.parent.parent / "model" / "piper"
                        model_path = model_dir / f"{self._model}.onnx"
                        config_path = model_dir / f"{self._model}.onnx.json"
                    
                    # 检查模型文件是否存在
                    if not model_path.exists() or not config_path.exists():
                        self.logger.warning(f"[Model] Piper TTS模型文件不存在: {model_path} 或 {config_path}")
                        self.logger.info("[Model] 尝试自动下载模型...")
                        
                        # 尝试自动下载模型
                        try:
                            # 创建模型加载器并下载模型
                            model_loader = PiperModelLoader(model_path.parent)
                            _, success = model_loader.install(self._model)
                            
                            if success:
                                self.logger.info("[Model] 模型下载成功")
                                # 重新获取模型路径
                                model_path = model_path.parent / f"{self._model}.onnx"
                                config_path = model_path.parent / f"{self._model}.onnx.json"
                            else:
                                self.logger.error("模型自动下载失败")
                                return b""
                        except Exception as e:
                            self.logger.error(f"自动下载模型失败: {e}")
                            self.logger.error(f"[Model] 请手动将模型文件下载到 {model_dir} 目录下")
                            self.logger.error(f"模型名称: {self._model}.onnx 和 {self._model}.onnx.json")
                            return b""
                    
                    # 再次检查模型文件是否存在
                    if not model_path.exists() or not config_path.exists():
                        self.logger.error(f"Piper TTS模型文件不存在: {model_path} 或 {config_path}")
                        return b""
                    
                    # 初始化PiperVoice
                    self.logger.info(f"加载Piper TTS模型: {model_path}")
                    self.logger.info(f"模型文件存在: {model_path.exists()}, 配置文件存在: {config_path.exists()}")
                    voice = PiperVoice.load(model_path, config_path)
                    self.logger.info(f"[Model] Piper TTS模型加载完成，采样率: {voice.config.sample_rate} Hz")
                    
                    # 生成音频数据
                    audio_bytes_list = []
                    chunk_count = 0
                    self.logger.info(f"[Process] 开始合成语音，文本: {text}")
                    try:
                        for audio_chunk in voice.synthesize(text):
                            chunk_count += 1
                            # 获取int16字节数据
                            audio_bytes_list.append(audio_chunk.audio_int16_bytes)
                            if chunk_count % 10 == 0:
                                self.logger.debug(f"已处理 {chunk_count} 个音频块")
                    except Exception as e:
                        self.logger.error(f"[Process] 语音合成过程中发生错误: {e}")
                        raise
                    
                    self.logger.info(f"[Process] 语音合成完成，共 {chunk_count} 个音频块")
                    
                    # 合并所有音频字节
                    audio_bytes = b''.join(audio_bytes_list)
                    
                    # 转换为float32格式（范围[-1, 1]）
                    audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
                    audio_data = audio_int16.astype(np.float32) / 32768.0
                    
                    self.logger.info(f"[Audio] Piper TTS合成的音频数据大小: {len(audio_data)} samples")
                    self.logger.info(f"Piper TTS合成的音频采样率: {voice.config.sample_rate} Hz")
                    
                    # 转换为float32的bytes格式
                    audio_bytes = audio_data.tobytes()
                    
                    self.logger.info("Piper TTS语音合成完成")
                    return audio_bytes
                except ImportError as e:
                    self.logger.error(f"Piper模块导入失败: {e}")
                    self.logger.error("请运行 pip install piper-tts")
                    return b""
                except Exception as e:
                    self.logger.error(f"[Process] Piper TTS合成失败: {e}")
                    return b""
            except Exception as e:
                self.logger.exception(f"语音合成失败: {e}")
                return b""

    def _play_audio(self, audio_data):
        if not self._audio_output_channel:
            self.logger.error("[Audio] 音频输出通道不可用")
            return False
        try:
            self._audio_output_channel.publish(audio_data)
            self.logger.debug(f"已发布音频数据到输出通道，大小: {len(audio_data)} bytes")
            return True
        except Exception as e:
            self.logger.exception("播放音频失败")
            return False

    def _stop_speaking(self):
        if self._is_speaking and self._current_request_id:
            # 如果正在说话，发布结束说话事件
            self._set_speaking(False)
            self._set_state(STATE_TTS_IDLE, "说话结束")
            self.eventBus.publish(TTSSpeakEndEvent(
                text=self._current_text, 
                request_id=self._current_request_id, 
                success=True, 
                error=None
            ))
        self._current_request_id = None
        self._current_text = ""

    def speak(self, text, **kwargs):
        if not self._enabled or not self._running:
            self.logger.warning("[TTS] 模块未启用或未运行")
            return None
        request_id = str(uuid.uuid4())
        threading.Thread(target=self._speak_async, args=(request_id, text), kwargs=kwargs, daemon=True).start()
        return request_id
    
    def _speak_async(self, request_id, text, **kwargs):
        success = False
        error = None
        try:
            # 检查是否已关闭
            if self._shutdown_event.is_set():
                self.logger.warning("TTS模块已关闭，跳过说话请求")
                return
                
            self._current_request_id = request_id
            self._current_text = text
            self._set_state(STATE_TTS_SPEAKING, "开始说话")
            self._set_speaking(True)
            self.eventBus.publish(TTSSpeakStartEvent(text=text, request_id=request_id))
            
            # 检查是否已关闭
            if self._shutdown_event.is_set():
                self.logger.warning("TTS模块已关闭，取消说话请求")
                return
                
            self.logger.info("[Process] 开始生成音频数据...")
            # 生成音频数据并播放
            audio_data = self._synthesize_speech(text, **kwargs)
            self.logger.info(f"[Process] 音频数据生成完成，大小: {len(audio_data) if audio_data else 0} bytes")
            
            # 检查是否已关闭
            if self._shutdown_event.is_set():
                self.logger.warning("[TTS] 模块已关闭，取消音频播放")
                return
                
            if audio_data:
                self.logger.info("开始播放音频...")
                self._play_audio(audio_data)
                self.logger.info("[Audio] 音频播放完成")
                success = True
            else:
                self.logger.warning("[Audio] 音频数据为空，跳过播放")
                error = "音频数据为空"
        except Exception as e:
            self.logger.exception(f"异步说话失败: {text}")
            error = str(e)
            self._set_state(STATE_TTS_ERROR, f"错误: {error}")
        finally:
            # 确保状态正确更新，无论成功失败
            self._set_speaking(False)
            self._set_state(STATE_TTS_IDLE, "说话结束")
            # 确保事件被发布
            self.eventBus.publish(TTSSpeakEndEvent(text=self._current_text, request_id=self._current_request_id, success=success, error=error))
            self._current_request_id = None
            self._current_text = ""
    
    def _on_system_stopping(self, event):
        self.logger.info(f"[Event] 收到系统停止事件: {event.reason}")
        self.shutdown()
    
    def _on_tts_request(self, event):
        self.logger.debug(f"[Event] 收到TTS请求: {event.text}")
        text = event.text
        rate = event.rate
        volume = event.volume
        self.speak(text, rate=rate, volume=volume)
    
    def _on_engine_config(self, event):
        self.logger.debug("[Event] 收到引擎配置变更请求")
        config_changed = False
        # 忽略引擎变更请求，始终使用Piper TTS
        if event.rate is not None and event.rate != self._rate:
            self._rate = event.rate
            self.stateStore.set(KEY_TTS_RATE, self._rate)
            config_changed = True
        if event.volume is not None and event.volume != self._volume:
            self._volume = event.volume
            self.stateStore.set(KEY_TTS_VOLUME, self._volume)
            config_changed = True
        # 忽略模型变更请求，始终使用指定模型

# 注册初始化器
from core.init import register_initializer

def initialize(event_bus, state_store, data_buffer):
    channels = data_buffer.get("system.channels", {})
    tts_module = TextToSpeechController(event_bus, state_store, data_buffer, channels)
    data_buffer.put("text_to_speech_instance", tts_module)
    logger = Logger.get_logger("text_to_speech")
    logger.info("TTS模块初始化器已注册")

# 注册初始化函数
register_initializer(name="text_to_speech", callback=initialize, order=100)

__all__ = [
    'TextToSpeechController',
    'TTSRequestEvent',
    'TTSStateChangeEvent',
    'TTSSpeakStartEvent',
    'TTSSpeakEndEvent',
    'TTSEngineConfigEvent',
    'KEY_TTS_ENABLED',
    'KEY_TTS_ENGINE',
    'KEY_TTS_RATE',
    'KEY_TTS_VOLUME',
    'KEY_TTS_MODEL',
    'KEY_TTS_STATE',
    'KEY_TTS_IS_SPEAKING',
    'KEY_TTS_SAMPLE_RATE',
    'KEY_TTS_CHANNELS',
    'KEY_TTS_CHUNK_SIZE',
    'KEY_TTS_BUFFER_SIZE',
    'KEY_TTS_LANGUAGE',
    'KEY_TTS_VOICE',
    'KEY_TTS_PITCH',
    'KEY_TTS_SPEED',
    'STATE_TTS_IDLE',
    'STATE_TTS_SPEAKING',
    'STATE_TTS_ERROR',
    'initialize',
]