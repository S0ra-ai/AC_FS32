'''
:brief 模拟主控的示例脚本
'''

## 前缀
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.parent))
import core
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel

from sub.logger import Logger

eventBus = EventBus()
stateStore = StateStore()
dataBuffer = DataBuffer()
streamChannel_mainVideo = StreamChannel('main:video')
streamChannel_mainSound = StreamChannel('main:sound')

Logger(eventBus, stateStore, dataBuffer, streamChannel_mainVideo).initialize()

## 后面写点你想写的东西吧


