'''
:brief 交互管理器状态键定义
:desc 定义交互管理器使用的所有状态键、状态值枚举和默认值
:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from typing import Literal


'''
交互状态机当前状态
:type str
:values IDLE | AWAKENED | LISTENING | PROCESSING | RESPONDING | CONFIRMING
'''
KEY_INTERACTION_STATE = "interaction.state"

'''
多轮对话是否激活
:type bool
:values True - 多轮对话进行中 | False - 单轮/空闲
'''
KEY_INTERACTION_MULTI_TURN_ACTIVE = "interaction.multi_turn_active"

'''
最后一次用户语音识别文本
:type str
:values 识别到的文本字符串
'''
KEY_INTERACTION_LAST_USER_TEXT = "interaction.last_user_text"

'''
当前确认请求 ID
:type str
:values 确认请求的唯一标识符，空字符串表示无活跃确认
'''
KEY_INTERACTION_CONFIRM_ID = "interaction.confirm_id"


# 状态值枚举
STATE_IDLE = "IDLE"
STATE_AWAKENED = "AWAKENED"
STATE_LISTENING = "LISTENING"
STATE_PROCESSING = "PROCESSING"
STATE_RESPONDING = "RESPONDING"
STATE_CONFIRMING = "CONFIRMING"

ALL_INTERACTION_STATES = [
    STATE_IDLE,
    STATE_AWAKENED,
    STATE_LISTENING,
    STATE_PROCESSING,
    STATE_RESPONDING,
    STATE_CONFIRMING,
]

InteractionState = Literal[
    "IDLE", "AWAKENED", "LISTENING", "PROCESSING", "RESPONDING", "CONFIRMING"
]
