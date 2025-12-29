#!/usr/bin/env python3
"""
测试唤醒词功能
"""
import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.append(str(project_root))
sys.path.append(str(project_root / 'src'))

# 导入核心模块和唤醒词模块
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel
from sub.wakeup_word import WakeupWord
from sub.wakeup_word.events import WakeupWordDetectedEvent, WakeupWordConfigEvent

# 测试事件处理函数
def on_wakeup_word_detected(event):
    print(f"检测到唤醒词: {event.wakeup_word}, 置信度: {event.confidence}")

# 初始化核心组件
event_bus = EventBus()
state_store = StateStore()
data_buffer = DataBuffer()
stream_channel = StreamChannel(name="test_channel")

# 初始化唤醒词模块
wakeup_word = WakeupWord(event_bus, state_store, data_buffer, stream_channel)
wakeup_word.initialize()

# 订阅唤醒词检测事件
event_bus.subscribe(WakeupWordDetectedEvent, on_wakeup_word_detected)

# 测试1: 检查默认唤醒词
print("\n=== 测试1: 默认唤醒词设置 ===")
status = wakeup_word.get_status()
print(f"当前唤醒词: {status['wakeup_words']}")

# 测试2: 检测文本中的唤醒词
print("\n=== 测试2: 文本唤醒词检测 ===")
# 测试包含唤醒词的文本
test_text1 = "小车小车，你好吗？"
result1 = wakeup_word.detect_wakeup_word(b"", test_text1)
print(f"测试文本1 '{test_text1}' 检测结果: {'成功' if result1 else '失败'}")

# 测试不包含唤醒词的文本
test_text2 = "你好，机器人！"
result2 = wakeup_word.detect_wakeup_word(b"", test_text2)
print(f"测试文本2 '{test_text2}' 检测结果: {'成功' if result2 else '失败'}")

# 测试3: 配置事件测试
print("\n=== 测试3: 配置事件测试 ===")
new_words = ["小车小车", "机器人"]
config_event = WakeupWordConfigEvent(wakeup_words=new_words, sensitivity=0.7)
event_bus.publish(config_event)

# 检查配置是否更新
status = wakeup_word.get_status()
print(f"更新后唤醒词: {status['wakeup_words']}")
print(f"更新后灵敏度: {status['sensitivity']}")

# 测试4: 配置更新后的检测
test_text3 = "机器人，唤醒！"
result3 = wakeup_word.detect_wakeup_word(b"", test_text3)
print(f"配置更新后测试文本3 '{test_text3}' 检测结果: {'成功' if result3 else '失败'}")

# 关闭模块
wakeup_word.shutdown()

print("\n=== 所有测试完成 ===")
