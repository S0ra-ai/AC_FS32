'''
:brief Whisper 模型加载
:desc
    OpenAI Whisper 语音识别模型的加载和管理。
    :website https://openai.com/zh-Hans-CN/index/whisper
    :paper https://cdn.openai.com/papers/whisper.pdf
    :provider OpenAI
    :LICENSE MIT

:author k1d
:date 2025/12/29
:version 0.1.1
:history
    0.1.1 - 2026/03/20
        :brief _resolve_sizes(None) 改为仅检查 default_size，避免误报
    0.1.0 - 2025/12/29
        :brief 初始版本
'''

import logging
import time
from pathlib import Path
from typing import Optional, Tuple, List, Any

try:
    import whisper
except ImportError:
    whisper = None

from core.init.model import ModelLoader as BaseModelLoader

logger = logging.getLogger("whisper-model-loader")
DEFAULT_SIZE = "base"
try:
    from core.pub.event import ExternalErrorEvent
except Exception:
    ExternalErrorEvent = None  # type: ignore


class ModelLoader(BaseModelLoader):
    '''
    :brief Whisper 模型加载与管理器
    '''
    
    # 类属性：模型标识和默认配置
    model_name = "model_whisper"
    default_size = DEFAULT_SIZE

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
        super().__init__()
        self.model_dir = Path(__file__).resolve().parent

        logger.debug(f"Whisper model dir: {self.model_dir}")

    def get_allSizes(self) -> List[str]:
        '''
        :brief 获取所有支持的模型尺寸
        '''
        return self._SUPPORTED_SIZES.copy()
    
    def initialize(
        self,
        *,
        first_start: bool,
        default_size: Optional[str],
        verify_by_loading: bool,
        event_bus: Optional[Any] = None,
    ) -> None:
        '''
        :brief 实现模型初始化接口
        '''
        initialize_whisper_model(
            first_start=first_start,
            default_size=default_size,
            verify_by_loading=verify_by_loading,
            event_bus=event_bus,
        )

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
            return [self.default_size] if self.default_size else self._SUPPORTED_SIZES

        if size not in self._SUPPORTED_SIZES:
            raise ValueError(f"Unsupported model size: {size}")

        return [size]

    def _model_path(self, size: str) -> Path:
        assert self.model_dir is not None  # 在 __init__ 中已初始化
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


def _pick_size(loader: ModelLoader, desired: Optional[str]) -> str:
    '''
    :brief 确定要使用的模型尺寸，必要时回退到默认值
    '''
    available = loader.get_allSizes()
    fallback = desired or DEFAULT_SIZE

    if fallback not in available:
        fallback = DEFAULT_SIZE if DEFAULT_SIZE in available else available[0]
        if desired:
            logger.warning(
                f"Unsupported Whisper size '{desired}', fallback to '{fallback}'."
            )
    return fallback


def initialize_whisper_model(
    first_start: bool,
    default_size: Optional[str],
    verify_by_loading: bool,
    event_bus: Optional[Any] = None,
) -> None:
    '''
    :brief 提供给核心初始化流程的注册入口
    '''
    loader = ModelLoader()
    size = _pick_size(loader, default_size)

    if first_start:
        install_size, installed = loader.install(size=size)
        if not installed:
            logger.error(f"Failed to install Whisper model: {install_size}")
            _publish_external_error(
                event_bus,
                message="Whisper model install failed",
                detail=f"size={install_size}",
            )
            return

        _, verified = loader.verify(size=size, load=verify_by_loading)
        if not verified:
            logger.error(f"Whisper model verification failed: {size}")
            _publish_external_error(
                event_bus,
                message="Whisper model verification failed",
                detail=f"size={size}, load={verify_by_loading}",
            )
        return

    _, ok = loader.verify(size=size, load=False)
    if not ok:
        logger.info(f"Whisper model missing, installing: {size}")
        loader.install(size=size)
        _, verified = loader.verify(size=size, load=False)
        if not verified:
            logger.error(f"Whisper model verification failed after install: {size}")
            _publish_external_error(
                event_bus,
                message="Whisper model verify-after-install failed",
                detail=f"size={size}",
            )


def _publish_external_error(event_bus: Optional[Any], message: str, detail: str) -> None:
    '''
    :brief 发布外部错误事件
    '''
    if event_bus and ExternalErrorEvent:
        try:
            event_bus.publish(
                ExternalErrorEvent(
                    source="model_whisper",
                    message=message,
                    detail=detail,
                    provider="whisper",
                )
            )
        except Exception:
            logger.exception("Failed to publish ExternalErrorEvent")


# 保持向后兼容的手动注册方式（可选）
# 新的自动扫描机制会自动发现并注册继承 ModelLoader 的类
# 如果需要手动注册，可以取消下面的注释
# try:
#     from core.init.model import register_model
#     register_model(
#         name="model_whisper",
#         initializer=initialize_whisper_model,
#         default_size=DEFAULT_SIZE,
#     )
# except ImportError:
#     logger.debug("core.init.model not available; skip auto-registration.")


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
