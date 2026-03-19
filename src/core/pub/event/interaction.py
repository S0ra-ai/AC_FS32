'''
:brief 交互公共事件
:desc 定义通用语音确认机制的事件类，任何子模块都可通过发布
      VoiceConfirmRequestEvent 请求语音确认，InteractionManager
      处理后发布 VoiceConfirmResponseEvent 返回结果。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本，通用语音确认事件
'''
from dataclasses import dataclass, field
from core.EventBus import Event


@dataclass
class VoiceConfirmRequestEvent(Event):
    '''
    :brief 语音确认请求事件
    :desc 任何子模块可发布此事件请求用户语音确认（是/否）。
          InteractionManager 收到后进入 CONFIRMING 状态，
          播报 prompt → ASR 监听 → 关键词匹配 → 发布 VoiceConfirmResponseEvent。
    :param prompt: TTS 播报的提示语
    :param confirmation_id: 唯一标识符，用于匹配请求和响应
    :param timeout: 等待用户回答的超时时间（秒）
    '''
    prompt: str = ""
    confirmation_id: str = ""
    timeout: float = 10.0


@dataclass
class VoiceConfirmResponseEvent(Event):
    '''
    :brief 语音确认响应事件
    :desc InteractionManager 处理确认请求后发布此事件。
          请求方通过 confirmation_id 匹配自己的请求。
    :param confirmation_id: 与请求对应的唯一标识符
    :param confirmed: 用户是否确认（True=肯定, False=否定）
    :param response_text: 用户的原始语音文本
    :param timed_out: 是否因超时而结束（超时时 confirmed=False）
    '''
    confirmation_id: str = ""
    confirmed: bool = False
    response_text: str = ""
    timed_out: bool = False


__all__ = [
    'VoiceConfirmRequestEvent',
    'VoiceConfirmResponseEvent',
]
