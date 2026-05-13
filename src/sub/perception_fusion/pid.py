"""
:brief PID 控制器
:desc 通用增量式 PID 控制器，用于视觉追踪和导航控制

:author Hiwonder, AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本
"""

from __future__ import annotations


class PID:
    """
    :brief 通用 PID 控制器
    :desc 支持输出范围限幅和积分抗饱和
    """

    def __init__(
        self,
        kp: float,
        ki: float,
        kd: float,
        output_min: float = -float("inf"),
        output_max: float = float("inf"),
    ):
        """
        :brief 初始化 PID 控制器
        :param kp: 比例增益
        :param ki: 积分增益
        :param kd: 微分增益
        :param output_min: 输出下限
        :param output_max: 输出上限
        """
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.output_min = output_min
        self.output_max = output_max

        self._integral: float = 0.0
        self._prev_error: float = 0.0
        self._first: bool = True

    def compute(self, error: float, dt: float = 0.033) -> float:
        """
        :brief 计算 PID 输出
        :param error: 当前误差
        :param dt: 时间步长 (秒)
        :return PID 控制输出值
        """
        self._integral += error * dt
        # 积分抗饱和：限幅积分项
        integral_contrib = self.ki * self._integral
        if integral_contrib > self.output_max:
            self._integral = self.output_max / self.ki if self.ki != 0 else 0.0
        elif integral_contrib < self.output_min:
            self._integral = self.output_min / self.ki if self.ki != 0 else 0.0

        if self._first:
            derivative = 0.0
            self._first = False
        else:
            derivative = (error - self._prev_error) / dt if dt > 0 else 0.0

        self._prev_error = error

        output = self.kp * error + self.ki * self._integral + self.kd * derivative
        return max(self.output_min, min(self.output_max, output))

    def reset(self) -> None:
        """
        :brief 重置 PID 状态
        """
        self._integral = 0.0
        self._prev_error = 0.0
        self._first = True
