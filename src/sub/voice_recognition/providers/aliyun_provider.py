'''
:brief 阿里云 Paraformer 实时语音识别提供者
:desc 基于 DashScope SDK 的在线 ASR 实现，支持实时流式识别

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本，实现阿里云 Paraformer 实时 ASR
'''
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Optional

from .base import ASRProvider, ASRResult
from sub.logger import Logger

logger = Logger.get_logger("AliyunASRProvider")

# 可选依赖
try:
    import dashscope
    from dashscope.audio.asr import Recognition, RecognitionCallback, RecognitionResult
    _DASHSCOPE_AVAILABLE = True
except ImportError:
    _DASHSCOPE_AVAILABLE = False
    logger.debug("[Deps] dashscope 不可用，阿里云 ASR 功能将禁用")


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

    default = {"api_key": "", "asr_model": "paraformer-realtime-v2"}
    if not config_file.exists():
        logger.warning("[Aliyun-ASR] cloud_api.json 不存在，使用默认配置")
        return default

    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data.get("aliyun", default)
    except Exception as e:
        logger.warning(f"[Aliyun-ASR] 加载 cloud_api.json 失败: {e}")
        return default


class _StreamCallback(RecognitionCallback if _DASHSCOPE_AVAILABLE else object):  # type: ignore[misc]
    '''
    :brief DashScope 流式识别回调
    :desc 接收中间结果和最终结果，通过线程事件通知调用方
    '''

    def __init__(self):
        if _DASHSCOPE_AVAILABLE:
            super().__init__()
        self._results: list[ASRResult] = []
        self._final_result: Optional[ASRResult] = None
        self._error: Optional[str] = None
        self._done_event = threading.Event()
        self._lock = threading.RLock()

    def on_open(self) -> None:
        logger.debug("[Aliyun-ASR] WebSocket 连接已建立")

    def on_close(self) -> None:
        logger.debug("[Aliyun-ASR] WebSocket 连接已关闭")
        self._done_event.set()

    def on_event(self, result: RecognitionResult) -> None:  # type: ignore[name-defined]
        '''
        :brief 处理识别事件
        :param result: DashScope 识别结果
        '''
        try:
            sentence = result.get_sentence()
            if sentence is None:
                return

            text = sentence.get("text", "")
            is_final = sentence.get("end_time", 0) > 0

            asr_result = ASRResult(
                text=text,
                confidence=sentence.get("confidence", 0.0),
                language="zh",
                is_final=is_final
            )

            with self._lock:
                if is_final:
                    self._final_result = asr_result
                else:
                    self._results.append(asr_result)

        except Exception as e:
            logger.error(f"[Aliyun-ASR] 处理识别事件错误: {e}")

    def on_error(self, result: RecognitionResult) -> None:  # type: ignore[name-defined]
        '''
        :brief 处理错误事件
        '''
        with self._lock:
            self._error = str(result)
        logger.error(f"[Aliyun-ASR] 识别错误: {result}")
        self._done_event.set()

    def on_complete(self) -> None:
        logger.debug("[Aliyun-ASR] 识别完成")
        self._done_event.set()

    def get_final_result(self) -> Optional[ASRResult]:
        '''
        :brief 获取最终结果
        '''
        with self._lock:
            return self._final_result

    def get_latest_partial(self) -> Optional[ASRResult]:
        '''
        :brief 获取最新的中间结果
        '''
        with self._lock:
            return self._results[-1] if self._results else None

    def wait(self, timeout: float = 30.0) -> bool:
        '''
        :brief 等待识别完成
        '''
        return self._done_event.wait(timeout=timeout)

    def reset(self) -> None:
        '''
        :brief 重置回调状态
        '''
        with self._lock:
            self._results.clear()
            self._final_result = None
            self._error = None
        self._done_event.clear()


class AliyunASRProvider(ASRProvider):
    '''
    :brief 阿里云 Paraformer 实时 ASR 提供者
    :desc 使用 DashScope SDK 进行在线实时语音识别，
          支持流式和一次性识别两种模式
    '''

    def __init__(self, config: dict):
        '''
        :brief 构造函数
        :param config: 配置字典（voice_recognition.json + cloud_api.json 合并）
        '''
        super().__init__(config)
        cloud_config = _load_cloud_config()
        self._api_key: str = config.get("api_key", "") or cloud_config.get("api_key", "")
        self._model_name: str = config.get("asr_model", "") or cloud_config.get("asr_model", "paraformer-realtime-v2")
        self._sample_rate: int = config.get("sample_rate", 16000)

        self._recognition = None  # type: ignore
        self._callback: Optional[_StreamCallback] = None
        self._streaming: bool = False

    def initialize(self) -> bool:
        '''
        :brief 初始化阿里云 ASR
        :desc 检查 dashscope 依赖和 API Key
        :return 是否成功
        '''
        if not _DASHSCOPE_AVAILABLE:
            logger.error("[Aliyun-ASR] dashscope SDK 不可用，请安装: pip install dashscope")
            return False

        if not self._api_key:
            logger.error("[Aliyun-ASR] API Key 未配置，请在 config/cloud_api.json 中设置 aliyun.api_key")
            return False

        try:
            dashscope.api_key = self._api_key
            self._initialized = True
            logger.info(f"[Aliyun-ASR] 初始化成功: model={self._model_name}")
            return True
        except Exception as e:
            logger.error(f"[Aliyun-ASR] 初始化失败: {e}")
            return False

    def recognize(self, audio_data: bytes, sample_rate: int = 16000) -> Optional[ASRResult]:
        '''
        :brief 一次性识别音频数据
        :desc 启动流式会话 → 送入全部数据 → 停止并获取结果
        :param audio_data: PCM int16 音频字节
        :param sample_rate: 采样率
        :return 识别结果
        '''
        if not self._initialized:
            logger.error("[Aliyun-ASR] 未初始化")
            return None

        try:
            if not self.start_stream():
                return None
            self.feed_audio(audio_data)
            return self.stop_stream()
        except Exception as e:
            logger.error(f"[Aliyun-ASR] 识别错误: {e}")
            self._cleanup_stream()
            return None

    def start_stream(self) -> bool:
        '''
        :brief 启动流式识别
        :desc 创建 DashScope Recognition 实例并启动 WebSocket 连接
        :return 是否成功
        '''
        if not self._initialized or not _DASHSCOPE_AVAILABLE:
            return False

        try:
            self._callback = _StreamCallback()
            self._recognition = Recognition(
                model=self._model_name,
                format='pcm',
                sample_rate=self._sample_rate,
                callback=self._callback
            )
            self._recognition.start()
            self._streaming = True
            logger.debug("[Aliyun-ASR] 流式识别已启动")
            return True
        except Exception as e:
            logger.error(f"[Aliyun-ASR] 启动流式识别失败: {e}")
            self._cleanup_stream()
            return False

    def feed_audio(self, chunk: bytes) -> Optional[ASRResult]:
        '''
        :brief 送入音频块
        :param chunk: PCM 音频数据块
        :return 最新的中间识别结果
        '''
        if not self._streaming or self._recognition is None:
            return None

        try:
            self._recognition.send_audio_frame(chunk)
            if self._callback:
                return self._callback.get_latest_partial()
            return None
        except Exception as e:
            logger.error(f"[Aliyun-ASR] 送入音频失败: {e}")
            return None

    def stop_stream(self) -> Optional[ASRResult]:
        '''
        :brief 停止流式识别
        :desc 停止 Recognition 并等待最终结果
        :return 最终识别结果
        '''
        if not self._streaming:
            return None

        try:
            if self._recognition is not None:
                self._recognition.stop()

            if self._callback is not None:
                self._callback.wait(timeout=10.0)
                result = self._callback.get_final_result()
                self._cleanup_stream()
                return result

            self._cleanup_stream()
            return None
        except Exception as e:
            logger.error(f"[Aliyun-ASR] 停止流式识别失败: {e}")
            self._cleanup_stream()
            return None

    def shutdown(self) -> None:
        '''
        :brief 释放资源
        '''
        self._cleanup_stream()
        self._initialized = False
        logger.info("[Aliyun-ASR] 资源已释放")

    @property
    def provider_name(self) -> str:
        return "aliyun"

    @property
    def is_online(self) -> bool:
        return True

    def _cleanup_stream(self) -> None:
        '''
        :brief 清理流式识别资源
        '''
        self._streaming = False
        self._recognition = None
        self._callback = None
