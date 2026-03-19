'''
:brief YOLOv5 模型加载器
:desc 通过 ModelManager 自动发现和管理 YOLOv5 模型

:author AI Assistant
:date 2025/01/20
:version 1.0.0
:history
    1.0.0 - 2025/01/20
        :brief 创建 YOLOv5 模型加载器
'''

import logging
from pathlib import Path
from typing import List, Optional, Tuple, Any, TYPE_CHECKING

from core.init.model import ModelLoader as BaseModelLoader

if TYPE_CHECKING:
    from core.EventBus import EventBus

logger = logging.getLogger("model.yolo")

DEFAULT_SIZE = "yolov5s"

SUPPORTED_SIZES = [
    "yolov5n",
    "yolov5s",
    "yolov5m",
    "yolov5l",
    "yolov5x",
]


class ModelLoader(BaseModelLoader):
    '''
    :brief YOLOv5 模型加载与管理器
    :desc
        支持 YOLOv5 系列模型的路径解析、验证和下载。
        模型文件存放在 src/model/model_yolo/ 目录下，
        文件名格式为 {size}.pt（如 yolov5s.pt）。
    '''

    model_name = "model_yolo"
    default_size = DEFAULT_SIZE

    def __init__(self):
        super().__init__()
        self.model_dir = Path(__file__).resolve().parent
        logger.debug(f"YOLOv5 model dir: {self.model_dir}")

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
            logger.warning(f"Unsupported YOLOv5 size '{size}', fallback to '{DEFAULT_SIZE}'")
            size = DEFAULT_SIZE

        if first_start:
            install_size, installed = self.install(size=size)
            if not installed:
                logger.error(f"Failed to install YOLOv5 model: {install_size}")
                return

            _, verified = self.verify(size=size, load=verify_by_loading)
            if not verified:
                logger.error(f"YOLOv5 model verification failed: {size}")
            return

        _, ok = self.verify(size=size, load=False)
        if not ok:
            logger.info(f"YOLOv5 model missing, attempting install: {size}")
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
            import torch
            logger.info(f"Loading model for verification: {target_size}")
            torch.hub.load(
                'ultralytics/yolov5', 'custom',
                path=str(model_path), force_reload=False,
            )
            logger.info(f"Model verified successfully: {target_size}")
            return target_size, True
        except Exception as e:
            logger.error(f"Model verification failed: {target_size}, {e}")
            return target_size, False

    def install(self, size: Optional[str] = None) -> Tuple[str, bool]:
        '''
        :brief 下载 YOLOv5 模型
        :desc 通过 torch.hub 下载预训练模型并保存到模型目录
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
            import socket
            logger.info(f"Downloading YOLOv5 model: {target_size}")
            old_timeout = socket.getdefaulttimeout()
            socket.setdefaulttimeout(30)
            try:
                model = torch.hub.load(
                    'ultralytics/yolov5', target_size,
                    force_reload=False,
                )
            finally:
                socket.setdefaulttimeout(old_timeout)
            # torch.hub.load 下载到缓存目录，需要保存到模型目录
            if hasattr(model, 'save'):
                model.save(str(model_path))
            del model
            logger.info(f"Model downloaded: {target_size}")
            return target_size, True
        except ImportError as ie:
            logger.error(f"Failed to download model {target_size}: missing dependency '{ie.name}', run: pip install {ie.name}")
            return target_size, False
        except Exception as e:
            logger.error(f"Failed to download model {target_size}: {e}")
            return target_size, False


if __name__ == "__main__":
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
