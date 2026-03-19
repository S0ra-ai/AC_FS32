'''
:brief 阿里云 DashScope 语音合成引擎
:desc 基于 DashScope SDK 的在线 TTS 实现，支持流式和一次性合成

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本，实现阿里云 sambert TTS
'''
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Generator, Optional

import numpy as np

from .base import TTSEngine
from sub.logger import Logger

logger = Logger.get_logger("AliyunTTSEngine")

# 可选依赖
try:
    import dashscope
    from dashscope.audio.tts_v2 import SpeechSynthesizer, AudioFormat, ResultCallback
    _DASHSCOPE_TTS_AVAILABLE = True
except ImportError:
    _DASHSCOPE_TTS_AVAILABLE = False
    logger.debug("[Deps] dashscope 不可用，阿里云 TTS 功能将禁用")


def _load_cloud_config() -> dict:
    '''
    :brief 加载云端 API 配置
    :return 阿里云配置字典
    '''
    try:
        from config import CONFIG_PATH
        config_file = CONFIG_PATH / "cloud_api.json"
    except ImportError:
        config_file = Path("config/cloud_api.json")

    default = {"api_key": "", "tts_model": "sambert-zhinan-v1"}
    if not config_file.exists():
        logger.warning("[Aliyun-TTS] cloud_api.json 不存在，使用默认配置")
        return default

    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data.get("aliyun", default)
    except Exception as e:
        logger.warning(f"[Aliyun-TTS] 加载 cloud_api.json 失败: {e}")
        return default


class _TTSStreamCallback(ResultCallback if _DASHSCOPE_TTS_AVAILABLE else object):  # type: ignore[misc]
    '''
    :brief DashScope TTS 流式合成回调
    :desc 接收音频数据块，通过线程事件通知调用方
    '''

    def __init__(self):
        if _DASHSCOPE_TTS_AVAILABLE:
            super().__init__()
        self._audio_chunks: list[bytes] = []
        self._error: Optional[str] = None
        self._done_event = threading.Event()
        self._lock = threading.RLock()

    def on_open(self) -> None:
        logger.debug("[Aliyun-TTS] 连接已建立")

    def on_close(self) -> None:
        logger.debug("[Aliyun-TTS] 连接已关闭")
        self._done_event.set()

    def on_event(self, message) -> None:
        '''
        :brief 处理音频数据事件
        '''
        pass

    def on_data(self, data: bytes) -> None:
        '''
        :brief 接收音频数据块
        :param data: PCM 音频字节
        '''
        with self._lock:
            self._audio_chunks.append(data)

    def on_error(self, message) -> None:
        '''
        :brief 处理错误
        '''
        with self._lock:
            self._error = str(message)
        logger.error(f"[Aliyun-TTS] 合成错误: {message}")
        self._done_event.set()

    def on_complete(self) -> None:
        logger.debug("[Aliyun-TTS] 合成完成")
        self._done_event.set()

    def get_audio_data(self) -> bytes:
        '''
        :brief 获取所有音频数据
        :return 合并后的音频字节
        '''
        with self._lock:
            return b''.join(self._audio_chunks)

    def get_chunks(self) -> list[bytes]:
        '''
        :brief 获取音频块列表
        '''
        with self._lock:
            chunks = list(self._audio_chunks)
            return chunks

    def wait(self, timeout: float = 30.0) -> bool:
        '''
        :brief 等待合成完成
        '''
        return self._done_event.wait(timeout=timeout)

    def reset(self) -> None:
        '''
        :brief 重置回调状态
        '''
        with self._lock:
            self._audio_chunks.clear()
            self._error = None
        self._done_event.clear()


class AliyunTTSEngine(TTSEngine):
    '''
    :brief 阿里云 DashScope TTS 引擎
    :desc 使用 DashScope SDK 进行在线语音合成，
          默认使用 sambert-zhinan-v1 模型
    '''

    # 阿里云 TTS 默认输出采样率
    _DEFAULT_SAMPLE_RATE = 16000

    def __init__(self, config: dict):
        '''
        :brief 构造函数
        :param config: 配置字典
        '''
        super().__init__(config)
        cloud_config = _load_cloud_config()
        self._api_key: str = config.get("api_key", "") or cloud_config.get("api_key", "")
        self._model_name: str = config.get("tts_model", "") or cloud_config.get("tts_model", "sambert-zhinan-v1")
        self._sample_rate_val: int = self._DEFAULT_SAMPLE_RATE

    def initialize(self) -> bool:
        '''
        :brief 初始化阿里云 TTS
        :desc 检查 dashscope 依赖和 API Key
        :return 是否成功
        '''
        if not _DASHSCOPE_TTS_AVAILABLE:
            logger.error("[Aliyun-TTS] dashscope SDK 不可用，请安装: pip install dashscope")
            return False

        if not self._api_key:
            logger.error("[Aliyun-TTS] API Key 未配置，请在 config/cloud_api.json 中设置 aliyun.api_key")
            return False

        try:
            dashscope.api_key = self._api_key
            self._initialized = True
            logger.info(f"[Aliyun-TTS] 初始化成功: model={self._model_name}")
            return True
        except Exception as e:
            logger.error(f"[Aliyun-TTS] 初始化失败: {e}")
            return False

    def synthesize(self, text: str) -> Optional[bytes]:
        '''
        :brief 合成语音
        :desc 调用 DashScope TTS API 合成完整音频，输出 float32 PCM
        :param text: 待合成文本
        :return float32 PCM 音频字节
        '''
        if not self._initialized or not _DASHSCOPE_TTS_AVAILABLE:
            logger.error("[Aliyun-TTS] 引擎未初始化")
            return None

        try:
            callback = _TTSStreamCallback()
            synthesizer = SpeechSynthesizer(
                model=self._model_name,
                format=AudioFormat.PCM_16000HZ_MONO_16BIT,
                callback=callback
            )

            logger.info(f"[Aliyun-TTS] 合成: '{text[:30]}{'...' if len(text) > 30 else ''}'")
            synthesizer.call(text)
            callback.wait(timeout=30.0)

            raw_audio = callback.get_audio_data()
            if not raw_audio:
                logger.warning("[Aliyun-TTS] 合成结果为空")
                return None

            # int16 → float32
            audio_int16 = np.frombuffer(raw_audio, dtype=np.int16)
            audio_float32 = audio_int16.astype(np.float32) / 32768.0
            logger.info(f"[Aliyun-TTS] 合成完成: {len(audio_float32)} samples")

            return audio_float32.tobytes()

        except Exception as e:
            logger.error(f"[Aliyun-TTS] 合成失败: {e}")
            return None

    def synthesize_stream(self, text: str) -> Generator[bytes, None, None]:
        '''
        :brief 流式合成语音
        :desc 使用流式 API 逐块生成 float32 PCM 音频
        :param text: 待合成文本
        :return 音频数据块生成器
        '''
        if not self._initialized or not _DASHSCOPE_TTS_AVAILABLE:
            logger.error("[Aliyun-TTS] 引擎未初始化")
            return

        try:
            callback = _TTSStreamCallback()
            synthesizer = SpeechSynthesizer(
                model=self._model_name,
                format=AudioFormat.PCM_16000HZ_MONO_16BIT,
                callback=callback
            )

            synthesizer.call(text)
            callback.wait(timeout=30.0)

            for chunk in callback.get_chunks():
                if chunk:
                    audio_int16 = np.frombuffer(chunk, dtype=np.int16)
                    audio_float32 = audio_int16.astype(np.float32) / 32768.0
                    yield audio_float32.tobytes()

        except Exception as e:
            logger.error(f"[Aliyun-TTS] 流式合成失败: {e}")

    def shutdown(self) -> None:
        '''
        :brief 释放资源
        '''
        self._initialized = False
        logger.info("[Aliyun-TTS] 资源已释放")

    @property
    def engine_name(self) -> str:
        return "aliyun"

    @property
    def is_online(self) -> bool:
        return True

    @property
    def sample_rate(self) -> int:
        return self._sample_rate_val
