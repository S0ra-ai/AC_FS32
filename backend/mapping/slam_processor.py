'''
:brief SLAM 栅格地图处理器
:desc 接收 LiDAR 扫描数据与位姿，维护每台设备的占据栅格地图。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
import math
from typing import Dict, Optional

import numpy as np

logger = logging.getLogger(__name__)

# 栅格默认参数
_DEFAULT_GRID_SIZE = 200       # 像素
_DEFAULT_RESOLUTION = 0.05    # 米/像素
_LOG_ODDS_OCC = 0.9           # 占据对数几率增量
_LOG_ODDS_FREE = -0.7         # 空闲对数几率增量
_LOG_ODDS_MAX = 5.0
_LOG_ODDS_MIN = -5.0


class SlamProcessor:
    '''
    :brief 轻量栅格 SLAM 处理器
    :desc 基于 Bresenham 射线投射的占据栅格更新算法，
          为每个 device_id 维护独立地图。
    '''

    def __init__(
        self,
        grid_size: int = _DEFAULT_GRID_SIZE,
        resolution: float = _DEFAULT_RESOLUTION,
    ) -> None:
        '''
        :brief 初始化处理器
        :param grid_size: 栅格边长（像素）
        :param resolution: 米/像素
        '''
        self._grid_size = grid_size
        self._resolution = resolution
        self._maps: Dict[str, np.ndarray] = {}

    # ── 公开接口 ────────────────────────────────────────────

    def process_scan(self, device_id: str, scan_data: dict, pose: dict) -> None:
        '''
        :brief 处理一帧 LiDAR 扫描并更新栅格地图
        :param device_id: 设备标识
        :param scan_data: 扫描数据，需包含 "ranges" (list[float]) 和
                          "angle_min" / "angle_increment" (float, 弧度)
        :param pose: 位姿 {"x": float, "y": float, "theta": float}（米 / 弧度）
        '''
        grid = self._ensure_grid(device_id)

        ranges = scan_data.get("ranges", [])
        angle_min = scan_data.get("angle_min", 0.0)
        angle_inc = scan_data.get("angle_increment", 0.0)
        max_range = scan_data.get("range_max", 10.0)

        px, py, theta = pose.get("x", 0.0), pose.get("y", 0.0), pose.get("theta", 0.0)
        ox, oy = self._world_to_grid(px, py)

        for i, r in enumerate(ranges):
            if r <= 0 or r >= max_range:
                continue
            angle = angle_min + i * angle_inc + theta
            ex = px + r * math.cos(angle)
            ey = py + r * math.sin(angle)
            gx, gy = self._world_to_grid(ex, ey)

            # Bresenham 射线：沿路径标记 free，末端标记 occupied
            for cx, cy in self._bresenham(ox, oy, gx, gy):
                if 0 <= cx < self._grid_size and 0 <= cy < self._grid_size:
                    grid[cy, cx] = np.clip(
                        grid[cy, cx] + _LOG_ODDS_FREE, _LOG_ODDS_MIN, _LOG_ODDS_MAX,
                    )
            if 0 <= gx < self._grid_size and 0 <= gy < self._grid_size:
                grid[gy, gx] = np.clip(
                    grid[gy, gx] + _LOG_ODDS_OCC, _LOG_ODDS_MIN, _LOG_ODDS_MAX,
                )

        logger.debug("[SLAM] device=%s 已处理 %d 条射线", device_id, len(ranges))

    def get_current_map(self, device_id: str) -> Optional[np.ndarray]:
        '''
        :brief 获取设备当前栅格地图
        :param device_id: 设备标识
        :return 栅格 numpy 数组，不存在时返回 None
        '''
        return self._maps.get(device_id)

    def reset_map(self, device_id: str) -> None:
        '''
        :brief 重置设备栅格地图
        :param device_id: 设备标识
        '''
        self._maps.pop(device_id, None)
        logger.info("[SLAM] device=%s 地图已重置", device_id)

    # ── 内部方法 ────────────────────────────────────────────

    def _ensure_grid(self, device_id: str) -> np.ndarray:
        '''
        :brief 获取或创建设备栅格
        :param device_id: 设备标识
        :return 栅格数组（float32）
        '''
        if device_id not in self._maps:
            self._maps[device_id] = np.zeros(
                (self._grid_size, self._grid_size), dtype=np.float32,
            )
            logger.info("[SLAM] device=%s 创建 %dx%d 栅格", device_id, self._grid_size, self._grid_size)
        return self._maps[device_id]

    def _world_to_grid(self, wx: float, wy: float) -> tuple[int, int]:
        '''
        :brief 世界坐标 → 栅格坐标（原点在栅格中心）
        :param wx: 世界 X (米)
        :param wy: 世界 Y (米)
        :return (gx, gy)
        '''
        half = self._grid_size // 2
        gx = int(wx / self._resolution) + half
        gy = int(wy / self._resolution) + half
        return gx, gy

    @staticmethod
    def _bresenham(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
        '''
        :brief Bresenham 直线算法（不含终点）
        :param x0: 起点 X
        :param y0: 起点 Y
        :param x1: 终点 X
        :param y1: 终点 Y
        :return 路径上的栅格坐标列表
        '''
        points: list[tuple[int, int]] = []
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        cx, cy = x0, y0
        while (cx, cy) != (x1, y1):
            points.append((cx, cy))
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                cx += sx
            if e2 < dx:
                err += dx
                cy += sy
        return points


# 模块级单例，供其他模块引用
slam_processor = SlamProcessor()
