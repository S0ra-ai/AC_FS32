'''
:brief LiDAR 数据接收器
:desc 通过 WebSocket 接收机器人端 LiDAR 扫描数据，
      交由 SlamProcessor 处理后广播给前端客户端。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
import time
from typing import Dict

import msgpack
from fastapi import WebSocket, WebSocketDisconnect

from backend.mapping.slam_processor import slam_processor
from backend.streaming.camera_relay import camera_relay
from backend.streaming.map_broadcaster import map_broadcaster
from backend.ws.protocol import (
    WebSocketIdleTimeout,
    make_error,
    parse_json_text,
    receive_message_with_heartbeat,
    respond_to_heartbeat,
)

logger = logging.getLogger(__name__)

_VALID_SOURCE_MODES = {"real", "replay", "debug"}


class LidarReceiver:
    '''
    :brief LiDAR WebSocket 接收器
    :desc 每台机器人通过 WebSocket 上报 LiDAR 扫描帧，
          接收器解包后更新栅格地图并触发广播。
    '''

    def __init__(self) -> None:
        self._ws_connections: Dict[str, WebSocket] = {}

    async def handle_robot_ws(self, websocket: WebSocket, device_id: str) -> None:
        '''
        :brief 处理机器人端 WebSocket 连接
        :param websocket: 机器人 WebSocket
        :param device_id: 设备 ID
        '''
        await websocket.accept()
        self._ws_connections[device_id] = websocket
        logger.info("[LiDAR] 机器人已连接 device=%s", device_id)

        try:
            while True:
                message = await receive_message_with_heartbeat(websocket)
                raw = message.get("bytes")
                if raw is None:
                    text = message.get("text")
                    msg = parse_json_text(text) if text else None
                    if await respond_to_heartbeat(websocket, msg):
                        continue
                    await websocket.send_json(make_error("invalid_stream_frame", "stream endpoint expects binary msgpack frames"))
                    continue
                await self._process_frame(device_id, raw)
        except WebSocketDisconnect:
            logger.info("[LiDAR] 机器人断开连接 device=%s", device_id)
        except WebSocketIdleTimeout:
            logger.info("[LiDAR] 机器人连接空闲超时 device=%s", device_id)
        except Exception as e:
            logger.error("[LiDAR] 处理异常 device=%s: %s", device_id, e)
        finally:
            self._ws_connections.pop(device_id, None)

    async def _process_frame(self, device_id: str, raw: bytes) -> None:
        '''
        :brief 解析并处理单帧 LiDAR 数据
        :param device_id: 设备 ID
        :param raw: msgpack 编码的原始字节
        '''
        try:
            frame = msgpack.unpackb(raw, raw=False)
        except Exception as e:
            logger.warning("[LiDAR] msgpack 解码失败 device=%s: %s", device_id, e)
            return

        source_mode = frame.get("source_mode", "real")
        if source_mode not in _VALID_SOURCE_MODES:
            logger.warning("[LiDAR] 非法 source_mode device=%s source_mode=%s", device_id, source_mode)
            return

        stream = frame.get("stream", "lidar_scan" if "scan" in frame else "")
        frame_device_id = frame.get("device_id", device_id)
        if frame_device_id != device_id:
            logger.warning("[LiDAR] device_id 不匹配 path=%s frame=%s", device_id, frame_device_id)
            return

        payload = frame.get("payload", {}) if isinstance(frame.get("payload", {}), dict) else {}

        if stream == "camera_frame":
            try:
                camera_data = payload.get("data") or payload.get("jpeg") or payload.get("frame")
                camera_relay.update_frame(
                    device_id,
                    camera_data,
                    content_type=payload.get("content_type", "image/jpeg"),
                    timestamp=frame.get("timestamp", time.time()),
                    sequence=int(frame.get("sequence", 0)),
                    source_mode=source_mode,
                    width=int(payload.get("width", 0) or 0),
                    height=int(payload.get("height", 0) or 0),
                    fps=float(payload.get("fps", 0.0) or 0.0),
                    session_id=str(frame.get("session_id", "") or ""),
                )
            except (TypeError, ValueError) as e:
                logger.warning("[Camera] 相机帧无效 device=%s: %s", device_id, e)
            return

        if stream != "lidar_scan":
            logger.debug("[Stream] 已接收非建图帧 device=%s stream=%s", device_id, stream)
            return

        scan_data = payload.get("scan", frame.get("scan", {}))
        pose = payload.get("pose", frame.get("pose", {}))
        timestamp = frame.get("timestamp", time.time())
        sequence = frame.get("sequence", 0)

        if not scan_data.get("ranges"):
            return

        # 更新栅格地图
        slam_processor.process_scan(device_id, scan_data, pose)

        # 获取更新后的地图并广播
        grid = slam_processor.get_current_map(device_id)
        if grid is not None:
            metadata = {
                "device_id": device_id,
                "stream": stream,
                "timestamp": timestamp,
                "sequence": sequence,
                "source_mode": source_mode,
                "session_id": frame.get("session_id"),
                "width": grid.shape[1],
                "height": grid.shape[0],
                "resolution": slam_processor._resolution,
            }
            await map_broadcaster.broadcast_map_update(device_id, grid, metadata)


# 模块级单例
lidar_receiver = LidarReceiver()
