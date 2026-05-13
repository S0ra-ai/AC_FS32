"""
:brief A* 全局路径规划器
:desc
    基于 A* 算法在占据栅格上进行全局路径规划。
    支持障碍物膨胀和对角线运动。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
"""

from __future__ import annotations

import heapq
import math
from typing import List, Optional, Tuple

import numpy as np


class AStarPlanner:
    """
    :brief A* 全局路径规划器
    :desc
        在占据栅格上执行 A* 搜索，输出世界坐标系下的航点列表。
        支持障碍物膨胀以保证机器人安全通行。
    """

    def __init__(self, diagonal_movement: bool = True):
        """
        :brief 初始化规划器
        :param diagonal_movement: 是否允许对角线运动
        """
        self._diagonal = diagonal_movement

    # ============ 障碍物膨胀 ============

    @staticmethod
    def inflate_obstacles(
        grid: np.ndarray,
        inflation_radius: float,
        resolution: float,
    ) -> np.ndarray:
        """
        :brief 膨胀障碍物
        :desc
            对占据概率栅格中的障碍物进行圆形膨胀，
            保证规划路径与障碍物之间留有安全距离。
        :param grid: 概率栅格 (0=空闲, 1=占据)
        :param inflation_radius: 膨胀半径 (m)
        :param resolution: 栅格分辨率 (m/cell)
        :return: 膨胀后的栅格副本
        """
        radius_cells = int(math.ceil(inflation_radius / resolution))
        if radius_cells <= 0:
            return grid.copy()

        inflated = grid.copy()
        height, width = grid.shape

        # 预计算圆形膨胀核的偏移量
        offsets: List[Tuple[int, int]] = []
        for dy in range(-radius_cells, radius_cells + 1):
            for dx in range(-radius_cells, radius_cells + 1):
                if dx * dx + dy * dy <= radius_cells * radius_cells:
                    offsets.append((dy, dx))

        # 查找所有占据栅格
        occupied_ys, occupied_xs = np.where(grid > 0.5)

        for oy, ox in zip(occupied_ys, occupied_xs):
            for dy, dx in offsets:
                ny, nx = oy + dy, ox + dx
                if 0 <= ny < height and 0 <= nx < width:
                    inflated[ny, nx] = max(inflated[ny, nx], grid[oy, ox])

        return inflated

    # ============ A* 路径规划 ============

    def plan(
        self,
        start: Tuple[float, float],
        goal: Tuple[float, float],
        grid: np.ndarray,
        resolution: float,
        origin: Tuple[float, float],
    ) -> Optional[List[Tuple[float, float]]]:
        """
        :brief 执行 A* 路径规划
        :param start: 起点世界坐标 (x, y) (m)
        :param goal: 终点世界坐标 (x, y) (m)
        :param grid: 概率栅格 (0=空闲, 1=占据)
        :param resolution: 栅格分辨率 (m/cell)
        :param origin: 栅格原点世界坐标 (origin_x, origin_y) (m)
        :return: 航点列表 [(x, y), ...] 或 None（无可行路径）
        """
        # 世界坐标 → 栅格坐标
        sx = int(round((start[0] - origin[0]) / resolution))
        sy = int(round((start[1] - origin[1]) / resolution))
        gx = int(round((goal[0] - origin[0]) / resolution))
        gy = int(round((goal[1] - origin[1]) / resolution))

        height, width = grid.shape

        # 边界检查
        if not (0 <= sx < width and 0 <= sy < height):
            return None
        if not (0 <= gx < width and 0 <= gy < height):
            return None

        # 起点或终点在障碍物内
        if grid[sy, sx] > 0.5:
            return None
        if grid[gy, gx] > 0.5:
            return None

        # 邻居方向
        if self._diagonal:
            neighbors = [
                (-1, -1),
                (-1, 0),
                (-1, 1),
                (0, -1),
                (0, 1),
                (1, -1),
                (1, 0),
                (1, 1),
            ]
        else:
            neighbors = [(-1, 0), (0, -1), (0, 1), (1, 0)]

        # A* 搜索
        # 使用计数器打破 f 值相同的平局
        counter = 0
        open_set: List[Tuple[float, int, int, int]] = []
        heapq.heappush(open_set, (0.0, counter, sx, sy))
        came_from: dict = {}
        g_score = {(sx, sy): 0.0}

        while open_set:
            _, _, cx, cy = heapq.heappop(open_set)

            # 到达终点
            if cx == gx and cy == gy:
                return self._reconstruct_path(came_from, (gx, gy), start, resolution, origin)

            # 避免重复扩展（通过 g_score 判断是否已有更优路径）
            current_g = g_score.get((cx, cy))
            if current_g is None:
                continue

            for dy, dx in neighbors:
                nx, ny = cx + dx, cy + dy

                # 边界与障碍检查
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                if grid[ny, nx] > 0.5:
                    continue

                move_cost = math.sqrt(dx * dx + dy * dy)
                new_g = current_g + move_cost

                if (nx, ny) not in g_score or new_g < g_score[(nx, ny)]:
                    g_score[(nx, ny)] = new_g
                    h_cost = math.sqrt((nx - gx) ** 2 + (ny - gy) ** 2)
                    f_cost = new_g + h_cost
                    counter += 1
                    heapq.heappush(open_set, (f_cost, counter, nx, ny))
                    came_from[(nx, ny)] = (cx, cy)

        # 无可行路径
        return None

    @staticmethod
    def _reconstruct_path(
        came_from: dict,
        goal_cell: Tuple[int, int],
        start_world: Tuple[float, float],
        resolution: float,
        origin: Tuple[float, float],
    ) -> List[Tuple[float, float]]:
        """
        :brief 回溯路径并转换为世界坐标
        """
        path_cells: List[Tuple[int, int]] = []
        current = goal_cell
        while current in came_from:
            path_cells.append(current)
            current = came_from[current]
        path_cells.reverse()

        # 转换为世界坐标
        path = [(start_world[0], start_world[1])]
        for gx, gy in path_cells:
            wx = gx * resolution + origin[0]
            wy = gy * resolution + origin[1]
            path.append((wx, wy))

        return path
