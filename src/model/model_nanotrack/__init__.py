'''
:brief NanoTrack 目标跟踪模型加载器
:desc 管理 NanoTrack ONNX 模型（backbone + head），用于实时目标跟踪

:author AI
:date 2026/03/18
:version 1.1.0
:history
    1.1.0 - 2026/03/20
        :brief 修复模型下载地址，切换至 HonglinChu/SiamTrackers 官方仓库
    1.0.0 - 2026/03/18
        :brief 初始版本
'''

import logging
from pathlib import Path
from typing import List, Optional, Tuple, TYPE_CHECKING

from core.init.model import ModelLoader as BaseModelLoader

if TYPE_CHECKING:
    from core.EventBus import EventBus

logger = logging.getLogger("model.nanotrack")

DEFAULT_SIZE = "sim"
SUPPORTED_SIZES = ["sim"]

# NanoTrack ONNX model download URLs (HonglinChu/SiamTrackers 官方仓库)
DOWNLOAD_URLS = {
    "backbone": "https://raw.githubusercontent.com/HonglinChu/SiamTrackers/master/NanoTrack/models/nanotrackv1/nanotrack_backbone_sim.onnx",
    "head": "https://raw.githubusercontent.com/HonglinChu/SiamTrackers/master/NanoTrack/models/nanotrackv1/nanotrack_head_sim.onnx",
}

# Expected model files for each size
MODEL_FILES = {
    "sim": ["nanotrack_backbone_sim.onnx", "nanotrack_head_sim.onnx"],
}


class ModelLoader(BaseModelLoader):
    '''
    :brief NanoTrack 模型加载与管理器
    :desc
        管理 NanoTrack 目标跟踪模型的路径解析、验证和下载。
        NanoTrack 需要两个 ONNX 模型文件：backbone 和 head。
        模型文件存放在 src/model/model_nanotrack/ 目录下。
    '''

    model_name = "model_nanotrack"
    default_size = DEFAULT_SIZE

    def __init__(self):
        super().__init__()
        self.model_dir = Path(__file__).resolve().parent
        logger.debug(f"NanoTrack model dir: {self.model_dir}")

    def get_allSizes(self) -> List[str]:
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
        :brief 初始化 NanoTrack 模型
        '''
        size = default_size or DEFAULT_SIZE
        if size not in SUPPORTED_SIZES:
            logger.warning(f"Unsupported NanoTrack size '{size}', fallback to '{DEFAULT_SIZE}'")
            size = DEFAULT_SIZE

        if first_start:
            install_size, installed = self.install(size=size)
            if not installed:
                logger.error(f"Failed to install NanoTrack model: {install_size}")
                return
            _, verified = self.verify(size=size, load=verify_by_loading)
            if not verified:
                logger.error(f"NanoTrack model verification failed: {size}")
            return

        _, ok = self.verify(size=size, load=False)
        if not ok:
            logger.info(f"NanoTrack model missing, attempting install: {size}")
            self.install(size=size)

    def verify(
        self, size: Optional[str] = None, load: bool = False
    ) -> Tuple[str, bool]:
        '''
        :brief 验证 NanoTrack 模型文件完整性
        '''
        target_size = size or DEFAULT_SIZE
        files = MODEL_FILES.get(target_size, [])

        for fname in files:
            fpath = self.model_dir / fname
            if not fpath.exists():
                logger.warning(f"Model file not found: {fpath}")
                return target_size, False
            if fpath.stat().st_size == 0:
                logger.warning(f"Model file is empty: {fpath}")
                return target_size, False

        if not load:
            logger.info(f"NanoTrack model files exist: {target_size}")
            return target_size, True

        try:
            import cv2
            backbone_path = str(self.model_dir / "nanotrack_backbone_sim.onnx")
            head_path = str(self.model_dir / "nanotrack_head_sim.onnx")
            params = cv2.TrackerNano.Params()
            params.backbone = backbone_path
            params.neckhead = head_path
            tracker = cv2.TrackerNano.create(params)
            del tracker
            logger.info(f"NanoTrack model verified via loading: {target_size}")
            return target_size, True
        except Exception as e:
            logger.error(f"NanoTrack model load verification failed: {e}")
            return target_size, False

    def install(self, size: Optional[str] = None) -> Tuple[str, bool]:
        '''
        :brief 下载 NanoTrack ONNX 模型
        '''
        target_size = size or DEFAULT_SIZE
        files = MODEL_FILES.get(target_size, [])
        all_exist = all((self.model_dir / f).exists() and (self.model_dir / f).stat().st_size > 0 for f in files)

        if all_exist:
            logger.info(f"NanoTrack model already exists: {target_size}")
            return target_size, True

        try:
            import urllib.request
            self.model_dir.mkdir(parents=True, exist_ok=True)

            for key, url in DOWNLOAD_URLS.items():
                fname = f"nanotrack_{key}_sim.onnx"
                fpath = self.model_dir / fname
                if fpath.exists() and fpath.stat().st_size > 0:
                    logger.debug(f"Already exists: {fname}")
                    continue
                logger.info(f"Downloading NanoTrack {key}: {url}")
                urllib.request.urlretrieve(url, str(fpath))
                logger.info(f"Downloaded: {fname} ({fpath.stat().st_size} bytes)")

            return target_size, True
        except Exception as e:
            logger.error(f"Failed to download NanoTrack model: {e}")
            return target_size, False

    def get_backbone_path(self) -> Optional[Path]:
        '''
        :brief 获取 backbone 模型路径
        '''
        p = self.model_dir / "nanotrack_backbone_sim.onnx"
        return p if p.exists() else None

    def get_head_path(self) -> Optional[Path]:
        '''
        :brief 获取 head 模型路径
        '''
        p = self.model_dir / "nanotrack_head_sim.onnx"
        return p if p.exists() else None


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
