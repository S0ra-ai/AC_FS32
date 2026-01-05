'''
:brief 语音识别模块状态键定义
:description 定义语音识别模块的所有状态键、常量和枚举
'''
from typing import Literal


'''
模型名称
:type str
:values Whisper 模型名称，如 "base", "small", "large"
'''
KEY_VR_MODEL_NAME = "vr.model_name"

'''
模型尺寸
:type str
:values Whisper 模型尺寸，如 "tiny", "base", "small", "medium", "large", "large-v2", "large-v3"
'''
KEY_VR_MODEL_SIZE = "vr.model_size"
VR_MODEL_SIZE_TINY = "tiny"
VR_MODEL_SIZE_BASE = "base"
VR_MODEL_SIZE_SMALL = "small"
VR_MODEL_SIZE_MEDIUM = "medium"
VR_MODEL_SIZE_LARGE = "large"
VR_MODEL_SIZE_LARGE_V2 = "large-v2"
VR_MODEL_SIZE_LARGE_V3 = "large-v3"
ALL_VR_MODEL_SIZES = [
    VR_MODEL_SIZE_TINY,
    VR_MODEL_SIZE_BASE,
    VR_MODEL_SIZE_SMALL,
    VR_MODEL_SIZE_MEDIUM,
    VR_MODEL_SIZE_LARGE,
    VR_MODEL_SIZE_LARGE_V2,
    VR_MODEL_SIZE_LARGE_V3,
]

'''
模型设备
:type str
:values 计算设备类型，如 "cpu", "cuda"
'''
KEY_VR_DEVICE = "vr.device"
VR_DEVICE_CPU = "cpu"
VR_DEVICE_CUDA = "cuda"
ALL_VR_DEVICES = [
    VR_DEVICE_CPU,
    VR_DEVICE_CUDA,
]

'''
语言代码
:type str
:values Whisper 支持的语言代码，如 "auto", "zh", "en", "ja", "ko", "es", "fr", "de"
'''
KEY_VR_LANGUAGE = "vr.language"
VR_LANGUAGE_AUTO = "auto"
VR_LANGUAGE_ZH = "zh"
VR_LANGUAGE_EN = "en"
VR_LANGUAGE_JA = "ja"
VR_LANGUAGE_KO = "ko"
VR_LANGUAGE_ES = "es"
VR_LANGUAGE_FR = "fr"
VR_LANGUAGE_DE = "de"
ALL_VR_LANGUAGES = [
    VR_LANGUAGE_AUTO,
    VR_LANGUAGE_ZH,
    VR_LANGUAGE_EN,
    VR_LANGUAGE_JA,
    VR_LANGUAGE_KO,
    VR_LANGUAGE_ES,
    VR_LANGUAGE_FR,
    VR_LANGUAGE_DE,
]

'''
采样率
:type int
:values 音频采样率，单位 Hz，如 8000, 16000, 44100, 48000
'''
KEY_VR_SAMPLE_RATE = "vr.sample_rate"
VR_SAMPLE_RATE_8000 = 8000
VR_SAMPLE_RATE_16000 = 16000
VR_SAMPLE_RATE_44100 = 44100
VR_SAMPLE_RATE_48000 = 48000
ALL_VR_SAMPLE_RATES = [
    VR_SAMPLE_RATE_8000,
    VR_SAMPLE_RATE_16000,
    VR_SAMPLE_RATE_44100,
    VR_SAMPLE_RATE_48000,
]

'''
声道数
:type int
:values 音频声道数，如 1（单声道），2（立体声）
'''
KEY_VR_CHANNELS = "vr.channels"
VR_CHANNELS_1 = 1
VR_CHANNELS_2 = 2
ALL_VR_CHANNELS = [
    VR_CHANNELS_1,
    VR_CHANNELS_2,
]

'''
唤醒词
:type str
:values 唤醒词字符串，如 "你好"，"小爱同学"
'''
KEY_VR_WAKE_WORD = "vr.wake_word"

'''
唤醒词置信度阈值
:type float
:values 0.0 到 1.0 之间的浮点数，表示唤醒词检测的置信度阈值
'''
KEY_VR_WAKE_WORD_THRESHOLD = "vr.wake_word_threshold"

'''
麦克风是否开启
:type bool
:values True - 麦克风已开启 | False - 麦克风已关闭
'''
KEY_VR_MICROPHONE_ACTIVE = "vr.microphone_active"

'''
语音识别是否运行中
:type bool
:values True - 语音识别正在运行 | False - 语音识别已停止
'''
KEY_VR_RUNNING = "vr.running"

'''
模型是否已加载
:type bool
:values True - 模型已加载到内存 | False - 模型未加载
'''
KEY_VR_MODEL_LOADED = "vr.model_loaded"

'''
模型加载时间
:type float
:values 模型加载耗时，单位：秒
'''
KEY_VR_MODEL_LOAD_TIME = "vr.model_load_time"

'''
最后识别结果
:type str
:values 最后一次语音识别的文本结果
'''
KEY_VR_LAST_RESULT = "vr.last_result"

'''
最后识别时间
:type float
:values 最后一次语音识别的时间戳
'''
KEY_VR_LAST_RECOGNITION_TIME = "vr.last_recognition_time"

'''
识别计数
:type int
:values 累计识别次数
'''
KEY_VR_RECOGNITION_COUNT = "vr.recognition_count"

'''
错误计数
:type int
:values 累计错误次数
'''
KEY_VR_ERROR_COUNT = "vr.error_count"

'''
最后错误信息
:type str
:values 最后一次错误的信息描述
'''
KEY_VR_LAST_ERROR = "vr.last_error"

'''
音频缓冲区大小
:type int
:values 音频缓冲区的最大大小，单位：字节
'''
KEY_VR_BUFFER_SIZE = "vr.buffer_size"

'''
转录间隔
:type float
:values 转录间隔时间，单位：秒
'''
KEY_VR_TRANSCRIPTION_INTERVAL = "vr.transcription_interval"

'''
是否启用音频增强
:type bool
:values True - 启用音频增强功能 | False - 禁用音频增强功能
'''
KEY_VR_AUDIO_ENHANCEMENT_ENABLED = "vr.audio_enhancement_enabled"

'''
是否启用VAD
:type bool
:values True - 启用语音活动检测 | False - 禁用语音活动检测
'''
KEY_VR_VAD_ENABLED = "vr.vad_enabled"

'''
模型目录路径
:type str
:values 模型文件存储目录的完整路径
'''
KEY_VR_MODEL_DIR = "vr.model_dir"

'''
配置文件路径
:type str
:values 配置文件的完整路径
'''
KEY_VR_CONFIG_PATH = "vr.config_path"


# 默认值
DEFAULT_VR_MODEL_NAME = "base"
DEFAULT_VR_MODEL_SIZE = VR_MODEL_SIZE_BASE
DEFAULT_VR_DEVICE = VR_DEVICE_CPU
DEFAULT_VR_LANGUAGE = VR_LANGUAGE_ZH
DEFAULT_VR_SAMPLE_RATE = VR_SAMPLE_RATE_16000
DEFAULT_VR_CHANNELS = VR_CHANNELS_1
DEFAULT_VR_WAKE_WORD = ""
DEFAULT_VR_WAKE_WORD_THRESHOLD = 0.5
DEFAULT_VR_TRANSCRIPTION_INTERVAL = 3.0
DEFAULT_VR_AUDIO_ENHANCEMENT_ENABLED = True
DEFAULT_VR_VAD_ENABLED = True


__all__ = [
    'KEY_VR_MODEL_NAME',
    'KEY_VR_MODEL_SIZE',
    'VR_MODEL_SIZE_TINY',
    'VR_MODEL_SIZE_BASE',
    'VR_MODEL_SIZE_SMALL',
    'VR_MODEL_SIZE_MEDIUM',
    'VR_MODEL_SIZE_LARGE',
    'VR_MODEL_SIZE_LARGE_V2',
    'VR_MODEL_SIZE_LARGE_V3',
    'ALL_VR_MODEL_SIZES',
    'KEY_VR_DEVICE',
    'VR_DEVICE_CPU',
    'VR_DEVICE_CUDA',
    'ALL_VR_DEVICES',
    'KEY_VR_LANGUAGE',
    'VR_LANGUAGE_AUTO',
    'VR_LANGUAGE_ZH',
    'VR_LANGUAGE_EN',
    'VR_LANGUAGE_JA',
    'VR_LANGUAGE_KO',
    'VR_LANGUAGE_ES',
    'VR_LANGUAGE_FR',
    'VR_LANGUAGE_DE',
    'ALL_VR_LANGUAGES',
    'KEY_VR_SAMPLE_RATE',
    'VR_SAMPLE_RATE_8000',
    'VR_SAMPLE_RATE_16000',
    'VR_SAMPLE_RATE_44100',
    'VR_SAMPLE_RATE_48000',
    'ALL_VR_SAMPLE_RATES',
    'KEY_VR_CHANNELS',
    'VR_CHANNELS_1',
    'VR_CHANNELS_2',
    'ALL_VR_CHANNELS',
    'KEY_VR_WAKE_WORD',
    'KEY_VR_WAKE_WORD_THRESHOLD',
    'KEY_VR_MICROPHONE_ACTIVE',
    'KEY_VR_RUNNING',
    'KEY_VR_MODEL_LOADED',
    'KEY_VR_MODEL_LOAD_TIME',
    'KEY_VR_LAST_RESULT',
    'KEY_VR_LAST_RECOGNITION_TIME',
    'KEY_VR_RECOGNITION_COUNT',
    'KEY_VR_ERROR_COUNT',
    'KEY_VR_LAST_ERROR',
    'KEY_VR_BUFFER_SIZE',
    'KEY_VR_TRANSCRIPTION_INTERVAL',
    'KEY_VR_AUDIO_ENHANCEMENT_ENABLED',
    'KEY_VR_VAD_ENABLED',
    'KEY_VR_MODEL_DIR',
    'KEY_VR_CONFIG_PATH',
    'DEFAULT_VR_MODEL_NAME',
    'DEFAULT_VR_MODEL_SIZE',
    'DEFAULT_VR_DEVICE',
    'DEFAULT_VR_LANGUAGE',
    'DEFAULT_VR_SAMPLE_RATE',
    'DEFAULT_VR_CHANNELS',
    'DEFAULT_VR_WAKE_WORD',
    'DEFAULT_VR_WAKE_WORD_THRESHOLD',
    'DEFAULT_VR_TRANSCRIPTION_INTERVAL',
    'DEFAULT_VR_AUDIO_ENHANCEMENT_ENABLED',
    'DEFAULT_VR_VAD_ENABLED',
]
