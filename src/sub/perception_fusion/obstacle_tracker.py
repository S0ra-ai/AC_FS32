'''
:brief 障碍物跟踪器
:desc 在融合引擎之上提供面向障碍物的便捷接口，
      为每个障碍物维护一致的 ID、位置历史和速度估计。
      支持最近邻查询。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Dict


@dataclass
class TrackedObstacle:
    '''
    :brief 跟踪的障碍物
    :desc 包含位置、速度、ID 和历史信息
    '''
    id: str = ""
    x: float = 0.0                     # 世界坐标 x (m)
    y: float = 0.0                     # 世界坐标 y (m)
    vx: float = 0.0                    # 速度 x (m/s)
    vy: float = 0.0                    # 速度 y (m/s)
    confidence: float = 0.0
    last_seen: float = 0.0
    hit_count: int = 1
    position_history: List[Tuple[float, float, float]] = field(
        default_factory=list
    )  # [(x, y, timestamp), ...]


class ObstacleTracker:
    '''
    :brief 障碍物跟踪器
    :desc 维护障碍物列表，使用最近邻匹配为障碍物分配一致的 ID，
          并通过位置历史估计障碍物速度
    '''

    def __init__(
        self,
        match_threshold: float = 0.5,
        max_history: int = 10,
        max_age: float = 2.0,
    ):
        '''
        :brief 初始化障碍物跟踪器
        :param match_threshold: 匹配距离阈值 (m)
        :param max_history: 每个障碍物最大位置历史记录数
        :param max_age: 障碍物最大存活时间 (s)
        '''
        self._obstacles: Dict[str, TrackedObstacle] = {}
        self._match_threshold = match_threshold
        self._max_history = max_history
        self._max_age = max_age
        self._id_counter = 0

    def update(self, observations: List[Tuple[float, float, float]]) -> List[TrackedObstacle]:
        '''
        :brief 用新观测列表更新跟踪器
        :param observations: 观测列表，每项为 (x, y, confidence)
        :return: 当前所有跟踪障碍物列表
        '''
        now = time.monotonic()

        # 最近邻匹配
        existing_ids = list(self._obstacles.keys())
        used_existing: set = set()
        used_obs: set = set()

        pairs: List[Tuple[float, int, str]] = []
        for obs_idx, (ox, oy, _) in enumerate(observations):
            for eid in existing_ids:
                eo = self._obstacles[eid]
                dist = math.hypot(ox - eo.x, oy - eo.y)
                if dist < self._match_threshold:
                    pairs.append((dist, obs_idx, eid))

        pairs.sort(key=lambda p: p[0])

        for dist, obs_idx, eid in pairs:
            if obs_idx in used_obs or eid in used_existing:
                continue
            ox, oy, conf = observations[obs_idx]
            self._update_obstacle(eid, ox, oy, conf, now)
            used_existing.add(eid)
            used_obs.add(obs_idx)

        # 创建新障碍物
        for obs_idx, (ox, oy, conf) in enumerate(observations):
            if obs_idx not in used_obs:
                self._create_obstacle(ox, oy, conf, now)

        # 清理过期
        self._cleanup(now)

        return list(self._obstacles.values())

    def get_obstacles(self) -> List[TrackedObstacle]:
        '''
        :brief 获取当前所有跟踪障碍物
        :return: TrackedObstacle 列表
        '''
        return list(self._obstacles.values())

    def get_nearest(self, x: float, y: float) -> Optional[TrackedObstacle]:
        '''
        :brief 获取距离指定点最近的障碍物
        :param x: 查询点 x
        :param y: 查询点 y
        :return: 最近的 TrackedObstacle，若无障碍物返回 None
        '''
        if not self._obstacles:
            return None

        nearest = None
        min_dist = float("inf")

        for obs in self._obstacles.values():
            dist = math.hypot(x - obs.x, y - obs.y)
            if dist < min_dist:
                min_dist = dist
                nearest = obs

        return nearest

    def get_nearest_distance(self, x: float, y: float) -> Tuple[float, float]:
        '''
        :brief 获取距离指定点最近障碍物的距离和角度
        :param x: 查询点 x
        :param y: 查询点 y
        :return: (distance, angle_rad)，无障碍物时返回 (-1.0, 0.0)
        '''
        nearest = self.get_nearest(x, y)
        if nearest is None:
            return -1.0, 0.0

        dx = nearest.x - x
        dy = nearest.y - y
        dist = math.hypot(dx, dy)
        angle = math.atan2(dy, dx)
        return dist, angle

    def clear(self) -> None:
        '''清空所有跟踪障碍物'''
        self._obstacles.clear()

    # ============ 内部方法 ============

    def _generate_id(self) -> str:
        self._id_counter += 1
        return f"obs_{self._id_counter:04d}"

    def _update_obstacle(
        self, obs_id: str, x: float, y: float, confidence: float, now: float
    ) -> None:
        '''更新已有障碍物位置和速度'''
        obs = self._obstacles[obs_id]
        dt = now - obs.last_seen
        if dt < 0.001:
            dt = 0.001

        # 估计速度
        new_vx = (x - obs.x) / dt
        new_vy = (y - obs.y) / dt

        # 指数加权平滑
        alpha = 0.4
        obs.vx = (1 - alpha) * obs.vx + alpha * new_vx
        obs.vy = (1 - alpha) * obs.vy + alpha * new_vy

        obs.x = x
        obs.y = y
        obs.confidence = confidence * 0.3 + obs.confidence * 0.7
        obs.last_seen = now
        obs.hit_count += 1

        # 记录历史
        obs.position_history.append((x, y, now))
        if len(obs.position_history) > self._max_history:
            obs.position_history = obs.position_history[-self._max_history:]

    def _create_obstacle(
        self, x: float, y: float, confidence: float, now: float
    ) -> TrackedObstacle:
        '''创建新障碍物'''
        obs_id = self._generate_id()
        obs = TrackedObstacle(
            id=obs_id,
            x=x,
            y=y,
            confidence=confidence,
            last_seen=now,
            position_history=[(x, y, now)],
        )
        self._obstacles[obs_id] = obs
        return obs

    def _cleanup(self, now: float) -> None:
        '''移除过期障碍物'''
        expired = [
            oid for oid, obs in self._obstacles.items()
            if (now - obs.last_seen) > self._max_age
        ]
        for oid in expired:
            del self._obstacles[oid]
