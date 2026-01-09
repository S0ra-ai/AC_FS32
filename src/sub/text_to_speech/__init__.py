'''
:brief 文字转语音模块
:desc 提供基于Edge TTS的文字转语音功能，支持高质量语音合成、实时音频播放等
:author xwj
:date 2026/01/09
:version 1.0.0
'''
from __future__ import annotations
import logging
import threading
from typing import TYPE_CHECKING, Any, Optional
import uuid
import time

if TYPE_CHECKING:
    pass

# 导入核心组件
from core import EventBus, StateStore, DataBuffer, StreamChannel
from core.pub.event import SystemStoppingEvent

# 导入SubModule基类
from core.init.submod import SubModule

# 导入日志系统
from sub.logger import Logger

# 导入本模块定义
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

logger = logging.getLogger(__name__)

class TextToSpeechController(SubModule):
    '''文字转语音控制器'''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "TextToSpeechController"

        self._enabled = DEFAULT_TTS_ENABLED
        self._engine = "edge"  # 强制使用Edge TTS
        self._rate = DEFAULT_TTS_RATE
        self._volume = DEFAULT_TTS_VOLUME
        self._model = DEFAULT_TTS_MODEL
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

        self._audio_output_channel = streamChannel.get("audio_output")

    def initialize(self, **kwargs):
        try:
            self._load_config()
            self._initialize_engine()
            self._init_states()
            self.subscribe_events()
            self._initialized = True
            logger.info(f"TTS模块初始化完成 (引擎: {self._engine}, 模型: {self._model})")
            return True
        except Exception as e:
            self.handle_error(e, fatal=True)
            self._initialized = False
            logger.exception("TTS模块初始化失败")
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
            logger.info("TTS模块已关闭")
        except Exception as e:
            self.handle_error(e, fatal=False)
            logger.exception("TTS模块关闭异常")

    def restart(self, **kwargs):
        logger.info("正在重启TTS模块...")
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
            logger.warning("TTS模块未启用")
            return False
        if self._running:
            logger.warning("TTS模块已在运行")
            return True
        try:
            self._running = True
            self._set_state(STATE_TTS_IDLE, "模块启动")
            logger.info("TTS模块已启动")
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
            logger.info("TTS模块已停止")
            return True
        except Exception as e:
            self.handle_error(e, fatal=False)
            return False

    def _load_config(self):
        '''
        :brief 加载配置参数
        '''
        self._enabled = self.stateStore.get(KEY_TTS_ENABLED, DEFAULT_TTS_ENABLED)
        # 始终使用Edge TTS，忽略配置
        self._rate = self.stateStore.get(KEY_TTS_RATE, DEFAULT_TTS_RATE)
        self._volume = self.stateStore.get(KEY_TTS_VOLUME, DEFAULT_TTS_VOLUME)
        self._model = self.stateStore.get(KEY_TTS_MODEL, DEFAULT_TTS_MODEL)
        self._sample_rate = self.stateStore.get(KEY_TTS_SAMPLE_RATE, DEFAULT_TTS_SAMPLE_RATE)
        self._channels = self.stateStore.get(KEY_TTS_CHANNELS, DEFAULT_TTS_CHANNELS)
        self._chunk_size = self.stateStore.get(KEY_TTS_CHUNK_SIZE, DEFAULT_TTS_CHUNK_SIZE)
        self._buffer_size = self.stateStore.get(KEY_TTS_BUFFER_SIZE, DEFAULT_TTS_BUFFER_SIZE)
        self._language = self.stateStore.get(KEY_TTS_LANGUAGE, DEFAULT_TTS_LANGUAGE)
        self._voice = self.stateStore.get(KEY_TTS_VOICE, DEFAULT_TTS_VOICE)
        self._pitch = self.stateStore.get(KEY_TTS_PITCH, DEFAULT_TTS_PITCH)
        self._speed = self.stateStore.get(KEY_TTS_SPEED, DEFAULT_TTS_SPEED)
        
        logger.debug(f"TTS配置: enabled={self._enabled}, engine=edge, model={self._model}, sample_rate={self._sample_rate}")

    def _init_states(self):
        self.stateStore.set(KEY_TTS_ENABLED, self._enabled)
        self.stateStore.set(KEY_TTS_ENGINE, "edge")  # 始终使用Edge TTS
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
        logger.debug(f"TTS状态变更: {old_state} -> {new_state} (原因: {reason})")

    def _set_speaking(self, is_speaking):
        self._is_speaking = is_speaking
        self.stateStore.set(KEY_TTS_IS_SPEAKING, is_speaking)

    def _initialize_engine(self):
        with self._tts_engine_lock:
            try:
                logger.info("初始化Edge TTS引擎")
                # Edge TTS不需要预初始化，直接使用即可
                self._tts_engine_instance = "edge_tts_stub"
                logger.info(f"Edge TTS引擎初始化成功，语音: {self._voice}")
            except Exception as e:
                logger.error(f"初始化Edge TTS引擎失败: {e}")
                raise

    def _cleanup_engine(self):
        with self._tts_engine_lock:
            if self._tts_engine_instance is not None:
                try:
                    # Edge TTS没有特殊的清理需求
                    self._tts_engine_instance = None
                    logger.info("Edge TTS引擎资源已清理")
                except Exception as e:
                    logger.error(f"清理Edge TTS引擎资源失败: {e}")
                    # 强制设置为None，确保资源释放
                    self._tts_engine_instance = None

    def _synthesize_speech(self, text, **kwargs):
        with self._tts_engine_lock:
            if self._tts_engine_instance is None:
                self._initialize_engine()
            try:
                logger.info(f"Edge TTS合成语音: {text}")
                import asyncio
                import edge_tts
                
                # 智能计算超时时间：根据文本长度动态调整
                text_length = len(text)
                estimated_time = text_length / 3 + 8.0
                logger.debug(f"文本长度: {text_length} 汉字，预计播放时间: {estimated_time:.1f}秒")
                
                async def synthesize_and_play():
                    try:
                        # 创建Edge TTS声音对象
                        voice = self._voice if self._voice else "zh-CN-XiaoyiNeural"
                        communicate = edge_tts.Communicate(text, voice)
                        
                        # 生成音频数据
                        audio_data = b""
                        async for chunk in communicate.stream():
                            if chunk["type"] == "audio":
                                audio_data += chunk["data"]
                        
                        logger.info(f"Edge TTS合成的音频数据大小: {len(audio_data)} bytes")
                        return audio_data
                    except Exception as e:
                        logger.error(f"Edge TTS合成失败: {e}")
                        return b""
                
                # 运行异步函数
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                audio_data = loop.run_until_complete(synthesize_and_play())
                
                if audio_data:
                    logger.info("Edge TTS语音合成完成")
                    return audio_data
                else:
                    logger.error("Edge TTS语音合成失败")
                    return b""
            except Exception as e:
                logger.exception(f"语音合成失败: {e}")
                return b""

    def _play_audio(self, audio_data):
        if not self._audio_output_channel:
            logger.error("音频输出通道不可用")
            return False
        try:
            self._audio_output_channel.publish(audio_data)
            logger.debug(f"已发布音频数据到输出通道，大小: {len(audio_data)} bytes")
            return True
        except Exception as e:
            logger.exception("播放音频失败")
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
            logger.warning("TTS模块未启用或未运行")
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
                logger.warning("TTS模块已关闭，跳过说话请求")
                return
                
            self._current_request_id = request_id
            self._current_text = text
            self._set_state(STATE_TTS_SPEAKING, "开始说话")
            self._set_speaking(True)
            self.eventBus.publish(TTSSpeakStartEvent(text=text, request_id=request_id))
            
            # 检查是否已关闭
            if self._shutdown_event.is_set():
                logger.warning("TTS模块已关闭，取消说话请求")
                return
                
            # 生成音频数据并播放
            audio_data = self._synthesize_speech(text, **kwargs)
            
            # 检查是否已关闭
            if self._shutdown_event.is_set():
                logger.warning("TTS模块已关闭，取消音频播放")
                return
                
            if audio_data:
                self._play_audio(audio_data)
                success = True
        except Exception as e:
            logger.exception(f"异步说话失败: {text}")
            error = str(e)
            self._set_state(STATE_TTS_ERROR, f"错误: {error}")
        finally:
            # 确保状态正确更新，无论成功失败
            self._set_speaking(False)
            self._set_state(STATE_TTS_IDLE, "说话结束")
            # 确保事件被发布
            self.eventBus.publish(TTSSpeakEndEvent(text=text, request_id=request_id, success=success, error=error))
            self._current_request_id = None
            self._current_text = ""
    
    def _on_system_stopping(self, event):
        logger.info(f"收到系统停止事件: {event.reason}")
        self.shutdown()
    
    def _on_tts_request(self, event):
        logger.debug(f"收到TTS请求: {event.text}")
        text = event.text
        rate = event.rate
        volume = event.volume
        self.speak(text, rate=rate, volume=volume)
    
    def _on_engine_config(self, event):
        logger.debug(f"收到引擎配置变更请求")
        config_changed = False
        # 忽略引擎变更请求，始终使用Edge TTS
        if event.rate is not None and event.rate != self._rate:
            self._rate = event.rate
            self.stateStore.set(KEY_TTS_RATE, self._rate)
            config_changed = True
        if event.volume is not None and event.volume != self._volume:
            self._volume = event.volume
            self.stateStore.set(KEY_TTS_VOLUME, self._volume)
            config_changed = True
        if event.model and event.model != self._model:
            self._model = event.model
            self.stateStore.set(KEY_TTS_MODEL, self._model)
            config_changed = True

# 注册初始化器
from core.init import register_initializer

def initialize(event_bus, state_store, data_buffer):
    channels = data_buffer.get("system.channels", {})
    tts_module = TextToSpeechController(event_bus, state_store, data_buffer, channels)
    data_buffer.put("text_to_speech_instance", tts_module)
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