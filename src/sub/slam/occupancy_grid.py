'''
:brief 2D 占据栅格地图
:desc
    基于 numpy 的 2D 占据栅格实现，采用 log-odds 表示法。
    支持 Bresenham 光线投射更新和概率化输出。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

import logging
import math
from typing import List, Tuple, Optional

logger = logging.getLogger(__name__)

try:
    import numpy as np
except ImportError:
    np = None
    logging.getLogger(__name__).warning("numpy 未安装，OccupancyGrid 不可用")


class OccupancyGrid:
    '''
    :brief 2D 占据栅格地图
    :desc
        使用 log-odds 表示法维护栅格状态。
        log-odds = 0 表示未知（p=0.5），正值表示占据，负值表示空闲。
        通过 Bresenham 光线投射从机器人位姿到扫描端点更新栅格。
    '''

    def __init__(
        self,
        width: int = 200,
        height: int = 200,
        resolution: float = 0.05,
        origin_x: float = -5.0,
        origin_y: float = -5.0,
    ):
        '''
        :brief 初始化占据栅格
        :param width: 栅格宽度（格数）
        :param height: 栅格高度（格数）
        :param resolution: 分辨率（米/格）
        :param origin_x: 栅格原点在世界坐标系中的 X 坐标 (m)
        :param origin_y: 栅格原点在世界坐标系中的 Y 坐标 (m)
        '''
        self._width = width
        self._height = height
        self._resolution = resolution
        self._origin_x = origin_x
        self._origin_y = origin_y

        # log-odds 栅格，初始化为 0（未知，概率 0.5）
        self._grid = np.zeros((height, width), dtype=np.float64)

        # 传感器 log-odds 增量（默认值）
        self._l_hit = math.log(0.9 / 0.1)    # ≈ 2.197
        self._l_miss = math.log(0.3 / 0.7)   # ≈ -0.847

        # log-odds 饱和限幅
        self._l_min = -5.0
        self._l_max = 5.0

        # 传感器量程
        self._max_range = 8.0
        self._min_range = 0.1

    # ============ 配置 ============

    def set_sensor_params(
        self,
        hit_prob: float = 0.9,
        miss_prob: float = 0.3,
        max_range: float = 8.0,
        min_range: float = 0.1,
    ) -> None:
        '''
        :brief 设置传感器模型参数
        :param hit_prob: 占据概率（扫描端点命中时）
        :param miss_prob: 占据概率（光线穿过时）
        :param max_range: 传感器最大量程 (m)
        :param min_range: 传感器最小量程 (m)
        '''
        self._l_hit = math.log(hit_prob / (1.0 - hit_prob))
        self._l_miss = math.log(miss_prob / (1.0 - miss_prob))
        self._max_range = max_range
        self._min_range = min_range

    # ============ 坐标变换 ============

    def world_to_grid(self, x: float, y: float) -> Tuple[int, int]:
        '''
        :brief 世界坐标转栅格坐标
        :param x: 世界 X (m)
        :param y: 世界 Y (m)
        :return: (gx, gy) 栅格列、行索引
        '''
        gx = int(round((x - self._origin_x) / self._resolution))
        gy = int(round((y - self._origin_y) / self._resolution))
        return gx, gy

    def grid_to_world(self, gx: int, gy: int) -> Tuple[float, float]:
        '''
        :brief 栅格坐标转世界坐标
        :param gx: 栅格列索引
        :param gy: 栅格行索引
        :return: (x, y) 世界坐标 (m)
        '''
        x = gx * self._resolution + self._origin_x
        y = gy * self._resolution + self._origin_y
        return x, y

    def _in_bounds(self, gx: int, gy: int) -> bool:
        '''
        :brief 检查栅格坐标是否在边界内
        '''
        return 0 <= gx < self._width and 0 <= gy < self._height

    # ============ Bresenham 光线投射 ============

    @staticmethod
    def _bresenham(x0: int, y0: int, x1: int, y1: int) -> List[Tuple[int, int]]:
        '''
        :brief Bresenham 直线光栅化
        :param x0: 起点列
        :param y0: 起点行
        :param x1: 终点列
        :param y1: 终点行
        :return: 直线经过的所有栅格坐标列表
        '''
        cells: List[Tuple[int, int]] = []
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy

        while True:
            cells.append((x0, y0))
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy
        return cells

    # ============ 地图更新 ============

    def update_from_scan(
        self,
        robot_x: float,
        robot_y: float,
        robot_yaw: float,
        scan_points: List,
    ) -> int:
        '''
        :brief 根据一帧激光扫描更新栅格
        :param robot_x: 机器人世界 X (m)
        :param robot_y: 机器人世界 Y (m)
        :param robot_yaw: 机器人航向角 (rad)
        :param scan_points: 扫描点列表，每项为 (angle_rad, distance_m[, quality])
        :return: 本次更新的栅格数量
        '''
        if not scan_points:
            return 0

        rx, ry = self.world_to_grid(robot_x, robot_y)
        if not self._in_bounds(rx, ry):
            return 0

        updated_count = 0

        for point in scan_points:
            angle = point[0]
            distance = point[1]

            if distance < self._min_range or distance > self._max_range:
                continue

            # 扫描端点的世界坐标
            world_angle = robot_yaw + angle
            end_x = robot_x + distance * math.cos(world_angle)
            end_y = robot_y + distance * math.sin(world_angle)

            ex, ey = self.world_to_grid(end_x, end_y)

            # Bresenham 光线投射
            cells = self._bresenham(rx, ry, ex, ey)

            # 光线穿过的栅格标记为空闲（不含端点）
            for gx, gy in cells[:-1]:
                if self._in_bounds(gx, gy):
                    self._grid[gy, gx] += self._l_miss
                    self._grid[gy, gx] = np.clip(
                        self._grid[gy, gx], self._l_min, self._l_max
                    )
                    updated_count += 1

            # 端点标记为占据
            if self._in_bounds(ex, ey):
                self._grid[ey, ex] += self._l_hit
                self._grid[ey, ex] = np.clip(
                    self._grid[ey, ex], self._l_min, self._l_max
                )
                updated_count += 1

        return updated_count

    # ============ 栅格访问 ============

    def get_grid(self) -> np.ndarray:
        '''
        :brief 获取 log-odds 栅格副本
        :return: shape=(height, width) 的 float64 数组
        '''
        return self._grid.copy()

    def set_grid(self, grid_data: np.ndarray) -> None:
        '''
        :brief 直接设置 log-odds 栅格（用于加载地图）
        :param grid_data: shape=(height, width) 的 float64 数组
        '''
        if grid_data.shape != (self._height, self._width):
            logger.error(
                f"[OccupancyGrid] 栅格尺寸不匹配: 期望 ({self._height}, {self._width})，"
                f"实际 {grid_data.shape}"
            )
            return None
        self._grid = grid_data.astype(np.float64)

    def get_probability_grid(self) -> np.ndarray:
        '''
        :brief 将 log-odds 转换为概率 [0, 1]
        :return: shape=(height, width) 的 float64 数组，值域 [0, 1]
        '''
        return 1.0 - 1.0 / (1.0 + np.exp(self._grid))

    def get_occupancy_grid(
        self,
        free_threshold: float = 0.3,
        occupied_threshold: float = 0.7,
        unknown_value: int = -1,
    ) -> np.ndarray:
        '''
        :brief 获取三态占据栅格
        :param free_threshold: 低于此概率视为空闲
        :param occupied_threshold: 高于此概率视为占据
        :param unknown_value: 未知区域的填充值
        :return: shape=(height, width) 的 int8 数组，0=空闲, 100=占据, unknown_value=未知
        '''
        prob = self.get_probability_grid()
        result = np.full(prob.shape, unknown_value, dtype=np.int8)
        result[prob < free_threshold] = 0
        result[prob > occupied_threshold] = 100
        return result

    def reset(self) -> None:
        '''
        :brief 重置栅格为全未知状态
        '''
        self._grid.fill(0.0)

    # ============ 属性 ============

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    @property
    def resolution(self) -> float:
        return self._resolution

    @property
    def origin(self) -> Tuple[float, float]:
        return (self._origin_x, self._origin_y)
