
from typing import *
import time
import logging
from pathlib import Path

# 导入事件和状态
from .events import WakeupWordDetectedEvent, WakeupWordConfigEvent
from .states import (
    KEY_WAKEUP_WORD_ENABLED,
    KEY_WAKEUP_WORD_LIST,
    KEY_WAKEUP_WORD_SENSITIVITY,
    KEY_WAKEUP_WORD_LAST_DETECTED,
    KEY_WAKEUP_WORD_LAST_TIME
)

logger = logging.getLogger(__name__)

class WakeupWord:
    '''
    :brief 唤醒词检测模块
    :desc
        负责检测音频流中的唤醒词，基于core模块的事件驱动架构设计。
        支持动态配置、音频流订阅和唤醒词检测结果发布。
    
    :attention
        架构约束：
            1. 仅订阅并处理audio_input流通道的数据
            2. 检测到唤醒词时发布WakeupWordDetectedEvent事件
            3. 大数据对象（如音频数据）通过DataBuffer存储和管理
            4. 状态变更通过StateStore持久化
    '''
    
    def __init__(self, event_bus, state_store, data_buffer, stream_channel):
        '''
        :brief 唤醒词模块构造函数
        
        :args
            event_bus: 事件总线实例，用于发布和订阅事件
            state_store: 状态存储实例，用于管理模块状态
            data_buffer: 数据缓冲区实例，用于存储音频数据
            stream_channel: 音频输入流通道实例
        '''
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.audio_stream_channel = stream_channel
        
        # 初始化参数
        self.enabled = True
        self.wakeup_words = []
        self.sensitivity = 0.5
        self.running = False
        
        # 音频流订阅状态
        self.audio_subscribed = False
    
    def initialize(self, wakeup_words: List[str] = None, sensitivity: float = 0.5, enabled: bool = True):
        '''
        :brief 初始化唤醒词检测模块
        
        :param wakeup_words: 唤醒词列表，默认为空列表
        :param sensitivity: 检测灵敏度 (0.0 - 1.0)，默认0.5
        :param enabled: 是否启用唤醒词检测，默认True
        '''
        # 设置默认唤醒词
        if wakeup_words is None:
            wakeup_words = ["小车小车"]
        
        # 验证参数
        self.wakeup_words = [word.strip() for word in wakeup_words if word.strip()]
        self.sensitivity = max(0.0, min(1.0, sensitivity))
        self.enabled = enabled
        
        # 初始化状态
        self.state_store.set(KEY_WAKEUP_WORD_ENABLED, self.enabled)
        self.state_store.set(KEY_WAKEUP_WORD_LIST, self.wakeup_words)
        self.state_store.set(KEY_WAKEUP_WORD_SENSITIVITY, self.sensitivity)
        self.state_store.set(KEY_WAKEUP_WORD_LAST_DETECTED, "")
        self.state_store.set(KEY_WAKEUP_WORD_LAST_TIME, 0.0)
        
        # 订阅配置事件
        self.event_bus.subscribe(WakeupWordConfigEvent, self._on_config_change)
        
        # 订阅音频流
        if self.enabled:
            self._subscribe_audio_stream()
        
        logger.info(
            f"WakeupWord module initialized. Words: {self.wakeup_words}, "
            f"Sensitivity: {self.sensitivity}, Enabled: {self.enabled}"
        )
    
    def _subscribe_audio_stream(self):
        '''
        :brief 订阅音频流
        '''
        if self.audio_subscribed:
            return
        
        self.audio_stream_channel.subscribe(self._on_audio_data)
        self.audio_subscribed = True
        logger.info("WakeupWord: Subscribed to audio input stream")
    
    def _unsubscribe_audio_stream(self):
        '''
        :brief 取消订阅音频流
        '''
        if not self.audio_subscribed:
            return
        
        self.audio_stream_channel.unsubscribe(self._on_audio_data)
        self.audio_subscribed = False
        logger.info("WakeupWord: Unsubscribed from audio input stream")
    
    def _on_audio_data(self, data):
        '''
        :brief 处理音频数据流
        
        :param data: 音频数据字节流
        '''
        if not self.enabled:
            return
        
        try:
            # 调用唤醒词检测方法
            self.detect_wakeup_word(data)
        except Exception as e:
            logger.error(f"WakeupWord: Error processing audio data: {e}")
    
    def detect_wakeup_word(self, audio_data: bytes, audio_text: str = None) -> bool:
        '''
        :brief 检测音频数据中是否包含唤醒词
        
        :args
            audio_data: 音频数据字节流
            audio_text: 可选的音频文本转录结果
        
        :returns
            bool: 是否检测到唤醒词
        
        :desc
            支持两种检测模式：
            1. 基于文本的检测（如果提供audio_text）
            2. 基于音频能量的初步检测（可扩展为更复杂的音频分析）
        '''
        if not self.enabled or not self.wakeup_words:
            return False
        
        try:
            # 如果有文本转录结果，直接检测文本（不需要音频数据）
            if audio_text:
                detected_word = self._detect_word_in_text(audio_text)
                if detected_word:
                    self._on_wakeup_word_detected(detected_word, 0.9, audio_data)
                    return True
            
            # 基于音频数据的检测（需要实际音频数据）
            if not audio_data:
                return False
            
            # 这里可以添加更复杂的语音识别逻辑
            # 例如：使用MFCC特征提取 + 机器学习模型进行唤醒词检测
            
            return False
            
        except (ValueError, TypeError) as e:
            logger.error(f"WakeupWord: Error in wakeup word detection: {e}")
            return False
    
    def _detect_word_in_text(self, text: str) -> str:
        '''
        :brief 在文本中检测唤醒词
        
        :param text: 要检测的文本
        :return: 检测到的唤醒词，如果没有检测到则返回空字符串
        '''
        if not text or not self.wakeup_words:
            return ""
        
        text_lower = text.lower()
        for word in self.wakeup_words:
            if word.lower() in text_lower:
                return word
        
        return ""
    
    def _on_wakeup_word_detected(self, wakeup_word: str, confidence: float, audio_data: bytes):
        '''
        :brief 处理唤醒词检测事件
        
        :param wakeup_word: 检测到的唤醒词
        :param confidence: 检测置信度
        :param audio_data: 检测到唤醒词的音频数据
        '''
        # 更新状态
        self.state_store.set(KEY_WAKEUP_WORD_LAST_DETECTED, wakeup_word)
        self.state_store.set(KEY_WAKEUP_WORD_LAST_TIME, time.time())
        
        # 存储音频数据到DataBuffer（如果有）
        audio_data_id = None
        if audio_data:
            try:
                metadata = {
                    "source": "wakeup_word",
                    "timestamp": time.time(),
                    "wakeup_word": wakeup_word,
                    "confidence": confidence
                }
                audio_data_id = self.data_buffer.put(audio_data, metadata)
            except Exception as e:
                logger.error(f"WakeupWord: Failed to store audio data: {e}")
        
        # 发布唤醒词检测事件，只传递数据ID而不是原始数据
        event = WakeupWordDetectedEvent(
            source="wakeup_word",
            wakeup_word=wakeup_word,
            confidence=confidence,
            audio_data_id=audio_data_id
        )
        self.event_bus.publish(event)
        
        logger.info(f"Wakeup word detected: {wakeup_word} (confidence: {confidence:.2f})")
    
    def _on_config_change(self, event: WakeupWordConfigEvent):
        '''
        :brief 处理唤醒词配置变更事件
        
        :param event: 配置更新事件
        '''
        # 更新配置
        if event.wakeup_words is not None:
            self.wakeup_words = [word.strip() for word in event.wakeup_words if word.strip()]
            self.state_store.set(KEY_WAKEUP_WORD_LIST, self.wakeup_words)
        
        if 0.0 <= event.sensitivity <= 1.0:
            self.sensitivity = event.sensitivity
            self.state_store.set(KEY_WAKEUP_WORD_SENSITIVITY, self.sensitivity)
        
        if hasattr(event, 'enabled'):
            # 如果启用状态改变，订阅或取消订阅音频流
            if event.enabled != self.enabled:
                self.enabled = event.enabled
                self.state_store.set(KEY_WAKEUP_WORD_ENABLED, self.enabled)
                
                if self.enabled:
                    self._subscribe_audio_stream()
                else:
                    self._unsubscribe_audio_stream()
        
        logger.info(
            f"Wakeup word config updated: words={self.wakeup_words}, "
            f"sensitivity={self.sensitivity}, enabled={self.enabled}"
        )
    
    def get_status(self) -> Dict[str, Any]:
        '''
        :brief 获取当前唤醒词模块状态
        
        :return: 包含当前状态的字典
        '''
        return {
            "enabled": self.enabled,
            "wakeup_words": self.wakeup_words,
            "sensitivity": self.sensitivity,
            "running": self.running,
            "last_detected": self.state_store.get(KEY_WAKEUP_WORD_LAST_DETECTED, ""),
            "last_time": self.state_store.get(KEY_WAKEUP_WORD_LAST_TIME, 0.0)
        }
    
    def shutdown(self):
        '''
        :brief 关闭唤醒词模块
        '''
        self._unsubscribe_audio_stream()
        logger.info("WakeupWord module shutdown completed")