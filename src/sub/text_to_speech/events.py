'''
:brief TTS模块事件定义

:desc
    定义了TTS模块的所有事件，用于模块间通信

:author xwj
:date 2026/01/09
:version 1.0.0
:history
    1.0.0 - 2026/01/09
        :brief 初始版本
        :details 定义TTS模块的事件类
'''
from dataclasses import dataclass
from core.EventBus import Event

@dataclass
class TTSRequestEvent(Event):
    '''  
    :brief TTS语音合成请求事件
    :desc 用于请求TTS模块进行语音合成
    :param text: 要合成的文本
    :param engine: TTS引擎名称，None表示使用当前引擎 
    :param rate: 语速，None表示使用当前语速
    :param volume: 音量，None表示使用当前音量
    :param model: 模型名称，None表示使用当前模型
    :param priority: 请求优先级，数字越大优先级越高
    '''
    text: str = "" 
    engine: str = None 
    rate: float = None 
    volume: float = None 
    model: str = None 
    priority: int = 0 

@dataclass
class TTSStateChangeEvent(Event):
    '''
    :brief TTS状态变化事件
    :desc 当TTS模块状态发生变化时发布
    :param old_state: 旧状态
    :param new_state: 新状态
    :param reason: 状态变化原因
    '''
    old_state: str = "" 
    new_state: str = "" 
    reason: str = "" 

@dataclass
class TTSSpeakStartEvent(Event):
    '''
    :brief TTS开始说话事件
    :desc 当TTS模块开始说话时发布
    :param text: 正在合成的文本
    :param request_id: 请求ID
    '''
    text: str = "" 
    request_id: str = None 

@dataclass
class TTSSpeakEndEvent(Event):
    '''
    :brief TTS结束说话事件
    :desc 当TTS模块结束说话时发布
    :param text: 合成的文本
    :param request_id: 请求ID
    :param success: 是否成功
    :param error: 错误信息，成功时为None
    '''
    text: str = "" 
    request_id: str = None 
    success: bool = True 
    error: str = None 

@dataclass
class TTSEngineConfigEvent(Event):
    '''
    :brief TTS引擎配置变更事件
    :desc 用于更新TTS引擎的配置
    :param engine: 引擎名称，None表示不改变
    :param rate: 语速，None表示不改变
    :param volume: 音量，None表示不改变
    :param model: 模型名称，None表示不改变
    '''
    engine: str = None 
    rate: float = None 
    volume: float = None 
    model: str = None 

__all__ = [
    'TTSRequestEvent',
    'TTSStateChangeEvent',
    'TTSSpeakStartEvent',
    'TTSSpeakEndEvent',
    'TTSEngineConfigEvent',
]
