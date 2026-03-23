'''
:brief 文字转语音模块

:desc
    提供语音合成功能，支持多引擎切换（Piper 离线 / Aliyun 在线）
    通过 config/text_to_speech.json 的 engine 字段选择引擎，采用事件驱动架构

:author xwj
:date 2026/01/09
:version 1.3.0
:history
    1.3.0 - 2026/03/23
        :brief 修复音频截断：等待播放完成后再发送 stop 事件
        :details publish() 是非阻塞的，之前立即发送 stop 导致 MainController 丢弃队列中剩余音频
    1.2.0 - 2026/03/20
        :brief 修复音频输出通道错误
        :details 在 initialize() 中从 MainController 获取正确的 audio_output StreamChannel,
                 而非使用构造时默认传入的 audio_input 通道
    1.1.0 - 2026/03/18
        :brief 引擎模式重构
        :details 抽象 TTSEngine 基类，支持 piper / aliyun 引擎动态切换
    1.0.0 - 2026/01/09
        :brief 初始版本
        :details 实现基本的TTS功能，支持Piper TTS引擎
'''
from __future__ import annotations
import logging
import threading
from typing import TYPE_CHECKING, Optional
import uuid

from config import CONFIG_PATH
CONFIG_FILE = CONFIG_PATH / "text_to_speech.json"

# 核心组件
from core import EventBus, StateStore, DataBuffer, StreamChannel
from core.pub.event import SystemStoppingEvent
from core.pub.event.hardware import AudioOutputStreamControlEvent
from core.init.submod import SubModule

# 日志系统
from sub.logger import Logger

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

# TTS 引擎
from .engines import TTSEngine, PiperTTSEngine, AliyunTTSEngine

# 引擎名称 → 类 映射
_ENGINE_MAP: dict[str, type[TTSEngine]] = {
    "piper": PiperTTSEngine,
    "aliyun": AliyunTTSEngine,
}

if TYPE_CHECKING:
    pass

class TextToSpeechController(SubModule):
    '''文字转语音控制器'''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "TextToSpeechController"
        self.logger = Logger.get_logger(self.module_name)

        self._enabled = DEFAULT_TTS_ENABLED
        self._engine = DEFAULT_TTS_ENGINE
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
        self._tts_engine_instance: Optional[TTSEngine] = None
        self._tts_engine_lock = threading.Lock()
        self._speak_thread = None
        self._shutdown_event = threading.Event()
        self._interrupt_event = threading.Event()

        self._audio_output_channel = streamChannel

    def initialize(self, **kwargs):
        try:
            # 获取正确的音频输出通道（构造时传入的是 audio_input 通道）
            if self._main_controller:
                audio_out_channel = self._main_controller.get_channel("audio_output")
                if audio_out_channel:
                    self._audio_output_channel = audio_out_channel
                    self.logger.info("[Audio] 已获取 audio_output StreamChannel")
                else:
                    self.logger.warning("[Audio] audio_output StreamChannel 不可用，音频播放将无法工作")

            self._load_config()
            self._initialize_engine()
            self._init_states()
            self.subscribe_events()
            self._initialized = True
            self.logger.info(f"TTS模块初始化完成 (引擎: {self._engine}, 模型: {self._model})")
            return True
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6001")
            self._initialized = False
            self.logger.error("[Init] TTS 模块初始化失败，将以降级模式运行")
            return False

    def shutdown(self):
        if not self._initialized:
            return
        try:
            # 先发送停止/中断信号，确保 speak 线程能检查并退出
            self._shutdown_event.set()
            self._interrupt_event.set()
            self.stop()
            # 等待正在运行的 speak 线程结束
            if self._speak_thread is not None and self._speak_thread.is_alive():
                self._speak_thread.join(timeout=5.0)
                if self._speak_thread.is_alive():
                    self.logger.error("[Shutdown] speak 线程未能在超时内退出，强制继续清理")
            self._speak_thread = None
            self.unsubscribe_events()
            self._cleanup_engine()
            self._reset_states()
            self._initialized = False
            self.logger.info("TTS模块已关闭")
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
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
            self.handle_error(e, fatal=False, error_code="E6002")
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
            self.handle_error(e, fatal=False, error_code="E6002")
            return False

    def _load_config(self):
        '''
        :brief 加载配置参数
        :desc 优先使用 ConfigManager，回退到直接读取 JSON 文件
        '''
        import json
        
        default_config = {
            "TTS_ENABLED": DEFAULT_TTS_ENABLED,
            "TTS_RATE": DEFAULT_TTS_RATE,
            "TTS_VOLUME": DEFAULT_TTS_VOLUME,
            "TTS_SAMPLE_RATE": DEFAULT_TTS_SAMPLE_RATE,
            "TTS_CHANNELS": DEFAULT_TTS_CHANNELS,
            "TTS_CHUNK_SIZE": DEFAULT_TTS_CHUNK_SIZE,
            "TTS_BUFFER_SIZE": DEFAULT_TTS_BUFFER_SIZE,
            "TTS_LANGUAGE": DEFAULT_TTS_LANGUAGE,
            "TTS_VOICE": DEFAULT_TTS_VOICE,
            "TTS_PITCH": DEFAULT_TTS_PITCH,
            "TTS_SPEED": DEFAULT_TTS_SPEED,
        }
        
        config_data = default_config.copy()
        
        # 尝试使用 ConfigManager
        try:
            config_mgr = self.get_config_manager()
            if config_mgr and config_mgr._config_path:
                loaded = config_mgr.load_with_defaults("text_to_speech", default_config)
                config_data.update(loaded)
                self.logger.debug("使用 ConfigManager 加载 TTS 配置")
        except Exception as e:
            self.logger.debug(f"ConfigManager 不可用: {e}")
            # 回退：直接读取配置文件
            if CONFIG_FILE.exists():
                try:
                    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                        file_config = json.load(f)
                        config_data.update(file_config)
                    self.logger.info(f"从 {CONFIG_FILE} 加载 TTS 配置")
                except Exception as e2:
                    self.logger.warning(f"加载配置文件失败: {e2}，使用默认值")
        
        # 从配置设置参数
        self._enabled = config_data.get("enabled", DEFAULT_TTS_ENABLED)
        self._engine = config_data.get("engine", DEFAULT_TTS_ENGINE)
        self._rate = config_data.get("rate", DEFAULT_TTS_RATE)
        self._volume = config_data.get("volume", DEFAULT_TTS_VOLUME)
        self._model = config_data.get("model", DEFAULT_TTS_MODEL)
        self._sample_rate = config_data.get("sample_rate", DEFAULT_TTS_SAMPLE_RATE)
        self._channels = config_data.get("channels", DEFAULT_TTS_CHANNELS)
        self._chunk_size = config_data.get("chunk_size", DEFAULT_TTS_CHUNK_SIZE)
        self._buffer_size = config_data.get("buffer_size", DEFAULT_TTS_BUFFER_SIZE)
        self._language = config_data.get("language", DEFAULT_TTS_LANGUAGE)
        self._voice = config_data.get("voice", DEFAULT_TTS_VOICE)
        self._pitch = config_data.get("pitch", DEFAULT_TTS_PITCH)
        self._speed = config_data.get("speed", DEFAULT_TTS_SPEED)
        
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

    def _create_engine(self, engine_name: str) -> Optional[TTSEngine]:
        '''
        :brief 根据引擎名称创建 TTSEngine 实例
        :param engine_name: 引擎名称（piper / aliyun）
        :return TTSEngine 实例，不支持的引擎返回 None
        '''
        engine_cls = _ENGINE_MAP.get(engine_name)
        if engine_cls is None:
            self.logger.error(f"[Engine] 不支持的 TTS 引擎: '{engine_name}'，可选: {list(_ENGINE_MAP.keys())}")
            return None
        config_dict = {
            "TTS_MODEL": self._model,
            "model": self._model,
            "TTS_SAMPLE_RATE": self._sample_rate,
            "sample_rate": self._sample_rate,
        }
        return engine_cls(config_dict)

    def _initialize_engine(self):
        '''
        :brief 创建并初始化当前配置的 TTS 引擎
        '''
        try:
            self.logger.info(f"[Engine] 初始化 TTS 引擎: {self._engine}")
            engine = self._create_engine(self._engine)
            if engine is None:
                self.handle_error(
                    RuntimeError(f"无法创建 TTS 引擎: {self._engine}"),
                    fatal=False, error_code="E6001"
                )
                return

            if not engine.initialize():
                self.handle_error(
                    RuntimeError(f"TTS 引擎初始化失败: {self._engine}"),
                    fatal=False, error_code="E6001"
                )
                return

            self._tts_engine_instance = engine
            # 同步引擎实际采样率
            self._sample_rate = engine.sample_rate
            self.logger.info(f"[Engine] {engine.engine_name} 引擎初始化完成 (采样率: {self._sample_rate} Hz)")
        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")
            raise

    def _cleanup_engine(self):
        '''
        :brief 关闭并释放当前 TTS 引擎
        '''
        acquired = self._tts_engine_lock.acquire(timeout=3.0)
        if not acquired:
            self.logger.error("[Engine] 无法获取引擎锁（可能死锁），跳过引擎清理")
            return
        try:
            if self._tts_engine_instance is not None:
                try:
                    self._tts_engine_instance.shutdown()
                    self.logger.info(f"[Engine] {self._tts_engine_instance.engine_name} 引擎资源已清理")
                except Exception as e:
                    self.logger.error(f"[Engine] 引擎清理失败: {e}")
                finally:
                    self._tts_engine_instance = None
        finally:
            self._tts_engine_lock.release()

    def _synthesize_speech(self, text, **kwargs):
        with self._tts_engine_lock:
            if self._tts_engine_instance is None:
                self.logger.error("[Engine] TTS 引擎未初始化，尝试重新初始化")
                try:
                    self._initialize_engine()
                except Exception as e:
                    self.logger.error(f"[Engine] 重新初始化失败: {e}")
                    return b""
                if self._tts_engine_instance is None:
                    self.logger.warning("[Engine] TTS 引擎仍不可用，跳过本次合成")
                    return b""

            try:
                self.logger.info(f"[Process] 合成语音 ({self._engine}): {text}")

                text_length = len(text)
                estimated_time = text_length / 3 + 3.0
                self.logger.debug(f"{text_length} 汉字，预计播放时间: {estimated_time:.1f}秒")

                audio_bytes = self._tts_engine_instance.synthesize(text)

                if audio_bytes is None:
                    self.logger.error("[Process] 引擎合成返回空数据")
                    return b""

                self.logger.info(f"[Audio] 合成完成，数据大小: {len(audio_bytes)} bytes")
                return audio_bytes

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
        # 中断之前的播放
        if self._speak_thread and self._speak_thread.is_alive():
            self._interrupt_event.set()
            self._speak_thread.join(timeout=1.0)
        self._interrupt_event.clear()
        request_id = str(uuid.uuid4())
        self._speak_thread = threading.Thread(target=self._speak_async, args=(request_id, text), kwargs=kwargs, daemon=True)
        self._speak_thread.start()
        return request_id
    
    def _speak_async(self, request_id, text, **kwargs):
        success = False
        error = None
        try:
            # 检查是否已关闭或被中断
            if self._shutdown_event.is_set() or self._interrupt_event.is_set():
                self.logger.warning("TTS模块已关闭或被中断，跳过说话请求")
                return
                
            self._current_request_id = request_id
            self._current_text = text
            self._set_state(STATE_TTS_SPEAKING, "开始说话")
            self._set_speaking(True)
            self.eventBus.publish(TTSSpeakStartEvent(text=text, request_id=request_id))
            
            # 检查是否已关闭或被中断
            if self._shutdown_event.is_set() or self._interrupt_event.is_set():
                self.logger.warning("TTS模块已关闭或被中断，取消说话请求")
                return
                
            self.logger.info("[Process] 开始生成音频数据...")
            # 生成音频数据并播放
            audio_data = self._synthesize_speech(text, **kwargs)
            self.logger.info(f"[Process] 音频数据生成完成，大小: {len(audio_data) if audio_data else 0} bytes")
            
            # 检查是否已关闭或被中断
            if self._shutdown_event.is_set() or self._interrupt_event.is_set():
                self.logger.warning("[TTS] 模块已关闭或被中断，取消音频播放")
                return
                
            if audio_data:
                self.logger.info("开始播放音频...")
                self.eventBus.publish(AudioOutputStreamControlEvent(action="start"))
                self._play_audio(audio_data)
                
                # 等待音频播放完成：publish() 是非阻塞的，必须等待 ALSA 消费完数据
                frame_count = len(audio_data) // (self._channels * 2)  # int16 = 2 bytes/frame
                playback_time = frame_count / self._sample_rate
                wait_time = playback_time + 0.3  # 额外 300ms 安全余量
                self.logger.debug(f"[Audio] 等待播放完成: {playback_time:.2f}s + 0.3s 余量")
                self._shutdown_event.wait(timeout=wait_time)
                
                self.eventBus.publish(AudioOutputStreamControlEvent(action="stop"))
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

        # 引擎切换
        if event.engine is not None and event.engine != self._engine:
            new_engine = event.engine
            if new_engine not in _ENGINE_MAP:
                self.logger.warning(f"[Event] 不支持的引擎: '{new_engine}'，忽略")
            else:
                self.logger.info(f"[Event] 切换 TTS 引擎: {self._engine} → {new_engine}")
                self._cleanup_engine()
                self._engine = new_engine
                self.stateStore.set(KEY_TTS_ENGINE, self._engine)
                try:
                    self._initialize_engine()
                    config_changed = True
                except Exception as e:
                    self.logger.error(f"[Event] 切换引擎失败: {e}")
                    self._set_state(STATE_TTS_ERROR, f"引擎切换失败: {e}")

        if event.rate is not None and event.rate != self._rate:
            self._rate = event.rate
            self.stateStore.set(KEY_TTS_RATE, self._rate)
            config_changed = True
        if event.volume is not None and event.volume != self._volume:
            self._volume = event.volume
            self.stateStore.set(KEY_TTS_VOLUME, self._volume)
            config_changed = True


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
]
