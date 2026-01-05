'''
:brief VoiceRecognition 模块实时音频识别测试
:description
    演示如何通过 MainController 控制语音识别模块。
    此脚本模拟主控制器调用流程，测试语音识别功能。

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
from pathlib import Path

# 将 src 目录添加到 sys.path
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from main import MainController
from sub.VoiceRecognition import VoiceRecognition
from sub.VoiceRecognition.events import (
    VoiceRecognitionControlEvent,
    VoiceRecognitionResultEvent,
    MicrophoneStartedEvent,
    MicrophoneStoppedEvent,
    ModelLoadedEvent,
)

class VoiceRecognitionViewer:
    '''
    :brief 语音识别结果查看器
    '''
    def __init__(self, event_bus):
        self.event_bus = event_bus
        self.result_queue = queue.Queue()
        self.running = True
        
        self.event_bus.subscribe(VoiceRecognitionResultEvent, self._on_result)
        self.event_bus.subscribe(MicrophoneStartedEvent, self._on_microphone_started)
        self.event_bus.subscribe(MicrophoneStoppedEvent, self._on_microphone_stopped)
        self.event_bus.subscribe(ModelLoadedEvent, self._on_model_loaded)
        
        print("[VoiceRecognitionViewer] Subscribed to voice recognition events.")
    
    def _on_result(self, event: VoiceRecognitionResultEvent):
        '''
        :brief 处理识别结果事件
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
        '''
        print(f"[VoiceRecognitionViewer] Microphone started (rate={event.sample_rate}, channels={event.channels})")
    
    def _on_microphone_stopped(self, event: MicrophoneStoppedEvent):
        '''
        :brief 处理麦克风停止事件
        '''
        print(f"[VoiceRecognitionViewer] Microphone stopped (reason={event.reason})")
    
    def _on_model_loaded(self, event: ModelLoadedEvent):
        '''
        :brief 处理模型加载事件
        '''
        print(f"[VoiceRecognitionViewer] Model loaded: {event.model_name} ({event.model_size}) in {event.load_time:.2f}s")
    
    def run_display(self, duration=10):
        '''
        :brief 运行显示循环
        
        :param duration: 测试持续时间（秒）
        '''
        print(f"[VoiceRecognitionViewer] Starting display loop. Duration: {duration}s")
        print(f"[VoiceRecognitionViewer] Please speak now...")
        
        results = []
        start_time = time.time()
        
        while self.running and (time.time() - start_time) < duration:
            try:
                event = self.result_queue.get(timeout=0.1)
                text = event.text
                language = event.language
                confidence = event.confidence
                
                print(f"[Recognition] [{language}] {text}")
                results.append({
                    'text': text,
                    'language': language,
                    'confidence': confidence,
                    'time': time.time()
                })
            except queue.Empty:
                continue
            except Exception as e:
                print(f"[VoiceRecognitionViewer] Error: {e}")
        
        print(f"[VoiceRecognitionViewer] Display loop ended.")
        return results


def print_header(text):
    '''
    :brief 打印标题
    '''
    print("\n" + "=" * 60)
    print(text)
    print("=" * 60)


def print_section(text):
    '''
    :brief 打印小节标题
    '''
    print(f"\n{text}")
    print("-" * 60)


def test_voice_recognition(duration=10):
    '''
    :brief 测试语音识别功能
    
    :param duration: 测试持续时间（秒）
    '''
    print_header("VoiceRecognition 主控制器流程测试")
    
    print(f"\n测试配置:")
    print(f"  - 测试时长: {duration} 秒")
    print(f"  - 模型: base")
    print(f"  - 语言: zh (中文)")
    print(f"  - 设备: cpu")
    
    print_section("步骤 1: 初始化主控制器")
    
    try:
        print(">>> Initializing MainController...")
        controller = MainController()
        print("✓ 主控制器初始化成功")
        
    except Exception as e:
        print(f"✗ 主控制器初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 1.5: 初始化语音识别模块")
    
    try:
        print(">>> Initializing VoiceRecognition module...")
        voice_recognition = VoiceRecognition(
            controller.event_bus,
            controller.state_store,
            controller.data_buffer,
            controller.channels.get("audio_input")
        )
        voice_recognition.initialize(
            model_name="base",
            model_size="base",
            device="cpu",
            language="zh",
            sample_rate=16000,
            channels=1,
            transcription_interval=3.0,
            audio_enhancement_enabled=False,
            vad_enabled=False
        )
        print("✓ 语音识别模块初始化成功")
        
    except Exception as e:
        print(f"✗ 语音识别模块初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 2: 初始化语音识别查看器")
    
    try:
        viewer = VoiceRecognitionViewer(controller.event_bus)
        print("✓ 语音识别查看器初始化成功")
        
    except Exception as e:
        print(f"✗ 语音识别查看器初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 3: 发送启动语音识别指令")
    
    try:
        print(">>> Requesting Voice Recognition Start...")
        controller.event_bus.publish(VoiceRecognitionControlEvent(
            action="start",
            model_name="base",
            model_size="base",
            device="cpu",
            language="zh",
            sample_rate=16000,
            channels=1,
            transcription_interval=3.0,
            audio_enhancement_enabled=True,
            vad_enabled=True
        ))
        print("✓ 启动指令已发送")
        
    except Exception as e:
        print(f"✗ 发送启动指令失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 4: 运行识别测试")
    
    try:
        results = viewer.run_display(duration=duration)
        print(f"✓ 识别测试完成，共识别 {len(results)} 次")
        
    except KeyboardInterrupt:
        print("\n用户中断测试")
        results = []
    except Exception as e:
        print(f"✗ 识别测试失败: {e}")
        import traceback
        traceback.print_exc()
        results = []
    
    print_section("步骤 5: 发送停止语音识别指令")
    
    try:
        print(">>> Requesting Voice Recognition Stop...")
        controller.event_bus.publish(VoiceRecognitionControlEvent(action="stop"))
        print("✓ 停止指令已发送")
        time.sleep(1)
        
    except Exception as e:
        print(f"✗ 发送停止指令失败: {e}")
        import traceback
        traceback.print_exc()
    
    print_section("步骤 6: 显示识别结果")
    
    if results:
        print(f"\n识别结果 ({len(results)} 条):")
        for i, result in enumerate(results, 1):
            text = result['text']
            language = result['language']
            confidence = result['confidence']
            print(f"  {i}. [{language}] {text} (confidence: {confidence:.2f})")
    else:
        print(f"\n未识别到语音")
    
    print_section("步骤 7: 清理资源")
    
    try:
        print(">>> Stopping system...")
        viewer.running = False
        voice_recognition.shutdown()
        print("✓ 系统已停止")
        
    except Exception as e:
        print(f"✗ 停止系统失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_header("测试完成")
    
    return True


def main():
    '''
    :brief 主函数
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
        print(f"\n测试过程中发生异常: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
