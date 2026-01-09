'''TTS模块状态键定义'''
from typing import Literal
import json
import logging
from pathlib import Path

# 配置日志
logger = logging.getLogger(__name__)

# 配置文件路径
config_path = Path(__file__).parent.parent.parent.parent / "config" / "text_to_speech.json"

# 从配置文件读取默认值
config_data = {}

# 检查配置文件是否存在
if not config_path.exists():
    logger.error(f"配置文件 {config_path} 不存在，无法加载TTS配置")
    # 使用默认配置
    config_data = {
        "TTS_ENABLED": True,
        "TTS_ENGINE": "piper",
        "TTS_RATE": 1.0,
        "TTS_VOLUME": 0.8,
        "TTS_MODEL": "zh-cn-huayan-medium",
        "TTS_SAMPLE_RATE": 22050
    }
else:
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
        logger.info(f"成功从 {config_path} 加载TTS配置")
    except json.JSONDecodeError as e:
        logger.error(f"解析配置文件 {config_path} 失败: {e}")
        # 使用默认配置
        config_data = {
            "TTS_ENABLED": True,
            "TTS_ENGINE": "piper",
            "TTS_RATE": 1.0,
            "TTS_VOLUME": 0.8,
            "TTS_MODEL": "zh-cn-huayan-medium",
            "TTS_SAMPLE_RATE": 22050
        }
    except Exception as e:
        logger.error(f"读取配置文件 {config_path} 失败: {e}")
        # 使用默认配置
        config_data = {
            "TTS_ENABLED": True,
            "TTS_ENGINE": "piper",
            "TTS_RATE": 1.0,
            "TTS_VOLUME": 0.8,
            "TTS_MODEL": "zh-cn-huayan-medium",
            "TTS_SAMPLE_RATE": 22050
        }

# TTS模块启用状态
KEY_TTS_ENABLED = "tts.enabled"

# 当前使用的TTS引擎
KEY_TTS_ENGINE = "tts.engine"

# TTS语音速率
KEY_TTS_RATE = "tts.rate"

# TTS语音音量
KEY_TTS_VOLUME = "tts.volume"

# 当前使用的语音模型
KEY_TTS_MODEL = "tts.model"

# TTS模块运行状态
KEY_TTS_STATE = "tts.state"

# TTS是否正在说话
KEY_TTS_IS_SPEAKING = "tts.is_speaking"

# 默认音频采样率
KEY_TTS_SAMPLE_RATE = "tts.sample_rate"

# 音频通道数
KEY_TTS_CHANNELS = "tts.channels"

# 音频块大小
KEY_TTS_CHUNK_SIZE = "tts.chunk_size"

# 音频缓冲区大小
KEY_TTS_BUFFER_SIZE = "tts.buffer_size"

# TTS语言
KEY_TTS_LANGUAGE = "tts.language"

# TTS语音
KEY_TTS_VOICE = "tts.voice"

# TTS音调
KEY_TTS_PITCH = "tts.pitch"

# TTS语速
KEY_TTS_SPEED = "tts.speed"

# TTS运行状态常量
STATE_TTS_IDLE = "IDLE"
STATE_TTS_SPEAKING = "SPEAKING"
STATE_TTS_ERROR = "ERROR"

TTSState = Literal["IDLE", "SPEAKING", "ERROR"]

# 从配置文件设置默认值常量
defaults = config_data

DEFAULT_TTS_ENABLED = defaults["TTS_ENABLED"]
DEFAULT_TTS_ENGINE = defaults["TTS_ENGINE"]
DEFAULT_TTS_RATE = defaults["TTS_RATE"]
DEFAULT_TTS_VOLUME = defaults["TTS_VOLUME"]
DEFAULT_TTS_MODEL = defaults["TTS_MODEL"]
DEFAULT_TTS_SAMPLE_RATE = defaults["TTS_SAMPLE_RATE"]
DEFAULT_TTS_CHANNELS = defaults.get("TTS_CHANNELS", 1)
DEFAULT_TTS_CHUNK_SIZE = defaults.get("TTS_CHUNK_SIZE", 1024)
DEFAULT_TTS_BUFFER_SIZE = defaults.get("TTS_BUFFER_SIZE", 4096)
DEFAULT_TTS_LANGUAGE = defaults.get("TTS_LANGUAGE", "zh-cn")
DEFAULT_TTS_VOICE = defaults.get("TTS_VOICE", "zh-CN-HuayanNeural")
DEFAULT_TTS_PITCH = defaults.get("TTS_PITCH", 0.0)
DEFAULT_TTS_SPEED = defaults.get("TTS_SPEED", 1.0)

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
