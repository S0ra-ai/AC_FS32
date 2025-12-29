'''
:brief whisper 模型加载
:desc(model)
    :website https://openai.com/zh-Hans-CN/index/whisper
    :paper https://cdn.openai.com/papers/whisper.pdf
    :provider OpenAI
    :LICENSE MIT

:author k1d
:date 2025/12/29
:version 0.1.0
'''

import logging
import time
from pathlib import Path
from typing import Optional, Tuple, List

import whisper

logger = logging.getLogger("whisper-model-loader")


class ModelLoader:
    '''
    :brief Whisper 模型加载与管理器
    '''

    _SUPPORTED_SIZES = [
        "tiny",
        "base",
        "small",
        "medium",
        "large",
        "large-v2",
        "large-v3",
    ]

    def __init__(self):
        self.model_dir = Path(__file__).resolve().parent

        logger.debug(f"Whisper model dir: {self.model_dir}")

    def get_allSize(self) -> List[str]:
        '''
        :brief 获取所有支持的模型尺寸
        '''
        return self._SUPPORTED_SIZES.copy()

    def verify(
        self, size: Optional[str] = None, load: bool = False
    ) -> Tuple[str, bool]:
        '''
        :brief 验证模型文件完整性

        :return
            (size, is_valid)
        '''
        sizes = self._resolve_sizes(size)

        results = []
        for s in sizes:
            ok = self._verify_single(s, load)
            results.append((s, ok))

        # 如果只验证一个，直接返回
        return results[0] if len(results) == 1 else ("all", all(r[1] for r in results))

    def install(self, size: Optional[str] = None) -> Tuple[str, bool]:
        '''
        :brief 下载 / 安装 Whisper 模型
        '''
        sizes = self._resolve_sizes(size)

        success = True
        for s in sizes:
            ok = self._install_single(s)
            success &= ok

        return (size or "all", success)

    def _resolve_sizes(self, size: Optional[str]) -> List[str]:
        if size is None:
            return self._SUPPORTED_SIZES

        if size not in self._SUPPORTED_SIZES:
            raise ValueError(f"Unsupported model size: {size}")

        return [size]

    def _model_path(self, size: str) -> Path:
        return self.model_dir / f"{size}.pt"

    def _verify_single(self, size: str, load: bool) -> bool:
        model_path = self._model_path(size)

        if not model_path.exists():
            logger.warning(f"Model not found: {model_path}")
            return False

        if not load:
            logger.info(f"Model exists: {size}")
            return True

        # 尝试加载模型以验证完整性
        try:
            logger.info(f"Loading model for verification: {size}")
            model = whisper.load_model(size, download_root=str(self.model_dir))
            del model
            logger.info(f"Model verified successfully: {size}")
            return True
        except Exception as e:
            logger.error(f"Model verification failed: {size}, {e}")
            return False

    def _install_single(self, size: str) -> bool:
        logger.info(f"Installing Whisper model: {size}")

        try:
            start = time.time()
            model = whisper.load_model(size, download_root=str(self.model_dir))
            elapsed = time.time() - start

            logger.info(
                f"Model installed: {size}, "
                f"time={elapsed:.2f}s, "
                f"dims={model.dims}"
            )

            del model
            return True

        except Exception as e:
            logger.error(f"Failed to install model {size}: {e}")
            return False


# =========================
# CLI Entry
# =========================

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s"
    )

    loader = ModelLoader()

    try:
        loader.install()  # 下载全部模型
        loader.verify(load=True)
    except KeyboardInterrupt:
        logger.warning("Operation cancelled by user.")
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
