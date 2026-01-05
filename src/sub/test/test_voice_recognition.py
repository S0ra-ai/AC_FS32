'''
:brief VoiceRecognition 模块实时音频识别测试
:desc 演示如何通过 MainController 控制语音识别模块，测试语音识别功能
:author xwj
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 按照主控制器流程重写测试脚本
'''
import sys
import time
import queue
import threading
import json
from pathlib import Path

# 将 src 目录添加到 sys.path
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from sub.logger import Logger
from main import MainController
from sub.voiceRecognition import VoiceRecognition
from sub.voiceRecognition.events import (
    VoiceRecognitionControlEvent,
    VoiceRecognitionResultEvent,
    MicrophoneStartedEvent,
    MicrophoneStoppedEvent,
    ModelLoadedEvent,
)
from config import CONFIG_PATH

# 获取 logger 实例
logger = Logger.get_logger("TestVoiceRecognition")


def load_config():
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
        "wake_word": "",
        "wake_word_threshold": 0.5,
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


class VoiceRecognitionViewer:
    '''
    :brief 语音识别结果查看器
    :desc 订阅语音识别相关事件，收集并显示识别结果
    '''
    def __init__(self, event_bus):
        '''
        :brief 构造函数
        :param event_bus: 事件总线实例
        '''
        self.event_bus = event_bus
        self.result_queue = queue.Queue()
        self.running = True
        
        self.event_bus.subscribe(VoiceRecognitionResultEvent, self._on_result)
        self.event_bus.subscribe(MicrophoneStartedEvent, self._on_microphone_started)
        self.event_bus.subscribe(MicrophoneStoppedEvent, self._on_microphone_stopped)
        self.event_bus.subscribe(ModelLoadedEvent, self._on_model_loaded)
        
        logger.info("[VoiceRecognitionViewer] Subscribed to voice recognition events.")
    
    def _on_result(self, event: VoiceRecognitionResultEvent):
        '''
        :brief 处理识别结果事件
        :param event: 识别结果事件
        '''
        if not self.running:
            return
        
        try:
            if self.result_queue.full():
                self.result_queue.get_nowait()
            self.result_queue.put_nowait(event)
        except:
            pass
    
    def _on_microphone_started(self, event: MicrophoneStartedEvent):
        '''
        :brief 处理麦克风启动事件
        :param event: 麦克风启动事件
        '''
        logger.info(f"[VoiceRecognitionViewer] Microphone started (rate={event.sample_rate}, channels={event.channels})")
    
    def _on_microphone_stopped(self, event: MicrophoneStoppedEvent):
        '''
        :brief 处理麦克风停止事件
        :param event: 麦克风停止事件
        '''
        logger.info(f"[VoiceRecognitionViewer] Microphone stopped (reason={event.reason})")
    
    def _on_model_loaded(self, event: ModelLoadedEvent):
        '''
        :brief 处理模型加载事件
        :param event: 模型加载事件
        '''
        logger.info(f"[VoiceRecognitionViewer] Model loaded: {event.model_name} ({event.model_size}) in {event.load_time:.2f}s")
    
    def run_display(self, duration=10):
        '''
        :brief 运行显示循环
        :param duration: 测试持续时间（秒）
        :return: 识别结果列表
        '''
        logger.info(f"[VoiceRecognitionViewer] Starting display loop. Duration: {duration}s")
        logger.info(f"[VoiceRecognitionViewer] Please speak now...")
        
        results = []
        start_time = time.time()
        
        while self.running and (time.time() - start_time) < duration:
            try:
                event = self.result_queue.get(timeout=0.1)
                text = event.text
                language = event.language
                confidence = event.confidence
                
                logger.info(f"[Recognition] [{language}] {text}")
                results.append({
                    'text': text,
                    'language': language,
                    'confidence': confidence,
                    'time': time.time()
                })
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"[VoiceRecognitionViewer] Error: {e}")
        
        logger.info(f"[VoiceRecognitionViewer] Display loop ended.")
        return results


def print_header(text):
    '''
    :brief 打印标题
    :param text: 标题文本
    '''
    logger.info("\n" + "=" * 60)
    logger.info(text)
    logger.info("=" * 60)


def print_section(text):
    '''
    :brief 打印小节标题
    :param text: 小节标题文本
    '''
    logger.info(f"\n{text}")
    logger.info("-" * 60)


def test_voice_recognition(duration=10):
    '''
    :brief 测试语音识别功能
    :desc 初始化主控制器和语音识别模块，进行实时语音识别测试
    :param duration: 测试持续时间（秒）
    :return: 是否测试成功
    '''
    print_header("VoiceRecognition 主控制器流程测试")
    
    config = load_config()
    
    logger.info(f"\n测试配置:")
    logger.info(f"  - 测试时长: {duration} 秒")
    logger.info(f"  - 模型: {config.get('model_name', 'base')}")
    logger.info(f"  - 语言: {config.get('language', 'zh')} (中文)")
    logger.info(f"  - 设备: {config.get('device', 'cpu')}")
    
    print_section("步骤 1: 初始化主控制器")
    
    try:
        logger.info(">>> Initializing MainController...")
        controller = MainController()
        logger.info("✓ 主控制器初始化成功")
        
    except Exception as e:
        logger.error(f"✗ 主控制器初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 1.5: 初始化语音识别模块")
    
    try:
        logger.info(">>> Initializing VoiceRecognition module...")
        audio_channel = controller.channels.get("audio_input")
        if audio_channel is None:
            raise RuntimeError("Audio input channel not available")
        
        voice_recognition = VoiceRecognition(
            controller.event_bus,
            controller.state_store,
            controller.data_buffer,
            audio_channel
        )
        voice_recognition.initialize()
        logger.info("✓ 语音识别模块初始化成功")
        
    except Exception as e:
        logger.error(f"✗ 语音识别模块初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 2: 初始化语音识别查看器")
    
    try:
        viewer = VoiceRecognitionViewer(controller.event_bus)
        logger.info("✓ 语音识别查看器初始化成功")
        
    except Exception as e:
        logger.error(f"✗ 语音识别查看器初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 3: 发送启动语音识别指令")
    
    try:
        logger.info(">>> Requesting Voice Recognition Start...")
        controller.event_bus.publish(VoiceRecognitionControlEvent(
            action="start",
            model_name=config.get("model_name", "base"),
            model_size=config.get("model_size", "base"),
            device=config.get("device", "cpu"),
            language=config.get("language", "zh"),
            sample_rate=config.get("sample_rate", 16000),
            channels=config.get("channels", 1),
            transcription_interval=config.get("transcription_interval", 3.0),
            audio_enhancement_enabled=config.get("audio_enhancement_enabled", True),
            vad_enabled=config.get("vad_enabled", True)
        ))
        logger.info("✓ 启动指令已发送")
        
    except Exception as e:
        logger.error(f"✗ 发送启动指令失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 4: 运行识别测试")
    
    try:
        results = viewer.run_display(duration=duration)
        logger.info(f"✓ 识别测试完成，共识别 {len(results)} 次")
        
    except KeyboardInterrupt:
        logger.warning("\n用户中断测试")
        results = []
    except Exception as e:
        logger.error(f"✗ 识别测试失败: {e}")
        import traceback
        traceback.print_exc()
        results = []
    
    print_section("步骤 5: 发送停止语音识别指令")
    
    try:
        logger.info(">>> Requesting Voice Recognition Stop...")
        controller.event_bus.publish(VoiceRecognitionControlEvent(action="stop"))
        logger.info("✓ 停止指令已发送")
        time.sleep(1)
        
    except Exception as e:
        logger.error(f"✗ 发送停止指令失败: {e}")
        import traceback
        traceback.print_exc()
    
    print_section("步骤 6: 显示识别结果")
    
    if results:
        logger.info(f"\n识别结果 ({len(results)} 条):")
        for i, result in enumerate(results, 1):
            text = result['text']
            language = result['language']
            confidence = result['confidence']
            logger.info(f"  {i}. [{language}] {text} (confidence: {confidence:.2f})")
    else:
        logger.info(f"\n未识别到语音")
    
    print_section("步骤 7: 清理资源")
    
    try:
        logger.info(">>> Stopping system...")
        viewer.running = False
        voice_recognition.shutdown()
        logger.info("✓ 系统已停止")
        
    except Exception as e:
        logger.error(f"✗ 停止系统失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_header("测试完成")
    
    return True


def main():
    '''
    :brief 主函数
    :desc 解析命令行参数并执行测试
    :return: 退出码（0表示成功，1表示失败）
    '''
    import argparse
    
    parser = argparse.ArgumentParser(description='VoiceRecognition 主控制器流程测试')
    parser.add_argument(
        '-d', '--duration',
        type=int,
        default=10,
        help='测试持续时间（秒），默认 10 秒'
    )
    
    args = parser.parse_args()
    
    try:
        success = test_voice_recognition(duration=args.duration)
        return 0 if success else 1
        
    except Exception as e:
        logger.error(f"\n测试过程中发生异常: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
