'''
:brief 唤醒词检测模块状态键定义
:desc 定义唤醒词检测系统的配置和运行状态，包括唤醒词设置、检测参数、运行状态等
'''
from typing import Literal


'''
唤醒词检测模块启用状态
:type bool
:values True - 唤醒词检测已启用 | False - 唤醒词检测已禁用
'''
KEY_WAKEUP_ENABLED = "wakeup.enabled"

'''
当前唤醒词内容
:type str
:values 唤醒词文本，如 "小车" 或 "小车小车"
'''
KEY_WAKEUP_WORD = "wakeup.word"

'''
唤醒词检测灵敏度
:type float
:values 正数，数值越高越灵敏
'''
KEY_WAKEUP_SENSITIVITY = "wakeup.sensitivity"

'''
音频采样率
:type int
:values 采样率值，如 16000 表示 16kHz
'''
KEY_WAKEUP_SAMPLE_RATE = "wakeup.sample_rate"

'''
音频通道数
:type int
:values 通道数量，如 1 表示单声道
'''
KEY_WAKEUP_CHANNELS = "wakeup.channels"

'''
音频块大小
:type int
:values 每次读取的音频数据块大小
'''
KEY_WAKEUP_CHUNK_SIZE = "wakeup.chunk_size"

'''
唤醒词检测运行状态
:type str
:values IDLE | LISTENING | DETECTED
'''
KEY_WAKEUP_STATE = "wakeup.state"

'''
唤醒词检测是否正在运行
:type bool
:values True - 正在运行 | False - 已停止
'''
KEY_WAKEUP_IS_RUNNING = "wakeup.is_running"

'''
VAD 能量阈值
:type float
:values 能量阈值，用于判断是否为语音
'''
KEY_WAKEUP_VAD_ENERGY_THRESHOLD = "wakeup.vad.energy_threshold"

'''
VAD 静音阈值
:type int
:values 连续静音帧数阈值
'''
KEY_WAKEUP_VAD_SILENCE_THRESHOLD = "wakeup.vad.silence_threshold"

'''
VAD 语音阈值
:type int
:values 连续语音帧数阈值
'''
KEY_WAKEUP_VAD_SPEECH_THRESHOLD = "wakeup.vad.speech_threshold"

'''
语音超时时间
:type float
:values 超时时间，单位：秒
'''
KEY_WAKEUP_SPEECH_TIMEOUT = "wakeup.speech_timeout"

'''
噪声估计所需帧数
:type int
:values 收集的噪声帧数量
'''
KEY_WAKEUP_NOISE_FRAMES_NEEDED = "wakeup.noise_frames_needed"

'''
最小音节数
:type int
:values 唤醒词最小音节数
'''
KEY_WAKEUP_MIN_SYLLABLES = "wakeup.min_syllables"

'''
最大音节数
:type int
:values 唤醒词最大音节数
'''
KEY_WAKEUP_MAX_SYLLABLES = "wakeup.max_syllables"

'''
唤醒词最小持续时间
:type float
:values 最小持续时间，单位：秒
'''
KEY_WAKEUP_MIN_DURATION = "wakeup.min_duration"

'''
唤醒词最大持续时间
:type float
:values 最大持续时间，单位：秒
'''
KEY_WAKEUP_MAX_DURATION = "wakeup.max_duration"

'''
最小能量阈值
:type float
:values 音频最小能量阈值
'''
KEY_WAKEUP_MIN_ENERGY = "wakeup.min_energy"

'''
最大能量阈值
:type float
:values 音频最大能量阈值
'''
KEY_WAKEUP_MAX_ENERGY = "wakeup.max_energy"

'''
唤醒确认次数
:type int
:values 需要连续检测到唤醒词的次数
'''
KEY_WAKEUP_CONFIRMATION_NEEDED = "wakeup.confirmation_needed"

'''
唤醒冷却时间
:type float
:values 唤醒后的冷却时间，单位：秒
'''
KEY_WAKEUP_COOLDOWN = "wakeup.cooldown"


# 唤醒词检测状态常量
STATE_WAKEUP_IDLE = "IDLE"
STATE_WAKEUP_LISTENING = "LISTENING"
STATE_WAKEUP_DETECTED = "DETECTED"

WakeupState = Literal["IDLE", "LISTENING", "DETECTED"]


# 默认值
DEFAULT_WAKEUP_WORD = "小车"
DEFAULT_WAKEUP_ENABLED = True
DEFAULT_WAKEUP_SENSITIVITY = 1.5
DEFAULT_WAKEUP_SAMPLE_RATE = 16000
DEFAULT_WAKEUP_CHANNELS = 1
DEFAULT_WAKEUP_CHUNK_SIZE = 1024
DEFAULT_WAKEUP_VAD_ENERGY_THRESHOLD = 100
DEFAULT_WAKEUP_VAD_SILENCE_THRESHOLD = 4
DEFAULT_WAKEUP_VAD_SPEECH_THRESHOLD = 1
DEFAULT_WAKEUP_SPEECH_TIMEOUT = 2.0
DEFAULT_WAKEUP_NOISE_FRAMES_NEEDED = 30
DEFAULT_WAKEUP_MIN_SYLLABLES = 1
DEFAULT_WAKEUP_MAX_SYLLABLES = 3
DEFAULT_WAKEUP_MIN_DURATION = 0.15
DEFAULT_WAKEUP_MAX_DURATION = 1.2
DEFAULT_WAKEUP_MIN_ENERGY = 150
DEFAULT_WAKEUP_MAX_ENERGY = 8000
DEFAULT_WAKEUP_CONFIRMATION_NEEDED = 2
DEFAULT_WAKEUP_COOLDOWN = 1.5


__all__ = [
    'KEY_WAKEUP_ENABLED',
    'KEY_WAKEUP_WORD',
    'KEY_WAKEUP_SENSITIVITY',
    'KEY_WAKEUP_SAMPLE_RATE',
    'KEY_WAKEUP_CHANNELS',
    'KEY_WAKEUP_CHUNK_SIZE',
    'KEY_WAKEUP_STATE',
    'KEY_WAKEUP_IS_RUNNING',
    'KEY_WAKEUP_VAD_ENERGY_THRESHOLD',
    'KEY_WAKEUP_VAD_SILENCE_THRESHOLD',
    'KEY_WAKEUP_VAD_SPEECH_THRESHOLD',
    'KEY_WAKEUP_SPEECH_TIMEOUT',
    'KEY_WAKEUP_NOISE_FRAMES_NEEDED',
    'KEY_WAKEUP_MIN_SYLLABLES',
    'KEY_WAKEUP_MAX_SYLLABLES',
    'KEY_WAKEUP_MIN_DURATION',
    'KEY_WAKEUP_MAX_DURATION',
    'KEY_WAKEUP_MIN_ENERGY',
    'KEY_WAKEUP_MAX_ENERGY',
    'KEY_WAKEUP_CONFIRMATION_NEEDED',
    'KEY_WAKEUP_COOLDOWN',
    'STATE_WAKEUP_IDLE',
    'STATE_WAKEUP_LISTENING',
    'STATE_WAKEUP_DETECTED',
    'WakeupState',
    'DEFAULT_WAKEUP_WORD',
    'DEFAULT_WAKEUP_ENABLED',
    'DEFAULT_WAKEUP_SENSITIVITY',
    'DEFAULT_WAKEUP_SAMPLE_RATE',
    'DEFAULT_WAKEUP_CHANNELS',
    'DEFAULT_WAKEUP_CHUNK_SIZE',
    'DEFAULT_WAKEUP_VAD_ENERGY_THRESHOLD',
    'DEFAULT_WAKEUP_VAD_SILENCE_THRESHOLD',
    'DEFAULT_WAKEUP_VAD_SPEECH_THRESHOLD',
    'DEFAULT_WAKEUP_SPEECH_TIMEOUT',
    'DEFAULT_WAKEUP_NOISE_FRAMES_NEEDED',
    'DEFAULT_WAKEUP_MIN_SYLLABLES',
    'DEFAULT_WAKEUP_MAX_SYLLABLES',
    'DEFAULT_WAKEUP_MIN_DURATION',
    'DEFAULT_WAKEUP_MAX_DURATION',
    'DEFAULT_WAKEUP_MIN_ENERGY',
    'DEFAULT_WAKEUP_MAX_ENERGY',
    'DEFAULT_WAKEUP_CONFIRMATION_NEEDED',
    'DEFAULT_WAKEUP_COOLDOWN',
]
