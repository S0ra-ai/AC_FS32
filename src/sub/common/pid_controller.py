'''
:brief [已弃用] 共享 PID 控制器 — 请使用 core.utils.pid_controller
:desc 此文件已迁移至 core/utils/pid_controller.py，保留仅为兼容过渡。
      新代码请使用: from core.utils.pid_controller import PIDController

:author AI Assistant
:date 2025/01/20
:version 1.0.0
:history
    1.0.0 - 2025/01/20
        :brief 从多模块提取共享 PID 实现
'''
from __future__ import annotations

import time
from typing import Optional


class PIDController:
    '''
    :brief 通用 PID 控制器
    :desc
        标准 PID 算法: output = Kp*e + Ki*∫e·dt + Kd*(de/dt)
        支持积分饱和保护（anti-windup）和输出限幅。
        dt 可由调用方显式传入，也可省略由控制器自动计算。
    '''

    def __init__(
        self,
        kp: float = 0.0,
        ki: float = 0.0,
        kd: float = 0.0,
        output_min: Optional[float] = None,
        output_max: Optional[float] = None,
        windup_guard: float = 20.0,
    ) -> None:
        '''
        :brief 初始化 PID 控制器
        :param kp: 比例增益
        :param ki: 积分增益
        :param kd: 微分增益
        :param output_min: 输出下限（None 表示不限）
        :param output_max: 输出上限（None 表示不限）
        :param windup_guard: 积分饱和限幅
        '''
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.output_min = output_min
        self.output_max = output_max
        self._windup_guard = windup_guard

        self._p_term: float = 0.0
        self._i_term: float = 0.0
        self._d_term: float = 0.0
        self._last_error: float = 0.0
        self._last_time: float = 0.0
        self._output: float = 0.0

    def compute(self, error: float, dt: Optional[float] = None) -> float:
        '''
        :brief 计算 PID 输出
        :param error: 当前误差值
        :param dt: 时间步长（秒）。为 None 时自动通过 time.monotonic() 计算
        :return: PID 控制器输出
        '''
        if dt is None:
            now = time.monotonic()
            dt = now - self._last_time if self._last_time > 0 else 0.033
            self._last_time = now

        if dt <= 0:
            return self._output

        # 比例项
        self._p_term = self.kp * error

        # 积分项（带饱和保护）
        self._i_term += error * dt
        self._i_term = max(-self._windup_guard,
                           min(self._windup_guard, self._i_term))

        # 微分项
        self._d_term = self.kd * (error - self._last_error) / dt

        self._last_error = error

        self._output = self._p_term + self.ki * self._i_term + self._d_term

        # 输出限幅
        if self.output_min is not None:
            self._output = max(self.output_min, self._output)
        if self.output_max is not None:
            self._output = min(self.output_max, self._output)

        return self._output

    def reset(self) -> None:
        '''
        :brief 重置控制器状态
        '''
        self._p_term = 0.0
        self._i_term = 0.0
        self._d_term = 0.0
        self._last_error = 0.0
        self._last_time = 0.0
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
