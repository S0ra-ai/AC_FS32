'''
:brief TTS模块测试脚本
:desc 提供TTS模块的自动测试和交互式测试功能

:author xwj
:date 2026/01/09
:version 1.0.0
:history
    1.0.0 - 2026/01/09
        :brief 初始版本
'''
import sys
import time
import logging
import signal
import io
import numpy as np
import sounddevice as sd
from pathlib import Path
from pydub import AudioSegment

# 添加项目根目录到sys.path，确保core模块可以被导入
current_file = Path(__file__)
src_dir = current_file.parent.parent.parent.absolute()
logging.info(f"添加到Python路径: {src_dir}")
sys.path.insert(0, str(src_dir))

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel
from sub.text_to_speech import (
    TextToSpeechController,
    TTSRequestEvent,
    TTSStateChangeEvent,
    TTSSpeakStartEvent,
    TTSSpeakEndEvent,
    KEY_TTS_STATE,
    STATE_TTS_IDLE,
    STATE_TTS_SPEAKING,
    STATE_TTS_ERROR,
)

class SimpleTTSTest:
    '''简单的TTS测试类'''
    
    def __init__(self):
        # 创建核心组件
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()
        
        # 创建音频输出通道
        self.audio_output_channel = StreamChannel("audio_output", maxsize=5)
        self.audio_output_channel.subscribe(self._on_audio_data)
        
        # 订阅TTS事件
        self.event_bus.subscribe(TTSSpeakStartEvent, self._on_speak_start)
        self.event_bus.subscribe(TTSSpeakEndEvent, self._on_speak_end)
        
        # TTS控制器实例
        self.tts_controller = None
        
        # 事件标志
        self.speaking = False
        self.audio_played = False
        
        # 初始化TTS
        self._initialize_tts()
    
    def _initialize_tts(self):
        '''初始化TTS模块'''
        try:
            logger.info("创建TTS控制器实例...")
            self.tts_controller = TextToSpeechController(
                self.event_bus,
                self.state_store,
                self.data_buffer,
                self.audio_output_channel
            )
            
            logger.info("初始化TTS模块...")
            if not self.tts_controller.initialize():
                logger.error("TTS模块初始化失败")
                return False
            
            logger.info("启动TTS模块...")
            if not self.tts_controller.start():
                logger.error("TTS模块启动失败")
                return False
            
            logger.info("TTS模块初始化完成")
            return True
        except Exception as e:
            logger.exception("初始化TTS模块失败")
            return False
    
    def _on_audio_data(self, audio_data):
        '''处理接收到的音频数据'''
        logger.info(f"接收到音频数据，大小: {len(audio_data)} bytes")
        
        try:
            # 播放音频数据
            logger.info("开始播放音频...")
            
            # Piper TTS生成的是原始PCM音频数据，直接转换为numpy数组播放
            # 将bytes转换为numpy数组（float32格式）
            audio_array = np.frombuffer(audio_data, dtype=np.float32)
            logger.info(f"音频数据转换完成，长度: {len(audio_array)}")
            
            # 检查音频数据是否有效
            if len(audio_array) == 0:
                logger.error("音频数据为空，无法播放")
                return
            
            # 播放音频（使用22050采样率，这是Piper TTS的默认采样率）
            sample_rate = 22050
            sd.play(audio_array, samplerate=sample_rate)
            # 等待播放完成
            sd.wait()
            logger.info("音频播放完成")
            self.audio_played = True
        except Exception as e:
            logger.exception(f"播放音频失败: {e}")
    
    def _on_speak_start(self, event):
        '''处理开始说话事件'''
        logger.info(f"开始说话: {event.text} (请求ID: {event.request_id})")
        self.speaking = True
    
    def _on_speak_end(self, event):
        '''处理结束说话事件'''
        logger.info(f"结束说话: {event.text} (请求ID: {event.request_id}, 成功: {event.success})")
        self.speaking = False
    
    def test_tts(self, text="你好，这是一个TTS测试"):
        '''测试TTS功能'''
        logger.info(f"=== 开始TTS测试: {text} ===")
        
        # 重置标志
        self.audio_played = False
        self.speaking = False
        
        # 发送说话请求
        request_id = self.tts_controller.speak(text)
        logger.info(f"发送说话请求，ID: {request_id}")
        
        # 等待说话结束和音频播放完成，最多等待15秒
        timeout = 15.0
        start_time = time.time()
        while time.time() - start_time < timeout:
            # 对于Edge TTS，需要等待音频播放完成
            if self.audio_played:
                break
            time.sleep(0.1)
        
        logger.info("=== TTS测试结束 ===")
        return self.audio_played
    
    def cleanup(self):
        '''清理资源'''
        if self.tts_controller:
            try:
                logger.info("停止TTS模块...")
                self.tts_controller.stop()
                logger.info("关闭TTS模块...")
                self.tts_controller.shutdown()
            except Exception as e:
                logger.exception("清理TTS资源失败")


def run_simple_test():
    '''运行简单测试'''
    logger.info("🔍 正在运行简单TTS测试...")
    tts_test = SimpleTTSTest()
    try:
        if tts_test._initialize_tts():
            success = tts_test.test_tts("你好，这是一个TTS测试")
            logger.info(f"✅ 测试通过！")
            return success
        else:
            logger.error("❌ 测试失败：TTS模块初始化失败")
            return False
    finally:
        tts_test.cleanup()


def run_interactive_test():
    '''运行交互式测试'''
    logger.info("\n🎤 交互式TTS测试工具")
    logger.info("====================================")
    logger.info("请输入要合成的文本，输入 'exit' 或 'quit' 退出")
    logger.info("====================================")
    
    # 创建测试实例
    tts_test = SimpleTTSTest()
    
    try:
        while True:
            try:
                # 获取用户输入
                user_input = input("\n请输入文本: ").strip()
                
                # 检查退出命令
                if user_input.lower() in ["exit", "quit", "退出", "q"]:
                    logger.info("👋 正在退出测试...")
                    break
                
                # 跳过空输入
                if not user_input:
                    continue
                
                # 测试说话
                tts_test.test_tts(user_input)
                
            except KeyboardInterrupt:
                logger.info("\n👋 收到中断信号，正在退出...")
                break
            except EOFError:
                logger.info("\n👋 收到EOF信号，正在退出...")
                break
    finally:
        # 清理资源
        tts_test.cleanup()
    
    logger.info("\n🎉 测试结束，感谢使用！")


def main():
    '''主函数'''
    
    # 直接运行交互式测试
    run_interactive_test()


if __name__ == "__main__":
    main()
