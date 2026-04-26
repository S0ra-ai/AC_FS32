'''
:brief 相机帧中继缓存
:desc 保存机器人通过 msgpack stream 上报的最新真实相机帧，供后端 MJPEG 接口转发。

:author AC_FS32
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add real-frame camera relay cache
'''
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class CameraFrame:
    '''
    :brief 最新相机帧
    '''
    device_id: str
    data: bytes
    content_type: str
    timestamp: float
    sequence: int
    source_mode: str
    width: int = 0
    height: int = 0
    fps: float = 0.0
    session_id: str = ""


class CameraRelay:
    '''
    :brief 设备相机最新帧缓存
    :desc 不生成占位帧；没有真实帧时由调用方返回 unavailable/degraded。
    '''

    def __init__(self, stale_after_sec: float = 5.0) -> None:
        self._frames: Dict[str, CameraFrame] = {}
        self._stale_after_sec = stale_after_sec
        self._lock = threading.Lock()

    def update_frame(
        self,
        device_id: str,
        data: bytes,
        content_type: str = "image/jpeg",
        timestamp: Optional[float] = None,
        sequence: int = 0,
        source_mode: str = "real",
        width: int = 0,
        height: int = 0,
        fps: float = 0.0,
        session_id: str = "",
    ) -> None:
        '''
        :brief 更新设备最新相机帧
        '''
        if not data:
            raise ValueError("camera frame data is empty")
        if content_type not in {"image/jpeg", "image/jpg"}:
            raise ValueError(f"unsupported camera content_type: {content_type}")
        frame = CameraFrame(
            device_id=device_id,
            data=data,
            content_type="image/jpeg",
            timestamp=timestamp or time.time(),
            sequence=sequence,
            source_mode=source_mode,
            width=width,
            height=height,
            fps=fps,
            session_id=session_id,
        )
        with self._lock:
            self._frames[device_id] = frame

    def get_latest(self, device_id: str, allow_stale: bool = False) -> Optional[CameraFrame]:
        '''
        :brief 获取设备最新帧
        '''
        with self._lock:
            frame = self._frames.get(device_id)
        if frame is None:
            return None
        if not allow_stale and time.time() - frame.timestamp > self._stale_after_sec:
            return None
        return frame

    def get_status(self, device_id: str) -> dict:
        '''
        :brief 获取相机中继状态
        '''
        frame = self.get_latest(device_id, allow_stale=True)
        if frame is None:
            return {
                "available": False,
                "reason": "no_camera_frame",
                "source_mode": "",
            }
        age_sec = max(0.0, time.time() - frame.timestamp)
        return {
            "available": age_sec <= self._stale_after_sec,
            "reason": "" if age_sec <= self._stale_after_sec else "stale_camera_frame",
            "source_mode": frame.source_mode,
            "timestamp": frame.timestamp,
            "age_sec": age_sec,
            "sequence": frame.sequence,
            "width": frame.width,
            "height": frame.height,
            "fps": frame.fps,
            "session_id": frame.session_id,
        }


camera_relay = CameraRelay()
