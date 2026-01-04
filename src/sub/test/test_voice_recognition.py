'''
:brief VoiceRecognition 模块实时音频识别测试

测试内容：
1. 模块初始化
2. 开始实时录音
3. 持续识别语音（默认 10 秒）
4. 停止录音
5. 显示识别结果

:author xwj
:date 2026/01/04
'''
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel
from sub.VoiceRecognition import VoiceRecognition


class TestEventBus(EventBus):
    '''
    :brief 测试用事件总线，记录所有事件
    '''
    def __init__(self):
        super().__init__()
        self.events_log = []
    
    def publish(self, event):
        self.events_log.append({
            'type': event.__class__.__name__,
            'data': event.__dict__,
            'time': time.time()
        })
        print(f"[Event] {event.__class__.__name__}")
        if hasattr(event, 'text'):
            print(f"  → 识别结果: {event.text}")
        super().publish(event)


class TestStateStore(StateStore):
    '''
    :brief 测试用状态存储
    '''
    def __init__(self):
        super().__init__()
        self.data = {}
    
    def set(self, key, value):
        self.data[key] = value
    
    def get(self, key, default=None):
        return self.data.get(key, default)


class TestDataBuffer(DataBuffer):
    '''
    :brief 测试用数据缓冲区
    '''
    def __init__(self):
        super().__init__()
    
    def put(self, key, value):
        pass
    
    def get(self, key, default=None):
        return default


class TestStreamChannel(StreamChannel):
    '''
    :brief 测试用流通道
    '''
    def __init__(self):
        super().__init__(name="test_stream", maxsize=10)
    
    def publish(self, data):
        super().publish(data)
    
    def subscribe(self, callback):
        pass


def print_header(text):
    '''打印标题'''
    print("\n" + "=" * 60)
    print(text)
    print("=" * 60)


def print_section(text):
    '''打印小节标题'''
    print(f"\n{text}")
    print("-" * 60)


def test_realtime_recognition(duration=10):
    '''
    :brief 测试实时语音识别
    
    :param duration: 测试持续时间（秒）
    '''
    print_header("VoiceRecognition 实时音频识别测试")
    
    print(f"\n测试配置:")
    print(f"  - 测试时长: {duration} 秒")
    print(f"  - 模型: base")
    print(f"  - 语言: zh (中文)")
    print(f"  - 设备: cpu")
    
    print_section("步骤 1: 初始化模块")
    
    eventBus = TestEventBus()
    stateStore = TestStateStore()
    dataBuffer = TestDataBuffer()
    streamChannel = TestStreamChannel()
    
    vr = VoiceRecognition(eventBus, stateStore, dataBuffer, streamChannel)
    
    try:
        vr.initialize(
            model_name="base",
            model_size="base",
            device="cpu",
            language="zh",
            sample_rate=16000,
            channels=1,
            transcription_interval=3.0,
            audio_enhancement_enabled=True,
            vad_enabled=True
        )
        print("✓ 模块初始化成功")
        
        from sub.VoiceRecognition.states import (
            KEY_VR_MODEL_LOADED,
            KEY_VR_MODEL_NAME,
            KEY_VR_MODEL_SIZE,
            KEY_VR_DEVICE,
            KEY_VR_LANGUAGE,
        )
        
        print(f"\n模块状态:")
        print(f"  - 模型已加载: {stateStore.get(KEY_VR_MODEL_LOADED)}")
        print(f"  - 模型名称: {stateStore.get(KEY_VR_MODEL_NAME)}")
        print(f"  - 模型大小: {stateStore.get(KEY_VR_MODEL_SIZE)}")
        print(f"  - 运行设备: {stateStore.get(KEY_VR_DEVICE)}")
        print(f"  - 识别语言: {stateStore.get(KEY_VR_LANGUAGE)}")
        
    except Exception as e:
        print(f"✗ 模块初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 2: 开始实时录音")
    print(f"\n请开始说话，系统将识别您的语音...")
    print(f"测试将持续 {duration} 秒\n")
    
    try:
        success = vr.start_recording()
        if not success:
            print("✗ 启动录音失败")
            return False
        print("✓ 录音已启动")
        
    except Exception as e:
        print(f"✗ 启动录音失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 3: 持续识别")
    print(f"\n正在录音中... (剩余时间: {duration} 秒)")
    
    try:
        for i in range(duration, 0, -1):
            print(f"\r  倒计时: {i:2d} 秒  ", end='', flush=True)
            time.sleep(1)
        
        print("\n")
        
    except KeyboardInterrupt:
        print("\n\n用户中断测试")
    
    print_section("步骤 4: 停止录音")
    
    try:
        vr.stop_recording()
        print("✓ 录音已停止")
        
    except Exception as e:
        print(f"✗ 停止录音失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("步骤 5: 显示识别结果")
    
    from sub.VoiceRecognition.states import (
        KEY_VR_LAST_RESULT,
        KEY_VR_RECOGNITION_COUNT,
        KEY_VR_ERROR_COUNT,
        KEY_VR_LAST_ERROR,
    )
    
    print(f"\n识别统计:")
    print(f"  - 识别次数: {stateStore.get(KEY_VR_RECOGNITION_COUNT, 0)}")
    print(f"  - 错误次数: {stateStore.get(KEY_VR_ERROR_COUNT, 0)}")
    
    last_result = stateStore.get(KEY_VR_LAST_RESULT, "")
    if last_result:
        print(f"\n最后识别结果:")
        print(f"  \"{last_result}\"")
    else:
        print(f"\n未识别到语音")
    
    last_error = stateStore.get(KEY_VR_LAST_ERROR, "")
    if last_error:
        print(f"\n最后错误:")
        print(f"  {last_error}")
    
    print_section("事件日志")
    
    recognition_events = [e for e in eventBus.events_log 
                      if e['type'] == 'VoiceRecognitionResultEvent']
    
    if recognition_events:
        print(f"\n识别事件 ({len(recognition_events)} 个):")
        for i, event in enumerate(recognition_events, 1):
            text = event['data'].get('text', '')
            lang = event['data'].get('language', '')
            print(f"  {i}. [{lang}] {text}")
    else:
        print(f"\n没有识别到语音事件")
    
    print_section("步骤 6: 关闭模块")
    
    try:
        vr.shutdown()
        print("✓ 模块已关闭")
        
    except Exception as e:
        print(f"✗ 关闭模块失败: {e}")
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
    
    parser = argparse.ArgumentParser(description='VoiceRecognition 实时音频识别测试')
    parser.add_argument(
        '-d', '--duration',
        type=int,
        default=10,
        help='测试持续时间（秒），默认 10 秒'
    )
    
    args = parser.parse_args()
    
    try:
        success = test_realtime_recognition(duration=args.duration)
        return 0 if success else 1
        
    except Exception as e:
        print(f"\n测试过程中发生异常: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
