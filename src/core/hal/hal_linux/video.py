'''
:brief Linux 平台视频设备驱动
:desc
    基于 picamera2 的树莓派摄像头驱动实现。
    也支持 OpenCV 作为后备方案。

:author k1d
:date 2026/02/05
:version 1.0.0
:history
    1.0.0 - 2026/02/05
        :brief 初始版本
'''
from __future__ import annotations

import logging
import threading
from typing import Any, Dict, List, Optional, Tuple

from ..base import VideoDevice, VideoDeviceManager as BaseVideoDeviceManager, DeviceInfo

logger = logging.getLogger(__name__)

# 尝试导入 picamera2
_PICAMERA2_AVAILABLE = False
try:
    from picamera2 import Picamera2
    _PICAMERA2_AVAILABLE = True
except ImportError:
    Picamera2 = None  # type: ignore
    logger.debug("picamera2 not available, will use OpenCV fallback")

# OpenCV 作为后备
_CV2_AVAILABLE = False
try:
    import cv2
    _CV2_AVAILABLE = True
except ImportError:
    cv2 = None  # type: ignore


class Camera(VideoDevice):
    '''
    :brief Linux 平台摄像头驱动
    :desc
        优先使用 picamera2（树莓派原生），后备使用 OpenCV。
    '''
    
    def __init__(
        self,
        device_id: Any = 0,
        width: int = 640,
        height: int = 480,
        fps: int = 30
    ):
        super().__init__(device_id, width, height, fps)
        self._camera = None
        self._use_picamera = False
    
    def open(self) -> bool:
        '''
        :brief 打开摄像头
        '''
        if self._is_open:
            return True
        
        # 优先尝试 picamera2
        if _PICAMERA2_AVAILABLE and self._device_id == 0:
            try:
                self._camera = Picamera2()
                config = self._camera.create_preview_configuration(
                    main={"size": (self._width, self._height), "format": "RGB888"}
                )
                self._camera.configure(config)
                self._camera.start()
                self._use_picamera = True
                self._is_open = True
                logger.info(f"Camera opened with picamera2: {self._width}x{self._height}")
                return True
            except Exception as e:
                logger.warning(f"Failed to open with picamera2: {e}, trying OpenCV")
                self._camera = None
        
        # 后备: OpenCV
        if _CV2_AVAILABLE:
            try:
                self._camera = cv2.VideoCapture(self._device_id)
                if not self._camera.isOpened():
                    raise RuntimeError("Failed to open camera with OpenCV")
                
                self._camera.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
                self._camera.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
                self._camera.set(cv2.CAP_PROP_FPS, self._fps)
                
                self._use_picamera = False
                self._is_open = True
                logger.info(f"Camera opened with OpenCV: device={self._device_id}")
                return True
            except Exception as e:
                logger.error(f"Failed to open camera with OpenCV: {e}")
                self._camera = None
                return False
        
        logger.error("No camera backend available (picamera2 or OpenCV)")
        return False
    
    def close(self) -> None:
        '''
        :brief 关闭摄像头
        '''
        self.stop_capture()
        
        if self._camera:
            if self._use_picamera:
                self._camera.stop()
                self._camera.close()
            else:
                self._camera.release()
        
        self._camera = None
        self._is_open = False
        logger.info("Camera closed")
    
    def read(self) -> Tuple[bool, Optional[Any]]:
        '''
        :brief 读取一帧图像
        '''
        if not self._is_open or not self._camera:
            return False, None
        
        try:
            if self._use_picamera:
                frame = self._camera.capture_array()
                return True, frame
            else:
                ret, frame = self._camera.read()
                return ret, frame
        except Exception as e:
            logger.error(f"Failed to read frame: {e}")
            return False, None


class VideoDeviceManager(BaseVideoDeviceManager):
    '''
    :brief Linux 视频设备管理器
    '''
    
    @staticmethod
    def list_devices(max_check: int = 10) -> List[DeviceInfo]:
        '''
        :brief 列出所有可用视频设备
        '''
        devices = []
        
        # 检查 picamera2
        if _PICAMERA2_AVAILABLE:
            try:
                # 临时创建实例检查是否有摄像头
                cam = Picamera2()
                cam.close()
                devices.append(DeviceInfo(
                    id=0,
                    name="Raspberry Pi Camera",
                    device_type="camera",
                    extra={"backend": "picamera2"}
                ))
            except Exception as e:
                logger.debug(f"[Cleanup] 释放摄像头异常: {e}")
        
        # 检查 OpenCV 设备
        if _CV2_AVAILABLE:
            for i in range(max_check):
                cap = cv2.VideoCapture(i)
                if cap.isOpened():
                    devices.append(DeviceInfo(
                        id=i,
                        name=f"Camera {i}",
                        device_type="camera",
                        extra={"backend": "opencv"}
                    ))
                    cap.release()
        
        return devices


__all__ = ['Camera', 'VideoDeviceManager']
