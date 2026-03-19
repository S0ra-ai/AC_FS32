'''
:brief TTS模块状态键定义

:desc
    定义了TTS模块使用的所有状态键、默认值和常量

:author xwj
:date 2026/01/09
:version 1.0.0
:history
    1.0.0 - 2026/01/09
        :brief 初始版本
        :details 定义TTS模块的状态键和默认值
'''
from typing import Literal

# 默认配置常量
DEFAULT_TTS_ENABLED = True
DEFAULT_TTS_ENGINE = "piper"
DEFAULT_TTS_RATE = 1.0
DEFAULT_TTS_VOLUME = 0.8
DEFAULT_TTS_MODEL = "zh_CN-huayan-medium"
DEFAULT_TTS_SAMPLE_RATE = 22050
DEFAULT_TTS_CHANNELS = 1
DEFAULT_TTS_CHUNK_SIZE = 1024
DEFAULT_TTS_BUFFER_SIZE = 4096
DEFAULT_TTS_LANGUAGE = "zh-cn"
DEFAULT_TTS_VOICE = "zh-CN-HuayanNeural"
DEFAULT_TTS_PITCH = 0.0
DEFAULT_TTS_SPEED = 1.0

'''TTS模块启用状态
:type bool
:values True（启用），False（禁用）
'''  
KEY_TTS_ENABLED = "text_to_speech.enabled"

'''当前使用的TTS引擎
:type str
:values 引擎名称，如 "edge"（Edge TTS）
'''  
KEY_TTS_ENGINE = "text_to_speech.engine"

'''TTS语音速率
:type float
:values 语速值，如 1.0（正常）
'''  
KEY_TTS_RATE = "text_to_speech.rate"

'''TTS语音音量
:type float
:values 音量值，范围 0.0-1.0
'''  
KEY_TTS_VOLUME = "text_to_speech.volume"

'''当前使用的语音模型
:type str
:values 模型名称，如 "zh-cn-xiaoyi-medium"
'''  
KEY_TTS_MODEL = "text_to_speech.model"

'''TTS模块运行状态
:type str
:values IDLE（空闲），SPEAKING（说话中），ERROR（错误）
'''  
KEY_TTS_STATE = "text_to_speech.state"

'''TTS是否正在说话
:type bool
:values True（正在说话），False（未说话）
'''  
KEY_TTS_IS_SPEAKING = "text_to_speech.is_speaking"

'''默认音频采样率
:type int
:values 音频采样率，如 24000
'''  
KEY_TTS_SAMPLE_RATE = "text_to_speech.sample_rate"

'''音频通道数
:type int
:values 音频声道数，如 1（单声道），2（立体声）
'''  
KEY_TTS_CHANNELS = "text_to_speech.channels"

'''音频块大小
:type int
:values 音频块大小，如 1024
'''  
KEY_TTS_CHUNK_SIZE = "text_to_speech.chunk_size"

'''音频缓冲区大小
:type int
:values 音频缓冲区大小，如 4096
'''  
KEY_TTS_BUFFER_SIZE = "text_to_speech.buffer_size"

'''TTS语言
:type str
:values 语言代码，如 "zh-cn"（中文）
'''  
KEY_TTS_LANGUAGE = "text_to_speech.language"

'''TTS语音
:type str
:values 语音名称，如 "zh-CN-XiaoyiNeural"
'''  
KEY_TTS_VOICE = "text_to_speech.voice"

'''TTS音调
:type float
:values 音调值，范围 -1.0-1.0
'''  
KEY_TTS_PITCH = "text_to_speech.pitch"

'''TTS语速
:type float
:values 语速值，如 1.0（正常）
'''  
KEY_TTS_SPEED = "text_to_speech.speed"

# TTS运行状态常量
STATE_TTS_IDLE = "IDLE"
STATE_TTS_SPEAKING = "SPEAKING"
STATE_TTS_ERROR = "ERROR"

TTSState = Literal["IDLE", "SPEAKING", "ERROR"]



__all__ = [
    'KEY_TTS_ENABLED',
    'KEY_TTS_ENGINE',
    'KEY_TTS_RATE',
    'KEY_TTS_VOLUME',
    'KEY_TTS_MODEL',
    'KEY_TTS_STATE',
    'KEY_TTS_IS_SPEAKING',
    'KEY_TTS_SAMPLE_RATE',
    'KEY_TTS_CHANNELS',
    'KEY_TTS_CHUNK_SIZE',
    'KEY_TTS_BUFFER_SIZE',
    'KEY_TTS_LANGUAGE',
    'KEY_TTS_VOICE',
    'KEY_TTS_PITCH',
    'KEY_TTS_SPEED',
    'STATE_TTS_IDLE',
    'STATE_TTS_SPEAKING',
    'STATE_TTS_ERROR',
    'TTSState',
    'DEFAULT_TTS_ENABLED',
    'DEFAULT_TTS_ENGINE',
    'DEFAULT_TTS_RATE',
    'DEFAULT_TTS_VOLUME',
    'DEFAULT_TTS_MODEL',
    'DEFAULT_TTS_SAMPLE_RATE',
    'DEFAULT_TTS_CHANNELS',
    'DEFAULT_TTS_CHUNK_SIZE',
    'DEFAULT_TTS_BUFFER_SIZE',
    'DEFAULT_TTS_LANGUAGE',
    'DEFAULT_TTS_VOICE',
    'DEFAULT_TTS_PITCH',
    'DEFAULT_TTS_SPEED',
]
