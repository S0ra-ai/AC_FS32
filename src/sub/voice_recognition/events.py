"""
:brief 语音识别模块事件定义
:desc 定义语音识别模块的所有事件类

:author xwj
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
"""

from dataclasses import dataclass
from pathlib import Path

try:
    from core.EventBus import Event
except ImportError:
    import sys

    sys.path.append(str(Path(__file__).parent.parent.parent))
    from core.EventBus import Event


@dataclass
class MicrophoneStartedEvent(Event):
    """
    :brief 麦克风开启事件
    :param sample_rate: 采样率
    :param channels: 声道数
    """

    sample_rate: int = 16000
    channels: int = 1


@dataclass
class MicrophoneStoppedEvent(Event):
    """
    :brief 麦克风关闭事件
    :param reason: 停止原因
    """

    reason: str = ""


@dataclass
class VoiceRecognitionResultEvent(Event):
    """
    :brief 语音识别结果事件
    :param text: 识别文本
    :param language: 语言代码
    :param confidence: 识别置信度
    :param processing_time: 处理时间（秒）
    :param data_id: 数据ID，与唤醒词检测事件对应
    """

    text: str = ""
    language: str = ""
    confidence: float = 0.0
    processing_time: float = 0.0
    data_id: str = ""


@dataclass
class VoiceRecognitionStopEvent(Event):
    """
    :brief 主控发出的停止事件
    :param reason: 停止原因
    """

    reason: str = ""


@dataclass
class VoiceRecognitionErrorEvent(Event):
    """
    :brief 语音识别错误事件
    :param error_type: 错误类型
    :param error_message: 错误信息
    :param is_fatal: 是否为致命错误
    """

    error_type: str = ""
    error_message: str = ""
    is_fatal: bool = False


@dataclass
class ModelLoadedEvent(Event):
    """
    :brief 模型加载完成事件
    :param model_name: 模型名称
    :param model_size: 模型尺寸
    :param load_time: 加载时间（秒）
    """

    model_name: str = ""
    model_size: str = ""
    load_time: float = 0.0


@dataclass
class ModelLoadErrorEvent(Event):
    """
    :brief 模型加载错误事件
    :param model_name: 模型名称
    :param error_message: 错误信息
    """

    model_name: str = ""
    error_message: str = ""


@dataclass
class VoiceRecognitionControlEvent(Event):
    """
    :brief 语音识别控制事件
    :param action: 控制动作（start|stop|restart）
    :param model_name: 模型名称
    :param model_size: 模型尺寸
    :param device: 计算设备
    :param language: 语言代码
    :param sample_rate: 采样率
    :param channels: 声道数
    :param transcription_interval: 转录间隔（秒）
    :param audio_enhancement_enabled: 是否启用音频增强
    :param vad_enabled: 是否启用VAD
    """

    action: str = ""
    model_name: str = "base"
    model_size: str = "base"
    device: str = "cpu"
    language: str = "zh"
    sample_rate: int = 16000
    channels: int = 1
    transcription_interval: float = 3.0
    audio_enhancement_enabled: bool = True
    vad_enabled: bool = True


@dataclass
class ASRInterruptedEvent(Event):
    """
    :brief 语音识别被打断事件
    :desc 当语音识别被新的唤醒词打断时发布此事件
    :param data_id: 当前识别会话的数据ID
    """

    data_id: str = ""


@dataclass
class ASRTimeoutEvent(Event):
    """
    :brief 语音识别超时事件
    :desc 当语音识别超时无输入时发布此事件
    :param data_id: 当前识别会话的数据ID
    """

    data_id: str = ""


@dataclass
class ASRTextAvailableEvent(Event):
    """
    :brief 语音识别文本可用事件
    :desc 当语音识别完成并生成文本时发布此事件
    :param data_id: 指向data_buffer中文本的ID
    """

    data_id: str = ""


@dataclass
class ASRCompletedEvent(Event):
    """
    :brief 语音识别完成事件
    :desc 用户说完一句话，识别流程正常完成
    :param data_id: 识别会话的数据ID
    :param has_result: 是否有识别结果
    :param text: 识别文本（如果有）
    """

    data_id: str = ""
    has_result: bool = False
    text: str = ""


@dataclass
class ASRNoSpeechDetectedEvent(Event):
    """
    :brief 未检测到语音事件
    :desc 超时时间内未检测到有效语音输入
    :param data_id: 识别会话的数据ID
    :param duration: 静默持续时间（秒）
    """

    data_id: str = ""
    duration: float = 0.0
