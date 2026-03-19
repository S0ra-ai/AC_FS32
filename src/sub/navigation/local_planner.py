'''
:brief DWA 局部路径规划器
:desc
    动态窗口法 (Dynamic Window Approach) 局部规划器。
    在速度空间中采样，对每条预测轨迹进行多维度评分，
    选择最优 (v, ω) 速度指令。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

import math
from typing import Dict, Any, List, Optional, Tuple


class DWAPlanner:
    '''
    :brief 动态窗口法局部规划器
    :desc
        采样速度空间 (v, ω) 并预测轨迹，
        根据目标朝向、障碍物距离和速度对轨迹评分，
        返回最优速度指令。
    '''

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        '''
        :brief 初始化 DWA 规划器
        :param config: 配置字典
        '''
        cfg = config or {}
        self._max_speed: float = cfg.get("max_speed", 0.3)
        self._max_angular_speed: float = cfg.get("max_angular_speed", 1.0)
        self._predict_time: float = cfg.get("predict_time", 2.0)
        self._linear_resolution: float = cfg.get("linear_resolution", 0.05)
        self._angular_resolution: float = cfg.get("angular_resolution", 0.1)
        self._dt: float = cfg.get("dt", 0.1)

        # 加速度限制
        self._max_linear_accel: float = cfg.get("max_linear_accel", 0.5)
        self._max_angular_accel: float = cfg.get("max_angular_accel", 2.0)

        # 评分权重
        self._goal_cost_gain: float = cfg.get("goal_cost_gain", 2.0)
        self._obstacle_cost_gain: float = cfg.get("obstacle_cost_gain", 1.0)
        self._speed_cost_gain: float = cfg.get("speed_cost_gain", 0.5)

        # 安全距离
        self._robot_radius: float = cfg.get("robot_radius", 0.1)

    def compute_velocity(
        self,
        pose: Tuple[float, float, float],
        goal: Tuple[float, float],
        obstacles: List[Tuple[float, float]],
        current_v: float,
        current_w: float,
    ) -> Tuple[float, float]:
        '''
        :brief 计算最优速度指令
        :param pose: 当前位姿 (x, y, yaw)
        :param goal: 局部目标点 (x, y) 世界坐标
        :param obstacles: 障碍物列表 [(x, y), ...]
        :param current_v: 当前线速度 (m/s)
        :param current_w: 当前角速度 (rad/s)
        :return: (v, w) 最优线速度和角速度
        '''
        # 动态窗口
        v_min = max(0.0, current_v - self._max_linear_accel * self._dt)
        v_max = min(self._max_speed, current_v + self._max_linear_accel * self._dt)
        w_min = max(
            -self._max_angular_speed,
            current_w - self._max_angular_accel * self._dt,
        )
        w_max = min(
            self._max_angular_speed,
            current_w + self._max_angular_accel * self._dt,
        )

        best_score = -float("inf")
        best_v = 0.0
        best_w = 0.0

        v = v_min
        while v <= v_max + 1e-6:
            w = w_min
            while w <= w_max + 1e-6:
                # 预测轨迹
                traj = self._predict_trajectory(pose, v, w)

                # 评分
                goal_score = self._goal_heading_score(traj[-1], goal)
                obs_score = self._obstacle_score(traj, obstacles)

                # 碰撞轨迹直接跳过
                if obs_score <= -1e6:
                    w += self._angular_resolution
                    continue

                speed_score = (
                    abs(v) / self._max_speed if self._max_speed > 0 else 0.0
                )

                total = (
                    self._goal_cost_gain * goal_score
                    + self._obstacle_cost_gain * obs_score
                    + self._speed_cost_gain * speed_score
                )

                if total > best_score:
                    best_score = total
                    best_v = v
                    best_w = w

                w += self._angular_resolution
            v += self._linear_resolution

        return best_v, best_w

    def _predict_trajectory(
        self,
        pose: Tuple[float, float, float],
        v: float,
        w: float,
    ) -> List[Tuple[float, float, float]]:
        '''
        :brief 预测轨迹
        :param pose: 初始位姿 (x, y, yaw)
        :param v: 线速度 (m/s)
        :param w: 角速度 (rad/s)
        :return: 轨迹点列表 [(x, y, yaw), ...]
        '''
        x, y, yaw = pose
        traj = [(x, y, yaw)]
        elapsed = 0.0
        while elapsed < self._predict_time:
            x += v * math.cos(yaw) * self._dt
            y += v * math.sin(yaw) * self._dt
            yaw += w * self._dt
            traj.append((x, y, yaw))
            elapsed += self._dt
        return traj

    def _goal_heading_score(
        self,
        state: Tuple[float, float, float],
        goal: Tuple[float, float],
    ) -> float:
        '''
        :brief 计算目标朝向评分
        :desc 轨迹末端朝向与目标方向的一致程度，值越大越好
        '''
        dx = goal[0] - state[0]
        dy = goal[1] - state[1]
        target_angle = math.atan2(dy, dx)
        angle_diff = abs(target_angle - state[2])
        # 归一化到 [0, π]
        angle_diff = angle_diff % (2.0 * math.pi)
        if angle_diff > math.pi:
            angle_diff = 2.0 * math.pi - angle_diff
        # 分数：π 表示完全对齐，0 表示完全背离
        return math.pi - angle_diff

    def _obstacle_score(
        self,
        traj: List[Tuple[float, float, float]],
        obstacles: List[Tuple[float, float]],
    ) -> float:
        '''
        :brief 计算障碍物评分
        :desc 轨迹中离最近障碍物的最小距离，太近则返回负无穷
        '''
        if not obstacles:
            return 1.0

        min_dist = float("inf")
        for tx, ty, _ in traj:
            for ox, oy in obstacles:
                d = math.hypot(tx - ox, ty - oy)
                if d < min_dist:
                    min_dist = d

        # 碰撞检测
        if min_dist <= self._robot_radius:
            return -float("inf")

        # 限幅后归一化
        return min(min_dist, 2.0)
