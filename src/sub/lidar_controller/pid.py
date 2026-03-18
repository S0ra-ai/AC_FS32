'''
:brief PID 控制器
:desc
    通用 PID 控制器实现，支持比例-积分-微分控制。
    提供积分饱和保护（windup guard）和控制器重置功能。

    参考: bak/src/driver/sdk/sdk/pid.py (Ivmech PID Controller)

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本，从 bak 参考重写
'''
from __future__ import annotations

import time


class PIDController:
    '''
    :brief 通用 PID 控制器
    :desc
        标准 PID 算法: output = Kp*e + Ki*∫e·dt + Kd*(de/dt)
        支持积分饱和保护和独立参数调节。
    '''

    def __init__(
        self,
        kp: float = 0.0,
        ki: float = 0.0,
        kd: float = 0.0,
        windup_guard: float = 20.0,
    ) -> None:
        '''
        :brief 初始化 PID 控制器
        :param kp: 比例增益
        :param ki: 积分增益
        :param kd: 微分增益
        :param windup_guard: 积分饱和限幅
        '''
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self._windup_guard = windup_guard

        self._p_term: float = 0.0
        self._i_term: float = 0.0
        self._d_term: float = 0.0
        self._last_error: float = 0.0
        self._output: float = 0.0

    def update(self, error: float, dt: float) -> float:
        '''
        :brief 计算 PID 输出
        :param error: 当前误差值
        :param dt: 时间步长 (秒)
        :return: PID 控制器输出
        '''
        if dt <= 0:
            return self._output

        # 比例项
        self._p_term = self.kp * error

        # 积分项（带饱和保护）
        self._i_term += error * dt
        self._i_term = max(-self._windup_guard,
                           min(self._windup_guard, self._i_term))

        # 微分项
        d_error = (error - self._last_error) / dt
        self._d_term = self.kd * d_error

        self._last_error = error

        self._output = self._p_term + self.ki * self._i_term + self._d_term
        return self._output

    def reset(self) -> None:
        '''
        :brief 重置控制器状态
        '''
        self._p_term = 0.0
        self._i_term = 0.0
        self._d_term = 0.0
        self._last_error = 0.0
        self._output = 0.0

    @property
    def output(self) -> float:
        '''最近一次计算的输出'''
        return self._output

    def set_gains(self, kp: float, ki: float, kd: float) -> None:
        '''
        :brief 设置 PID 增益
        :param kp: 比例增益
        :param ki: 积分增益
        :param kd: 微分增益
        '''
        self.kp = kp
        self.ki = ki
        self.kd = kd
