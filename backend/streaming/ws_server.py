'''
:brief WebSocket 连接管理器
:desc 管理前端客户端的 WebSocket 连接，支持按设备分组广播。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
from typing import Any, Dict, List

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    '''
    :brief WebSocket 连接池管理器
    :desc 按 device_id 维护客户端 WebSocket 列表，提供广播与定向发送能力。
    '''

    def __init__(self) -> None:
        self._connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, device_id: str) -> None:
        '''
        :brief 接受并注册 WebSocket 连接
        :param websocket: 客户端 WebSocket
        :param device_id: 关联设备 ID
        '''
        await websocket.accept()
        self._connections.setdefault(device_id, []).append(websocket)
        logger.info(
            "[WS] 客户端已连接 device=%s 当前连接数=%d",
            device_id,
            len(self._connections[device_id]),
        )

    async def disconnect(self, websocket: WebSocket, device_id: str) -> None:
        '''
        :brief 移除 WebSocket 连接
        :param websocket: 客户端 WebSocket
        :param device_id: 关联设备 ID
        '''
        clients = self._connections.get(device_id, [])
        if websocket in clients:
            clients.remove(websocket)
        if not clients:
            self._connections.pop(device_id, None)
        logger.info("[WS] 客户端已断开 device=%s", device_id)

    async def broadcast(self, device_id: str, data: Any) -> None:
        '''
        :brief 向指定设备的所有客户端广播数据
        :param device_id: 目标设备 ID
        :param data: 待发送的数据（JSON 可序列化或 bytes）
        '''
        clients = self._connections.get(device_id, [])
        stale: List[WebSocket] = []
        for ws in clients:
            try:
                if isinstance(data, bytes):
                    await ws.send_bytes(data)
                else:
                    await ws.send_json(data)
            except Exception:
                stale.append(ws)

        # 清理已断开的连接
        for ws in stale:
            await self.disconnect(ws, device_id)

    async def send_to_device(self, device_id: str, data: Any) -> None:
        '''
        :brief 向设备的第一个已连接客户端发送数据
        :param device_id: 目标设备 ID
        :param data: 待发送的数据
        '''
        clients = self._connections.get(device_id, [])
        if not clients:
            logger.debug("[WS] 无可用连接 device=%s", device_id)
            return
        ws = clients[0]
        try:
            if isinstance(data, bytes):
                await ws.send_bytes(data)
            else:
                await ws.send_json(data)
        except Exception:
            await self.disconnect(ws, device_id)

    def get_client_count(self, device_id: str) -> int:
        '''
        :brief 获取设备当前客户端连接数
        :param device_id: 设备 ID
        :return 连接数
        '''
        return len(self._connections.get(device_id, []))


# 模块级单例
connection_manager = ConnectionManager()
