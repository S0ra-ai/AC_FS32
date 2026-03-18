'''
:brief Piper 离线语音合成引擎
:desc 基于 Piper TTS 的离线语音合成实现，
      从原 TextToSpeechController 模块提取模型加载和合成逻辑

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本，从 text_to_speech/__init__.py 提取 Piper 相关逻辑
'''
from __future__ import annotations

import threading
from pathlib import Path
from typing import Generator, Optional

import numpy as np

from .base import TTSEngine
from sub.logger import Logger

logger = Logger.get_logger("PiperEngine")

# 可选依赖
try:
    from piper.voice import PiperVoice
    _PIPER_AVAILABLE = True
except ImportError:
    PiperVoice = None  # type: ignore
    _PIPER_AVAILABLE = False


class PiperTTSEngine(TTSEngine):
    '''
    :brief Piper 离线 TTS 引擎
    :desc 使用 Piper TTS 模型进行离线语音合成，
          支持中文 zh_CN-huayan-medium 模型
    '''

    def __init__(self, config: dict):
        '''
        :brief 构造函数
        :param config: 配置字典，支持以下键：
            - TTS_MODEL / model: 模型名称
            - TTS_SAMPLE_RATE / sample_rate: 采样率
        '''
        super().__init__(config)
        self._model_name: str = config.get("TTS_MODEL", config.get("model", "zh_CN-huayan-medium"))
        self._sample_rate_val: int = config.get("TTS_SAMPLE_RATE", config.get("sample_rate", 22050))
        self._voice = None  # type: Optional[PiperVoice]
        self._lock = threading.Lock()

    def initialize(self) -> bool:
        '''
        :brief 初始化 Piper TTS 引擎
        :desc 通过 ModelManager 查找模型路径，验证模型文件存在
        :return 是否初始化成功
        '''
        if not _PIPER_AVAILABLE:
            logger.error("[Piper] piper-tts 不可用，请安装: pip install piper-tts")
            return False

        try:
            model_path, config_path = self._resolve_model_paths()
            if model_path is None or config_path is None:
                return False

            if not model_path.exists() or not config_path.exists():
                logger.error(f"[Piper] 模型文件不存在: {model_path} 或 {config_path}")
                return False

            # 预加载模型
            logger.info(f"[Piper] 加载模型: {model_path}")
            self._voice = PiperVoice.load(model_path, config_path)
            self._sample_rate_val = self._voice.config.sample_rate
            logger.info(f"[Piper] 模型加载完成，采样率: {self._sample_rate_val} Hz")

            self._initialized = True
            return True

        except Exception as e:
            logger.error(f"[Piper] 初始化失败: {e}")
            self._initialized = False
            return False

    def synthesize(self, text: str) -> Optional[bytes]:
        '''
        :brief 合成语音
        :desc 将文本合成为 PCM float32 音频字节
        :param text: 待合成文本
        :return float32 PCM 音频字节，失败返回 None
        '''
        if not self._initialized:
            logger.error("[Piper] 引擎未初始化")
            return None

        with self._lock:
            try:
                voice = self._voice
                if voice is None:
                    # 懒加载
                    model_path, config_path = self._resolve_model_paths()
                    if model_path is None or config_path is None:
                        return None
                    voice = PiperVoice.load(model_path, config_path)
                    self._voice = voice
                    self._sample_rate_val = voice.config.sample_rate

                logger.info(f"[Piper] 合成语音: '{text[:30]}{'...' if len(text) > 30 else ''}'")

                audio_bytes_list = []
                chunk_count = 0
                for audio_chunk in voice.synthesize(text):
                    chunk_count += 1
                    audio_bytes_list.append(audio_chunk.audio_int16_bytes)
                    if chunk_count % 10 == 0:
                        logger.debug(f"[Piper] 已处理 {chunk_count} 个音频块")

                logger.info(f"[Piper] 合成完成: {chunk_count} 个音频块")

                if not audio_bytes_list:
                    return None

                # int16 → float32
                audio_bytes = b''.join(audio_bytes_list)
                audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
                audio_float32 = audio_int16.astype(np.float32) / 32768.0

                return audio_float32.tobytes()

            except Exception as e:
                logger.error(f"[Piper] 合成失败: {e}")
                return None

    def synthesize_stream(self, text: str) -> Generator[bytes, None, None]:
        '''
        :brief 流式合成语音
        :desc 逐块生成 PCM float32 音频数据
        :param text: 待合成文本
        :return 音频数据块生成器
        '''
        if not self._initialized:
            logger.error("[Piper] 引擎未初始化")
            return

        with self._lock:
            try:
                voice = self._voice
                if voice is None:
                    model_path, config_path = self._resolve_model_paths()
                    if model_path is None or config_path is None:
                        return
                    voice = PiperVoice.load(model_path, config_path)
                    self._voice = voice
                    self._sample_rate_val = voice.config.sample_rate

                for audio_chunk in voice.synthesize(text):
                    raw = audio_chunk.audio_int16_bytes
                    audio_int16 = np.frombuffer(raw, dtype=np.int16)
                    audio_float32 = audio_int16.astype(np.float32) / 32768.0
                    yield audio_float32.tobytes()

            except Exception as e:
                logger.error(f"[Piper] 流式合成失败: {e}")

    def shutdown(self) -> None:
        '''
        :brief 释放 Piper 资源
        '''
        with self._lock:
            self._voice = None
        self._initialized = False
        logger.info("[Piper] 资源已释放")

    @property
    def engine_name(self) -> str:
        return "piper"

    @property
    def is_online(self) -> bool:
        return False

    @property
    def sample_rate(self) -> int:
        return self._sample_rate_val

    # ---- 内部方法 ----

    def _resolve_model_paths(self) -> tuple[Optional[Path], Optional[Path]]:
        '''
        :brief 解析模型文件路径
        :desc 优先通过 ModelManager 获取，回退到 MODEL_PATH/piper/ 目录
        :return (model_path, config_path) 元组
        '''
        model_path = None
        config_path = None

        # 通过 ModelManager 获取
        try:
            from core.ModelManager import get_model_manager
            model_manager = get_model_manager()
            if model_manager and model_manager.is_registered("model_piper"):
                model_path = model_manager.get_model_path("model_piper", self._model_name, ".onnx")
                config_path = model_manager.get_model_path("model_piper", self._model_name, ".onnx.json")
        except Exception as e:
            logger.debug(f"[Piper] ModelManager 不可用: {e}")

        # 回退到默认目录
        if model_path is None or config_path is None:
            try:
                from config import MODEL_PATH
                model_dir = MODEL_PATH / "model_piper"
            except ImportError:
                model_dir = Path("model/model_piper")
            model_path = model_dir / f"{self._model_name}.onnx"
            config_path = model_dir / f"{self._model_name}.onnx.json"

        return model_path, config_path
