'''
:brief Whisper 离线语音识别提供者
:desc 基于 OpenAI Whisper 模型的离线 ASR 实现，
      从原 VoiceRecognition 模块提取模型加载、音频增强、VAD 和转录逻辑

:author AI
:date 2026/03/18
:version 1.1.0
:history
    1.1.0 - 2026/05/19
        :brief 修复Whisper幻觉和OpenCC路径Bug
        :details 新增RMS静音检测、幻觉过滤、修改temperature参数、修正OpenCC路径t2s.json->t2s
    1.0.0 - 2026/03/18
        :brief 初始版本，从 voice_recognition/__init__.py 提取 Whisper 相关逻辑
'''
from __future__ import annotations

import time
from typing import Optional

import numpy as np

from .base import ASRProvider, ASRResult
from sub.logger import Logger

logger = Logger.get_logger("WhisperProvider")

# 可选依赖
try:
    import torch
    import whisper
    import librosa
    import scipy
    import opencc
    _WHISPER_DEPS_AVAILABLE = True
except ImportError as _e:
    _WHISPER_DEPS_AVAILABLE = False
    _WHISPER_DEPS_ERROR = str(_e)
    logger.debug(f"[Deps] Whisper 依赖不可用 (torch/whisper/librosa/scipy/opencc)，离线 ASR 将禁用: {_e}")


class WhisperASRProvider(ASRProvider):
    '''
    :brief Whisper 离线 ASR 提供者
    :desc 使用 OpenAI Whisper 模型进行离线语音识别，
          支持音频增强（归一化、高通滤波、预加重）、
          VAD 语音活动检测和繁简转换
    '''

    def __init__(self, config: dict):
        '''
        :brief 构造函数
        :param config: 配置字典，支持以下键：
            - model_size: 模型大小 (tiny/base/small/medium/large)
            - device: 计算设备 (cpu/cuda)
            - language: 语言代码 (zh/en/auto)
            - sample_rate: 采样率
            - audio_enhancement_enabled: 是否启用音频增强
            - vad_enabled: 是否启用 VAD
        '''
        super().__init__(config)
        self._model = None
        self._model_size: str = config.get("model_size", "base")
        self._device: str = config.get("device", "cpu")
        self._language: str = config.get("language", "zh")
        self._sample_rate: int = config.get("sample_rate", 16000)
        self._audio_enhancement_enabled: bool = config.get("audio_enhancement_enabled", True)
        self._vad_enabled: bool = config.get("vad_enabled", True)

        # 流式识别缓冲（Whisper 不支持真正的流式，此处模拟累积）
        self._stream_buffer: list[bytes] = []
        self._streaming: bool = False

    def initialize(self) -> bool:
        '''
        :brief 初始化 Whisper 模型
        :desc 检查依赖、自动回退 CUDA→CPU、通过 ModelManager 获取模型路径后加载模型
        :return 是否初始化成功
        '''
        if not _WHISPER_DEPS_AVAILABLE:
            logger.error(f"[Whisper] 依赖不可用: {_WHISPER_DEPS_ERROR}")
            return False

        try:
            # CUDA 不可用时回退到 CPU
            if self._device == "cuda" and not torch.cuda.is_available():
                logger.warning("[Whisper] CUDA 不可用，回退到 CPU")
                self._device = "cpu"

            # 通过 ModelManager 获取模型路径
            model_dir = None
            try:
                from core.ModelManager import get_model_manager
                model_manager = get_model_manager()
                if model_manager:
                    model_path = model_manager.get_model_path("model_whisper", self._model_size)
                    if model_path and model_path.exists():
                        model_dir = str(model_path.parent)
            except Exception as e:
                logger.debug(f"[Whisper] ModelManager 不可用: {e}")

            logger.info(f"[Whisper] 加载模型: size={self._model_size}, device={self._device}")
            start_time = time.time()
            self._model = whisper.load_model(
                self._model_size,
                device=self._device,
                download_root=model_dir
            )
            load_time = time.time() - start_time
            logger.info(f"[Whisper] 模型加载完成: {load_time:.2f}s")

            self._initialized = True
            return True

        except Exception as e:
            logger.error(f"[Whisper] 模型加载失败: {e}")
            self._initialized = False
            return False

    def recognize(self, audio_data: bytes, sample_rate: int = 16000) -> Optional[ASRResult]:
        '''
        :brief 识别音频数据
        :desc 对 PCM float32 音频进行增强、VAD 和 Whisper 转录
        :param audio_data: PCM float32 音频字节
        :param sample_rate: 采样率
        :return 识别结果
        '''
        if not self._initialized or self._model is None:
            logger.error("[Whisper] 模型未初始化")
            return None

        try:
            audio_np = np.frombuffer(audio_data, dtype=np.float32)

            if self._audio_enhancement_enabled:
                audio_np = self._enhance_audio(audio_np, sample_rate)

            if self._vad_enabled:
                audio_np = self._voice_activity_detection(audio_np, sample_rate)

            if len(audio_np) == 0:
                logger.debug("[Whisper] 音频为空，跳过")
                return None

            # 至少 1 秒有效音频
            min_samples = sample_rate
            if len(audio_np) < min_samples:
                logger.debug(f"[Whisper] 音频过短: {len(audio_np)} < {min_samples}")
                return None

            result = self._transcribe(audio_np)
            return result

        except Exception as e:
            logger.error(f"[Whisper] 识别错误: {e}")
            return None

    def start_stream(self) -> bool:
        '''
        :brief 启动模拟流式识别
        :desc Whisper 不支持真正的流式，此处累积音频块后统一转录
        :return 是否成功
        '''
        self._stream_buffer = []
        self._streaming = True
        logger.debug("[Whisper] 流式模式启动（累积模式）")
        return True

    def feed_audio(self, chunk: bytes) -> Optional[ASRResult]:
        '''
        :brief 送入音频块
        :desc 累积音频数据，Whisper 模式下不返回中间结果
        :param chunk: 音频数据块
        :return 始终返回 None（Whisper 不支持中间结果）
        '''
        if self._streaming:
            self._stream_buffer.append(chunk)
        return None

    def stop_stream(self) -> Optional[ASRResult]:
        '''
        :brief 停止流式识别，对累积音频进行转录
        :return 最终识别结果
        '''
        self._streaming = False
        if not self._stream_buffer:
            return None

        audio_data = b''.join(self._stream_buffer)
        self._stream_buffer = []
        return self.recognize(audio_data, self._sample_rate)

    def shutdown(self) -> None:
        '''
        :brief 释放 Whisper 模型资源
        '''
        if self._model is not None:
            del self._model
            self._model = None
            if _WHISPER_DEPS_AVAILABLE and self._device == "cuda":
                try:
                    torch.cuda.empty_cache()
                except Exception as e:
                    logger.debug(f"[Cleanup] 清理 CUDA 缓存异常: {e}")
        self._initialized = False
        self._streaming = False
        self._stream_buffer = []
        logger.info("[Whisper] 资源已释放")

    @property
    def provider_name(self) -> str:
        return "whisper"

    @property
    def is_online(self) -> bool:
        return False

    # ---- 内部方法（从 VoiceRecognition 提取） ----

    def _enhance_audio(self, audio_data: np.ndarray, sample_rate: int) -> np.ndarray:
        '''
        :brief 音频增强
        :desc 归一化 → 高通滤波(80Hz) → 预加重(0.97)
        :param audio_data: 原始音频 (np.ndarray float32)
        :param sample_rate: 采样率
        :return 增强后音频
        '''
        try:
            audio_data = librosa.util.normalize(audio_data).astype(np.float32)

            nyquist = 0.5 * sample_rate
            normal_cutoff = 80 / nyquist
            b, a = scipy.signal.butter(4, normal_cutoff, btype='high', analog=False)
            audio_data = scipy.signal.filtfilt(b, a, audio_data).astype(np.float32)

            pre_emphasis = 0.97
            audio_data = np.append(
                audio_data[0],
                audio_data[1:] - pre_emphasis * audio_data[:-1]
            ).astype(np.float32)

            return audio_data
        except Exception as e:
            logger.warning(f"[Whisper] 音频增强失败: {e}")
            return audio_data

    def _voice_activity_detection(self, audio_data: np.ndarray, sample_rate: int) -> np.ndarray:
        '''
        :brief 语音活动检测
        :desc 基于 RMS 能量检测语音段，去除静音
        :param audio_data: 音频数据
        :param sample_rate: 采样率
        :return 仅包含语音的音频片段
        '''
        try:
            frame_length = int(0.025 * sample_rate)
            hop_length = int(0.010 * sample_rate)

            rms = librosa.feature.rms(
                y=audio_data, frame_length=frame_length, hop_length=hop_length
            )[0]
            energy_threshold = 0.01

            voice_frames = rms > energy_threshold
            if not np.any(voice_frames):
                return np.array([], dtype=np.float32)

            voice_indices = np.where(voice_frames)[0]
            start_sample = voice_indices[0] * hop_length
            end_sample = min((voice_indices[-1] + 1) * hop_length, len(audio_data))

            return audio_data[start_sample:end_sample].astype(np.float32)
        except Exception as e:
            logger.warning(f"[Whisper] VAD 失败: {e}")
            return audio_data.astype(np.float32)

    def _transcribe(self, audio_data: np.ndarray) -> Optional[ASRResult]:
        '''
        :brief Whisper 转录
        :desc 调用 whisper.transcribe 并将结果转换为简体中文
        :param audio_data: 预处理后的音频数据
        :return ASRResult 或 None
        '''
        if self._model is None:
            return None

        try:
            language = self._language

            # 静音检测: RMS 能量过低则直接返回,避免 Whisper 幻觉
            rms = float(np.sqrt(np.mean(audio_data ** 2)))
            if rms < 0.01:
                logger.debug(f"[Whisper] 跳过静音段 (RMS={rms:.4f})")
                return None

            result = self._model.transcribe(
                audio_data,
                language=language if language != "auto" else None,
                fp16=(self._device == "cuda"),
                temperature=(0.0, 0.2, 0.4),
                best_of=1,
                beam_size=5,
                condition_on_previous_text=False
            )

            text = str(result["text"]).strip()

            # 幻觉检测
            if self._is_hallucination(text):
                logger.warning(f"[Whisper] 检测到幻觉输出,已丢弃: '{text[:60]}...'")
                return None

            simplified_text = self._convert_to_simplified(text)

            if not simplified_text:
                return None

            return ASRResult(
                text=simplified_text,
                confidence=0.0,
                language=result.get("language", "unknown"),
                is_final=True
            )

        except RuntimeError as e:
            if "size of tensor a" in str(e) and "must match" in str(e):
                logger.warning("[Whisper] 跳过: 张量尺寸不匹配")
                return None
            logger.error(f"[Whisper] 转录错误: {e}")
            return None
        except Exception as e:
            logger.error(f"[Whisper] 转录错误: {e}")
            return None

    def _is_hallucination(self, text: str) -> bool:
        '''
        :brief 检测 Whisper 幻觉输出
        :desc 通过重复模式和异常长度判断是否为幻觉
        :param text: 转录文本
        :return True 表示是幻觉
        '''
        if not text:
            return False
        # 超长文本(正常单句不超过200字)
        if len(text) > 200:
            return True
        # 检测重复短语: 将文本按标点分段,相同段出现3次以上视为幻觉
        import re
        segments = [s.strip() for s in re.split(r'[，。！？,\.!\?]', text) if s.strip()]
        if len(segments) >= 3:
            from collections import Counter
            counts = Counter(segments)
            for seg, cnt in counts.items():
                if cnt >= 3 and len(seg) >= 2:
                    return True
        # 纯标点/特殊字符
        cleaned = re.sub(r'[\s，。！？,\.!\?\-—…\u3000]', '', text)
        if not cleaned:
            return True
        return False

    def _convert_to_simplified(self, text: str) -> str:
        '''
        :brief 繁体转简体
        :param text: 原始文本
        :return 简体中文文本
        '''
        try:
            converter = opencc.OpenCC('t2s')
            return converter.convert(text)
        except Exception as e:
            logger.warning(f"[Whisper] OpenCC 转换失败: {e}")
            return text
