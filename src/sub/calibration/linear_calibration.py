'''
:brief 线速度校准器
:desc
    驱动机器人以已知速度直线行驶已知时长，通过里程计读数与期望距离的比较
    计算线速度修正系数。参考 bak/src/calibration/calibrate_linear.py (ROS2 版本)，
    重写为事件驱动架构。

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
import threading
from typing import TYPE_CHECKING, Optional, Dict, Any

from sub.logger import Logger
from sub.controller.events import (
    ChassisMoveEvent,
    ChassisStopEvent,
    OdometryUpdateEvent,
    OdometryResetEvent,
)
from .events import CalibrationProgressEvent, CalibrationResultEvent

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore

logger = Logger.get_logger("LinearCalibrator")


class LinearCalibrator:
    '''
    :brief 线速度校准器
    :desc
        校准流程:
        1. 重置里程计
        2. 以指定速度直线行驶指定时长
        3. 停止，读取里程计
        4. 计算修正系数 = 期望距离 / 实际距离
        5. 重复多次取平均值
    '''

    def __init__(self, event_bus: "EventBus", state_store: "StateStore"):
        self._event_bus = event_bus
        self._state_store = state_store

        # 配置参数
        self._speed: float = 0.2
        self._duration: float = 5.0
        self._repeat_count: int = 3

        # 运行时状态
        self._running = False
        self._cancel_event = threading.Event()
        self._odom_x: float = 0.0
        self._odom_y: float = 0.0
        self._odom_updated = threading.Event()

    def configure(self, config: Dict[str, Any]) -> None:
        '''
        :brief 设置校准参数
        :param config: 校准配置字典
        '''
        linear_cfg = config.get("linear", {})
        self._speed = linear_cfg.get("speed", 0.2)
        self._duration = linear_cfg.get("duration", 5.0)
        self._repeat_count = linear_cfg.get("repeat_count", 3)

    def run(self, target_distance: float = 0.0) -> Optional[float]:
        '''
        :brief 执行线速度校准
        :param target_distance: 目标距离(m)，为 0 时使用 speed * duration
        :return: 修正系数，被取消时返回 None
        '''
        self._running = True
        self._cancel_event.clear()

        if target_distance > 0:
            self._duration = target_distance / self._speed

        expected_distance = self._speed * self._duration
        correction_factors = []

        self._event_bus.subscribe(OdometryUpdateEvent, self._on_odometry_update)
        try:
            for i in range(self._repeat_count):
                if self._cancel_event.is_set():
                    logger.info("[Calibration] 线速度校准被取消")
                    return None

                run_num = i + 1
                logger.info(
                    f"[Calibration] 线速度校准 第 {run_num}/{self._repeat_count} 轮"
                )
                self._event_bus.publish(CalibrationProgressEvent(
                    source="LinearCalibrator",
                    calibration_type="linear",
                    current_run=run_num,
                    total_runs=self._repeat_count,
                    message=f"第 {run_num}/{self._repeat_count} 轮: 重置里程计",
                ))

                # 1. 重置里程计并等待归零
                self._reset_odometry()
                if not self._wait(1.0):
                    return None

                # 2. 以指定速度直线行驶
                logger.info(
                    f"[Calibration] 以 {self._speed} m/s 行驶 {self._duration} 秒"
                )
                self._event_bus.publish(CalibrationProgressEvent(
                    source="LinearCalibrator",
                    calibration_type="linear",
                    current_run=run_num,
                    total_runs=self._repeat_count,
                    message=f"第 {run_num}/{self._repeat_count} 轮: "
                            f"以 {self._speed} m/s 行驶中...",
                ))

                self._event_bus.publish(ChassisMoveEvent(
                    source="LinearCalibrator",
                    linear_speed=self._speed,
                    angular_speed=0.0,
                ))

                if not self._wait(self._duration):
                    self._stop_chassis()
                    return None

                # 3. 停止底盘
                self._stop_chassis()
                if not self._wait(0.5):
                    return None

                # 4. 读取里程计
                actual_distance = math.sqrt(
                    self._odom_x ** 2 + self._odom_y ** 2
                )

                if actual_distance < 0.001:
                    logger.warning(
                        "[Calibration] 里程计读数接近零，跳过本轮"
                    )
                    continue

                factor = expected_distance / actual_distance
                correction_factors.append(factor)
                logger.info(
                    f"[Calibration] 第 {run_num} 轮: "
                    f"期望={expected_distance:.4f}m, "
                    f"实际={actual_distance:.4f}m, "
                    f"修正系数={factor:.4f}"
                )

                # 轮次间等待
                if run_num < self._repeat_count:
                    if not self._wait(2.0):
                        return None

            if not correction_factors:
                logger.error("[Calibration] 线速度校准无有效结果")
                self._event_bus.publish(CalibrationResultEvent(
                    source="LinearCalibrator",
                    calibration_type="linear",
                    correction_factor=1.0,
                    message="校准失败: 无有效测量数据",
                    success=False,
                ))
                return None

            avg_factor = sum(correction_factors) / len(correction_factors)
            logger.info(
                f"[Calibration] 线速度校准完成: "
                f"平均修正系数={avg_factor:.4f} "
                f"(共 {len(correction_factors)} 轮有效)"
            )
            return avg_factor

        finally:
            self._event_bus.unsubscribe(
                OdometryUpdateEvent, self._on_odometry_update
            )
            self._running = False

    def cancel(self) -> None:
        '''
        :brief 取消校准
        '''
        self._cancel_event.set()

    @property
    def is_running(self) -> bool:
        return self._running

    def _on_odometry_update(self, event: OdometryUpdateEvent) -> None:
        '''
        :brief 里程计更新回调
        '''
        self._odom_x = event.x
        self._odom_y = event.y
        self._odom_updated.set()

    def _reset_odometry(self) -> None:
        '''
        :brief 重置里程计
        '''
        self._odom_x = 0.0
        self._odom_y = 0.0
        self._odom_updated.clear()
        self._event_bus.publish(OdometryResetEvent(source="LinearCalibrator"))

    def _stop_chassis(self) -> None:
        '''
        :brief 停止底盘
        '''
        self._event_bus.publish(ChassisStopEvent(source="LinearCalibrator"))

    def _wait(self, seconds: float) -> bool:
        '''
        :brief 等待指定时间，可被取消
        :param seconds: 等待秒数
        :return: False 表示被取消
        '''
        return not self._cancel_event.wait(timeout=seconds)


__all__ = ["LinearCalibrator"]
