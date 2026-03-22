'''
:brief YOLOv8 模型加载器
:desc 通过 ModelManager 自动发现和管理 YOLOv8 模型

:author AI Assistant
:date 2025/01/20
:version 2.0.0
:history
    2.0.0 - 2026/03/22
        :brief YOLOv5 → YOLOv8 迁移 (issue #19)
    1.1.0 - 2026/03/20
        :brief install() 改用直接下载 .pt 文件，避免 torch.hub.load 依赖问题
    1.0.0 - 2025/01/20
        :brief 创建 YOLOv5 模型加载器
'''

from pathlib import Path
from typing import List, Optional, Tuple, Any, TYPE_CHECKING

from sub.logger import Logger
from core.init.model import ModelLoader as BaseModelLoader

if TYPE_CHECKING:
    from core.EventBus import EventBus

logger = Logger.get_logger("model.yolo")

DEFAULT_SIZE = "yolov8s"

SUPPORTED_SIZES = [
    "yolov8n",
    "yolov8s",
    "yolov8m",
    "yolov8l",
    "yolov8x",
]

# YOLOv8 官方模型下载地址
YOLOV8_RELEASE_URL = "https://github.com/ultralytics/assets/releases/download/v0.0.0"


class ModelLoader(BaseModelLoader):
    '''
    :brief YOLOv8 模型加载与管理器
    :desc
        支持 YOLOv8 系列模型的路径解析、验证和下载。
        模型文件存放在 src/model/model_yolo/ 目录下，
        文件名格式为 {size}.pt（如 yolov8s.pt）。
    '''

    model_name = "model_yolo"
    default_size = DEFAULT_SIZE

    def __init__(self):
        super().__init__()
        self.model_dir = Path(__file__).resolve().parent
        logger.debug(f"YOLOv8 model dir: {self.model_dir}")

    def get_allSizes(self) -> List[str]:
        '''
        :brief 获取所有支持的模型尺寸
        '''
        return SUPPORTED_SIZES.copy()

    def initialize(
        self,
        *,
        first_start: bool,
        default_size: Optional[str],
        verify_by_loading: bool,
        event_bus: Optional["EventBus"] = None,
    ) -> None:
        '''
        :brief 实现模型初始化接口
        :desc
            首次启动时尝试安装模型并验证；
            非首次启动时仅验证模型文件是否存在。
        '''
        size = default_size or DEFAULT_SIZE
        if size not in SUPPORTED_SIZES:
            logger.warning(f"Unsupported YOLOv8 size '{size}', fallback to '{DEFAULT_SIZE}'")
            size = DEFAULT_SIZE

        if first_start:
            install_size, installed = self.install(size=size)
            if not installed:
                logger.error(f"Failed to install YOLOv8 model: {install_size}")
                return

            _, verified = self.verify(size=size, load=verify_by_loading)
            if not verified:
                logger.error(f"YOLOv8 model verification failed: {size}")
            return

        _, ok = self.verify(size=size, load=False)
        if not ok:
            logger.info(f"YOLOv8 model missing, attempting install: {size}")
            self.install(size=size)

    def verify(
        self, size: Optional[str] = None, load: bool = False
    ) -> Tuple[str, bool]:
        '''
        :brief 验证模型文件完整性
        :param size: 模型尺寸，None 则验证默认尺寸
        :param load: 是否通过加载模型来验证
        :return: (模型尺寸, 是否有效)
        '''
        target_size = size or DEFAULT_SIZE
        model_path = self.model_dir / f"{target_size}.pt"

        if not model_path.exists():
            logger.warning(f"Model not found: {model_path}")
            return target_size, False

        if not load:
            logger.info(f"Model exists: {target_size}")
            return target_size, True

        try:
            from ultralytics import YOLO
            logger.info(f"Loading model for verification: {target_size}")
            YOLO(str(model_path))
            logger.info(f"Model verified successfully: {target_size}")
            return target_size, True
        except Exception as e:
            logger.error(f"Model verification failed: {target_size}, {e}")
            return target_size, False

    def install(self, size: Optional[str] = None) -> Tuple[str, bool]:
        '''
        :brief 下载 YOLOv8 模型
        :desc 直接从 GitHub Release 下载 .pt 权重文件到模型目录
        :param size: 模型尺寸，None 则下载默认尺寸
        :return: (模型尺寸, 是否成功)
        '''
        target_size = size or DEFAULT_SIZE
        model_path = self.model_dir / f"{target_size}.pt"

        if model_path.exists():
            logger.info(f"Model already exists: {model_path}")
            return target_size, True

        try:
            import torch
            url = f"{YOLOV8_RELEASE_URL}/{target_size}.pt"
            logger.info(f"Downloading YOLOv8 model: {url}")
            torch.hub.download_url_to_file(url, str(model_path))
            logger.info(f"Model saved to: {model_path}")
            return target_size, True
        except Exception as e:
            logger.error(f"Failed to download model {target_size}: {e}")
            if model_path.exists():
                model_path.unlink()
            return target_size, False


if __name__ == "__main__":
    import logging
    logging.basicConfig(
        level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s"
    )

    loader = ModelLoader()
    try:
        loader.install()
        loader.verify(load=False)
    except KeyboardInterrupt:
        logger.warning("Operation cancelled by user.")
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
