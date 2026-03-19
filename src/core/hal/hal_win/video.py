'''
:brief Windows 平台摄像头管理
:desc
    使用 OpenCV 作为摄像头接口，支持 Media Foundation 和 DirectShow 两种后端。
    Media Foundation 是 Windows 7 及以上版本的标准摄像头接口，推荐使用。
    DirectShow 是较旧的接口，兼容性较好，但可能不支持某些新特性。
    
:author k1d
:date 2025/12/28
:version 0.1.0
:history
    0.1.0 - 2025/12/28
        :brief First Commit
'''
try:
    import cv2
except ImportError:
    cv2 = None
import logging
from typing import List, Dict, Optional, Tuple, Any

logger = logging.getLogger(__name__)

class VideoDeviceManager:
    @staticmethod
    def list_devices(max_check: int = 10) -> List[Dict[str, Any]]:
        """
        列出可用摄像头设备
        注意：OpenCV 不直接支持获取设备名称，通常只能通过索引访问。
        Windows 上可能需要使用 DirectShow 后端。
        """
        available_devices = []
        # 简单的探测方法
        for index in range(max_check):
            cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if cap.isOpened():
                available_devices.append({
                    "id": index,
                    "name": f"Camera {index}",
                    "backend": "DSHOW"
                })
                cap.release()
        return available_devices

class Camera:
    def __init__(self, device_id: int = 0, width: int = 640, height: int = 480, fps: int = 30):
        self.device_id = device_id
        self.width = width
        self.height = height
        self.fps = fps
        self.cap: Optional[cv2.VideoCapture] = None
        self._is_open = False

    @property
    def is_open(self) -> bool:
        '''设备是否已打开'''
        return self._is_open

    def open(self) -> bool:
        if self._is_open:
            return True
        
        try:
            # 优先尝试 Media Foundation (Windows 7+ 标准 API)
            self.cap = cv2.VideoCapture(self.device_id, cv2.CAP_MSMF)
            if not self.cap.isOpened():
                logger.warning(f"Failed to open camera {self.device_id} with MSMF, trying DirectShow...")
                # 回退到 DirectShow (旧版 Windows API)
                self.cap = cv2.VideoCapture(self.device_id, cv2.CAP_DSHOW)
            
            if not self.cap.isOpened():
                logger.error(f"Failed to open camera {self.device_id} with both MSMF and DSHOW")
                return False
            
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            
            self._is_open = True
            logger.info(f"Camera {self.device_id} opened.")
            return True
        except Exception as e:
            logger.error(f"Error opening camera: {e}")
            return False

    def read(self) -> Tuple[bool, Optional[Any]]:
        """
        读取一帧
        :return: (success, frame)
        """
        if not self._is_open or self.cap is None:
            return False, None
        
        ret, frame = self.cap.read()
        return ret, frame

    def close(self):
        if self.cap:
            self.cap.release()
        self._is_open = False
        logger.info(f"Camera {self.device_id} closed.")
