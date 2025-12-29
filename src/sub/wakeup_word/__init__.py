'''
:brief 唤醒词检测模块

:author s0ra

:date 2025/12/28
:version 0.1.0
:history
    0.1.0 - 2025/12/28
        :brief First Commit
'''
from typing import *
import time
import audioop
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
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        '''
        :brief 唤醒词模块构造函数
        
        :param eventBus: 事件总线实例
        :param stateStore: 状态存储实例
        :param dataBuffer: 数据缓冲区实例
        :param streamChannel: 流通道实例
        '''
        self.eventBus = eventBus
        self.stateStore = stateStore
        self.dataBuffer = dataBuffer
        self.streamChannel = streamChannel
        
        # 初始化参数
        self.enabled = True
        self.wakeup_words = []
        self.sensitivity = 0.5
        self.detection_thread = None
        self.running = False
    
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
        self.stateStore.set(KEY_WAKEUP_WORD_ENABLED, self.enabled)
        self.stateStore.set(KEY_WAKEUP_WORD_LIST, self.wakeup_words)
        self.stateStore.set(KEY_WAKEUP_WORD_SENSITIVITY, self.sensitivity)
        self.stateStore.set(KEY_WAKEUP_WORD_LAST_DETECTED, "")
        self.stateStore.set(KEY_WAKEUP_WORD_LAST_TIME, 0.0)
        
        # 订阅配置事件
        self.eventBus.subscribe(WakeupWordConfigEvent, self._on_config_change)
        
        # 启动检测线程
        if self.enabled:
            self._start_detection()
        
        logger.info(f"WakeupWord module initialized. Words: {self.wakeup_words}, Sensitivity: {self.sensitivity}, Enabled: {self.enabled}")
    
    def _start_detection(self):
        '''
        :brief 启动唤醒词检测线程
        '''
        if self.running:
            return
        
        self.running = True
        # 注意：这里使用简单的模拟检测，实际项目中应该使用真正的音频输入和语音识别
        # 例如：使用pyaudio录制音频，然后使用speech_recognition或自定义模型进行检测
        logger.info("WakeupWord detection started")
    
    def _stop_detection(self):
        '''
        :brief 停止唤醒词检测线程
        '''
        self.running = False
        if self.detection_thread and self.detection_thread.is_alive():
            self.detection_thread.join(timeout=1.0)
        logger.info("WakeupWord detection stopped")
    
    def detect_wakeup_word(self, audio_data: bytes, audio_text: str = None) -> bool:
        '''
        :brief 检测音频数据中是否包含唤醒词
        
        :param audio_data: 音频数据字节流
        :param audio_text: 可选的音频文本转录结果
        :return: 是否检测到唤醒词
        '''
        if not self.enabled or not self.wakeup_words:
            return False
        
        try:
            # 模拟音频分析：检查音频能量（简单的唤醒词检测前处理）
            audio_energy = audioop.rms(audio_data, 2) if audio_data else 0
            
            # 如果有文本转录结果，直接检测文本
            if audio_text:
                detected_word = self._detect_word_in_text(audio_text)
                if detected_word:
                    self._on_wakeup_word_detected(detected_word, 0.9, audio_data)
                    return True
            
            # 这里可以添加更复杂的语音识别逻辑
            # 例如：使用MFCC特征提取 + 机器学习模型进行唤醒词检测
            
            return False
            
        except Exception as e:
            logger.error(f"Error in wakeup word detection: {e}")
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
        self.stateStore.set(KEY_WAKEUP_WORD_LAST_DETECTED, wakeup_word)
        self.stateStore.set(KEY_WAKEUP_WORD_LAST_TIME, time.time())
        
        # 发布唤醒词检测事件
        event = WakeupWordDetectedEvent(
            source="wakeup_word",
            wakeup_word=wakeup_word,
            confidence=confidence,
            audio_data=audio_data
        )
        self.eventBus.publish(event)
        
        logger.info(f"Wakeup word detected: {wakeup_word} (confidence: {confidence:.2f})")
    
    def _on_config_change(self, event: WakeupWordConfigEvent):
        '''
        :brief 处理唤醒词配置变更事件
        
        :param event: 配置更新事件
        '''
        # 更新配置
        if event.wakeup_words is not None:
            self.wakeup_words = [word.strip() for word in event.wakeup_words if word.strip()]
            self.stateStore.set(KEY_WAKEUP_WORD_LIST, self.wakeup_words)
        
        if 0.0 <= event.sensitivity <= 1.0:
            self.sensitivity = event.sensitivity
            self.stateStore.set(KEY_WAKEUP_WORD_SENSITIVITY, self.sensitivity)
        
        if hasattr(event, 'enabled'):
            # 如果启用状态改变，启动或停止检测
            if event.enabled != self.enabled:
                self.enabled = event.enabled
                self.stateStore.set(KEY_WAKEUP_WORD_ENABLED, self.enabled)
                
                if self.enabled:
                    self._start_detection()
                else:
                    self._stop_detection()
        
        logger.info(f"Wakeup word config updated: words={self.wakeup_words}, sensitivity={self.sensitivity}, enabled={self.enabled}")
    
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
            "last_detected": self.stateStore.get(KEY_WAKEUP_WORD_LAST_DETECTED, ""),
            "last_time": self.stateStore.get(KEY_WAKEUP_WORD_LAST_TIME, 0.0)
        }
    
    def shutdown(self):
        '''
        :brief 关闭唤醒词模块
        '''
        self._stop_detection()
        logger.info("WakeupWord module shutdown completed")