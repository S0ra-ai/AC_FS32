"""
TTS语音播报服务 - 简化版
"""
import logging
import subprocess
import threading

logger = logging.getLogger(__name__)

class TTSService:
    """TTS语音播报服务"""
    
    def __init__(self):
        self.enabled = False
        self._check_espeak()
    
    def _check_espeak(self):
        """检查是否安装了espeak"""
        try:
            subprocess.run(['espeak', '--version'], 
                         capture_output=True, timeout=2)
            self.enabled = True
            logger.info("eSpeak TTS可用")
        except:
            logger.warning("eSpeak未安装，使用日志代替语音播报")
    
    def speak(self, text: str):
        """播报文本"""
        if not text:
            return
        
        if self.enabled:
            def _speak():
                try:
                    subprocess.run(['espeak', '-z', '-v', 'zh', text], 
                                 timeout=5)
                except Exception as e:
                    logger.error(f"TTS播报失败: {e}")
            
            threading.Thread(target=_speak, daemon=True).start()
        else:
            logger.info(f"[TTS] {text}")

# 创建全局实例
tts_service = TTSService()
