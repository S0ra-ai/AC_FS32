'''
:brief 地图广播器
:desc 将栅格地图压缩后通过 ConnectionManager 推送给前端客户端。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import io
import logging
import zlib
from typing import Any, Dict

import numpy as np

from backend.streaming.ws_server import connection_manager

logger = logging.getLogger(__name__)


class MapBroadcaster:
    '''
    :brief 地图实时广播服务
    :desc 将 numpy 栅格压缩为 zlib 字节流并附加元数据，
          经 ConnectionManager 推送至前端。
    '''

    async def broadcast_map_update(
        self,
        device_id: str,
        grid_data: np.ndarray,
        metadata: Dict[str, Any],
    ) -> None:
        '''
        :brief 广播地图更新
        :param device_id: 设备 ID
        :param grid_data: numpy 栅格数组
        :param metadata: 附加元数据 (width, height, resolution 等)
        '''
        if connection_manager.get_client_count(device_id) == 0:
            return

        payload = self._compress_grid(grid_data, metadata)
        await connection_manager.broadcast(device_id, payload)
        logger.debug("[Broadcast] 已广播地图 device=%s size=%d bytes", device_id, len(payload))

    @staticmethod
    def _compress_grid(grid: np.ndarray, metadata: Dict[str, Any]) -> bytes:
        '''
        :brief 压缩栅格数据为紧凑二进制格式
        :param grid: float32 栅格数组
        :param metadata: 元数据字典
        :return 压缩后的字节流

        :desc 二进制格式：
            [4B magic "MAP\x00"] [4B width LE] [4B height LE]
            [4B resolution IEEE754] [zlib compressed uint8 grid]
        '''
        import struct

        # 将 log-odds 转换为 uint8 (0=free, 128=unknown, 255=occupied)
        sigmoid = 1.0 / (1.0 + np.exp(-grid))
        pixels = (sigmoid * 255).astype(np.uint8)

        compressed = zlib.compress(pixels.tobytes(), level=6)

        width = metadata.get("width", grid.shape[1])
        height = metadata.get("height", grid.shape[0])
        resolution = metadata.get("resolution", 0.05)

        header = struct.pack("<4sIIf", b"MAP\x00", width, height, resolution)
        return header + compressed


# 模块级单例
map_broadcaster = MapBroadcaster()
