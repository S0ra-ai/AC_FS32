'''
:brief 语音识别模块状态键定义
'''

# 模型名称
KEY_VR_MODEL_NAME = "vr.model_name"

# 模型尺寸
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

# 模型设备 (cpu, cuda)
KEY_VR_DEVICE = "vr.device"
VR_DEVICE_CPU = "cpu"
VR_DEVICE_CUDA = "cuda"
ALL_VR_DEVICES = [
    VR_DEVICE_CPU,
    VR_DEVICE_CUDA,
]

# 语言代码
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

# 采样率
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

# 声道数
KEY_VR_CHANNELS = "vr.channels"
VR_CHANNELS_1 = 1
VR_CHANNELS_2 = 2
ALL_VR_CHANNELS = [
    VR_CHANNELS_1,
    VR_CHANNELS_2,
]

# 唤醒词
KEY_VR_WAKE_WORD = "vr.wake_word"

# 唤醒词置信度阈值
KEY_VR_WAKE_WORD_THRESHOLD = "vr.wake_word_threshold"

# 麦克风是否开启
KEY_VR_MICROPHONE_ACTIVE = "vr.microphone_active"

# 语音识别是否运行中
KEY_VR_RUNNING = "vr.running"

# 模型是否已加载
KEY_VR_MODEL_LOADED = "vr.model_loaded"

# 模型加载时间
KEY_VR_MODEL_LOAD_TIME = "vr.model_load_time"

# 最后识别结果
KEY_VR_LAST_RESULT = "vr.last_result"

# 最后识别时间
KEY_VR_LAST_RECOGNITION_TIME = "vr.last_recognition_time"

# 识别计数
KEY_VR_RECOGNITION_COUNT = "vr.recognition_count"

# 错误计数
KEY_VR_ERROR_COUNT = "vr.error_count"

# 最后错误信息
KEY_VR_LAST_ERROR = "vr.last_error"

# 音频缓冲区大小
KEY_VR_BUFFER_SIZE = "vr.buffer_size"

# 转录间隔(秒)
KEY_VR_TRANSCRIPTION_INTERVAL = "vr.transcription_interval"

# 是否启用音频增强
KEY_VR_AUDIO_ENHANCEMENT_ENABLED = "vr.audio_enhancement_enabled"

# 是否启用VAD
KEY_VR_VAD_ENABLED = "vr.vad_enabled"

# 模型目录路径
KEY_VR_MODEL_DIR = "vr.model_dir"

# 配置文件路径
KEY_VR_CONFIG_PATH = "vr.config_path"
