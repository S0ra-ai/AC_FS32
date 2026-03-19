'''
:brief 舵机中位校准器
:desc
    交互式舵机校准工具，让用户通过事件调整舵机位置，
    确认对中后保存新的中位值到配置文件。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

import threading
from typing import TYPE_CHECKING, Optional, Dict, Any

from sub.logger import Logger
from .events import (
    ServoAdjustEvent,
    ServoConfirmEvent,
    CalibrationProgressEvent,
    CalibrationResultEvent,
)
from .states import KEY_CALIBRATION_SERVO_POSITION

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore

logger = Logger.get_logger("ServoCalibrator")


class ServoCalibrator:
    '''
    :brief 舵机中位校准器
    :desc
        校准流程:
        1. 设置舵机到当前中位值（从配置读取）
        2. 发布状态提示用户调整
        3. 通过 ServoAdjustEvent 接收调整指令
        4. 用户通过 ServoConfirmEvent 确认中位
        5. 保存新中位值到配置
    '''

    def __init__(self, event_bus: "EventBus", state_store: "StateStore"):
        self._event_bus = event_bus
        self._state_store = state_store

        # 配置参数
        self._step_size: int = 10
        self._min_position: int = 500
        self._max_position: int = 2500

        # 运行时状态
        self._running = False
        self._cancel_event = threading.Event()
        self._confirm_event = threading.Event()
        self._current_position: int = 1500
        self._servo_id: int = 1
        self._motor_driver = None

    def configure(self, config: Dict[str, Any]) -> None:
        '''
        :brief 设置校准参数
        :param config: 校准配置字典
        '''
        servo_cfg = config.get("servo", {})
        self._step_size = servo_cfg.get("step_size", 10)
        self._min_position = servo_cfg.get("min_position", 500)
        self._max_position = servo_cfg.get("max_position", 2500)

    def run(
        self, servo_id: int = 1, initial_position: int = 1500,
        motor_driver: Optional[Any] = None
    ) -> Optional[int]:
        '''
        :brief 执行舵机校准
        :param servo_id: 舵机 ID
        :param initial_position: 初始位置（当前中位值）
        :param motor_driver: HAL MotorDriver 实例
        :return: 确认后的中位值，被取消时返回 None
        '''
        self._running = True
        self._cancel_event.clear()
        self._confirm_event.clear()
        self._servo_id = servo_id
        self._current_position = initial_position
        self._motor_driver = motor_driver

        # 订阅调整和确认事件
        self._event_bus.subscribe(ServoAdjustEvent, self._on_servo_adjust)
        self._event_bus.subscribe(ServoConfirmEvent, self._on_servo_confirm)

        try:
            # 1. 设置舵机到初始位置
            logger.info(
                f"[Calibration] 舵机校准开始: "
                f"servo_id={servo_id}, 初始位置={initial_position}"
            )
            self._set_servo_position(self._current_position)
            self._state_store.set(
                KEY_CALIBRATION_SERVO_POSITION, self._current_position
            )

            # 2. 发布提示
            self._event_bus.publish(CalibrationProgressEvent(
                source="ServoCalibrator",
                calibration_type="servo",
                current_run=0,
                total_runs=0,
                message=f"舵机 {servo_id} 当前位置: {self._current_position}μs, "
                        f"发送 ServoAdjustEvent 调整, ServoConfirmEvent 确认",
            ))

            # 3. 等待用户确认或取消
            while not self._cancel_event.is_set():
                if self._confirm_event.wait(timeout=0.5):
                    # 用户确认
                    logger.info(
                        f"[Calibration] 舵机校准确认: "
                        f"servo_id={servo_id}, 中位值={self._current_position}"
                    )
                    return self._current_position
            
            logger.info("[Calibration] 舵机校准被取消")
            return None

        finally:
            self._event_bus.unsubscribe(ServoAdjustEvent, self._on_servo_adjust)
            self._event_bus.unsubscribe(ServoConfirmEvent, self._on_servo_confirm)
            self._motor_driver = None
            self._running = False

    def cancel(self) -> None:
        '''
        :brief 取消校准
        '''
        self._cancel_event.set()

    @property
    def is_running(self) -> bool:
        return self._running

    def _on_servo_adjust(self, event: ServoAdjustEvent) -> None:
        '''
        :brief 处理舵机调整事件
        '''
        if event.servo_id != self._servo_id:
            return

        step = event.step if event.step > 0 else self._step_size
        delta = step * event.direction
        new_position = self._current_position + delta

        # 限幅
        new_position = max(self._min_position, min(self._max_position, new_position))

        if new_position != self._current_position:
            self._current_position = new_position
            self._set_servo_position(self._current_position)
            self._state_store.set(
                KEY_CALIBRATION_SERVO_POSITION, self._current_position
            )
            logger.info(
                f"[Calibration] 舵机调整: position={self._current_position}μs"
            )

        self._event_bus.publish(CalibrationProgressEvent(
            source="ServoCalibrator",
            calibration_type="servo",
            current_run=0,
            total_runs=0,
            message=f"舵机 {self._servo_id} 当前位置: {self._current_position}μs",
        ))

    def _on_servo_confirm(self, event: ServoConfirmEvent) -> None:
        '''
        :brief 处理舵机确认事件
        '''
        if event.servo_id != self._servo_id:
            return
        self._confirm_event.set()

    def _set_servo_position(self, position: int) -> None:
        '''
        :brief 设置舵机位置
        :param position: PWM 脉宽值 (μs)
        '''
        if self._motor_driver is None:
            logger.warning("[Calibration] MotorDriver 不可用，无法设置舵机")
            return
        try:
            self._motor_driver.pwm_servo_set_position(
                200, [[self._servo_id, position]]
            )
        except Exception as e:
            logger.error(f"[Calibration] 设置舵机位置失败: {e}")


__all__ = ["ServoCalibrator"]
