'''
:brief 校准工具子模块
:desc
    提供底盘线速度、角速度和舵机中位的交互式校准工具。
    通过事件触发校准流程，校准结果保存到 controller.json 配置文件。
    所有校准在后台线程中执行，不阻塞事件循环。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

import threading
import logging
from typing import Optional, Dict, Any, TYPE_CHECKING

from core.init.submod import SubModule
from sub.logger import Logger

from .events import (
    CalibrationStartEvent,
    CalibrationStopEvent,
    CalibrationResultEvent,
    CalibrationProgressEvent,
    ServoAdjustEvent,
    ServoConfirmEvent,
)
from .states import (
    KEY_CALIBRATION_RUNNING,
    KEY_CALIBRATION_TYPE,
    KEY_CALIBRATION_PROGRESS,
    KEY_CALIBRATION_RESULT,
)
from .linear_calibration import LinearCalibrator
from .angular_calibration import AngularCalibrator
from .servo_calibration import ServoCalibrator

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore

logger = Logger.get_logger("CalibrationModule")

# 支持的校准类型
CALIBRATION_TYPES = ("linear", "angular", "servo")


class CalibrationModule(SubModule):
    '''
    :brief 校准工具子模块
    :desc
        协调线速度、角速度和舵机中位校准流程。
        通过 CalibrationStartEvent 触发校准，CalibrationStopEvent 取消。
        校准结果通过 CalibrationResultEvent 发布并保存到 controller.json。
    '''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "calibration"
        self.logger = Logger.get_logger("CalibrationModule")

        # 校准器实例
        self._linear_calibrator: Optional[LinearCalibrator] = None
        self._angular_calibrator: Optional[AngularCalibrator] = None
        self._servo_calibrator: Optional[ServoCalibrator] = None

        # 校准线程
        self._calibration_thread: Optional[threading.Thread] = None
        self._thread_lock = threading.Lock()

    def initialize(self, **kwargs) -> None:
        '''
        :brief 初始化校准模块
        :param kwargs: 配置参数（可覆盖配置文件中的值）
        '''
        try:
            # 1. 加载配置
            config = self._load_config("calibration", overrides=kwargs, defaults={
                "linear": {"speed": 0.2, "duration": 5.0, "repeat_count": 3},
                "angular": {"speed": 1.0, "target_angle": 6.2832, "repeat_count": 3},
                "servo": {"step_size": 10, "min_position": 500, "max_position": 2500},
            })
            self._current_config = config

            # 2. 创建校准器
            self._linear_calibrator = LinearCalibrator(self.eventBus, self.stateStore)
            self._linear_calibrator.configure(config)

            self._angular_calibrator = AngularCalibrator(self.eventBus, self.stateStore)
            self._angular_calibrator.configure(config)

            self._servo_calibrator = ServoCalibrator(self.eventBus, self.stateStore)
            self._servo_calibrator.configure(config)

            # 3. 初始化状态
            self.stateStore.set(KEY_CALIBRATION_RUNNING, False)
            self.stateStore.set(KEY_CALIBRATION_TYPE, "")
            self.stateStore.set(KEY_CALIBRATION_PROGRESS, "")
            self.stateStore.set(KEY_CALIBRATION_RESULT, {})

            # 4. 订阅事件
            self.subscribe_events()

            self._initialized = True
            self.logger.info("[Calibration] 校准模块初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True)
            raise

    def shutdown(self) -> None:
        '''
        :brief 关闭校准模块
        '''
        if not self._initialized:
            return

        try:
            # 取消正在进行的校准
            self._cancel_active_calibration()

            # 等待校准线程结束
            if self._calibration_thread and self._calibration_thread.is_alive():
                self._calibration_thread.join(timeout=5.0)

            # 取消订阅
            self.unsubscribe_events()

            # 清理状态
            self.stateStore.set(KEY_CALIBRATION_RUNNING, False)
            self.stateStore.set(KEY_CALIBRATION_TYPE, "")

            self._initialized = False
            self.logger.info("[Calibration] 校准模块已关闭")

        except Exception as e:
            self.handle_error(e, fatal=False)

    def restart(self, **kwargs) -> None:
        '''
        :brief 重启校准模块
        '''
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    def subscribe_events(self) -> None:
        '''
        :brief 订阅校准相关事件
        '''
        self.eventBus.subscribe(CalibrationStartEvent, self._on_calibration_start)
        self.eventBus.subscribe(CalibrationStopEvent, self._on_calibration_stop)

    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件
        '''
        self.eventBus.unsubscribe(CalibrationStartEvent, self._on_calibration_start)
        self.eventBus.unsubscribe(CalibrationStopEvent, self._on_calibration_stop)

    # ============ 事件处理 ============

    def _on_calibration_start(self, event: CalibrationStartEvent) -> None:
        '''
        :brief 处理校准启动请求
        '''
        cal_type = event.calibration_type
        if cal_type not in CALIBRATION_TYPES:
            self.logger.warning(
                f"[Calibration] 不支持的校准类型: {cal_type}, "
                f"支持: {CALIBRATION_TYPES}"
            )
            self.eventBus.publish(CalibrationResultEvent(
                source="CalibrationModule",
                calibration_type=cal_type,
                correction_factor=1.0,
                message=f"不支持的校准类型: {cal_type}",
                success=False,
            ))
            return

        with self._thread_lock:
            if self.stateStore.get(KEY_CALIBRATION_RUNNING, False):
                current_type = self.stateStore.get(KEY_CALIBRATION_TYPE, "")
                self.logger.warning(
                    f"[Calibration] 已有校准正在进行 ({current_type})，"
                    f"请先停止再启动新的校准"
                )
                self.eventBus.publish(CalibrationResultEvent(
                    source="CalibrationModule",
                    calibration_type=cal_type,
                    correction_factor=1.0,
                    message=f"已有校准正在进行 ({current_type})",
                    success=False,
                ))
                return

            # 标记校准运行中
            self.stateStore.set(KEY_CALIBRATION_RUNNING, True)
            self.stateStore.set(KEY_CALIBRATION_TYPE, cal_type)
            self.stateStore.set(KEY_CALIBRATION_PROGRESS, f"启动 {cal_type} 校准...")

        # 在后台线程中执行校准
        self._calibration_thread = threading.Thread(
            target=self._run_calibration,
            args=(cal_type, event.target_value),
            name=f"calibration-{cal_type}",
            daemon=True,
        )
        self._calibration_thread.start()
        self.logger.info(f"[Calibration] 启动 {cal_type} 校准")

    def _on_calibration_stop(self, event: CalibrationStopEvent) -> None:
        '''
        :brief 处理校准停止请求
        '''
        self.logger.info("[Calibration] 收到停止校准请求")
        self._cancel_active_calibration()

    # ============ 校准执行 ============

    def _run_calibration(self, cal_type: str, target_value: float) -> None:
        '''
        :brief 在后台线程中执行校准流程
        :param cal_type: 校准类型
        :param target_value: 目标值
        '''
        try:
            if cal_type == "linear":
                self._run_linear_calibration(target_value)
            elif cal_type == "angular":
                self._run_angular_calibration(target_value)
            elif cal_type == "servo":
                self._run_servo_calibration(target_value)
        except Exception as e:
            self.logger.error(f"[Calibration] 校准过程异常: {e}")
            self.eventBus.publish(CalibrationResultEvent(
                source="CalibrationModule",
                calibration_type=cal_type,
                correction_factor=1.0,
                message=f"校准异常: {e}",
                success=False,
            ))
        finally:
            self.stateStore.set(KEY_CALIBRATION_RUNNING, False)
            self.stateStore.set(KEY_CALIBRATION_TYPE, "")

    def _run_linear_calibration(self, target_distance: float) -> None:
        '''
        :brief 执行线速度校准
        '''
        factor = self._linear_calibrator.run(target_distance)
        if factor is None:
            self.eventBus.publish(CalibrationResultEvent(
                source="CalibrationModule",
                calibration_type="linear",
                correction_factor=1.0,
                message="线速度校准被取消或失败",
                success=False,
            ))
            return

        # 保存到配置
        self._save_correction_factor("linear", factor)

        result = {
            "type": "linear",
            "correction_factor": factor,
            "success": True,
            "message": f"线速度修正系数: {factor:.4f}",
        }
        self.stateStore.set(KEY_CALIBRATION_RESULT, result)
        self.stateStore.set(KEY_CALIBRATION_PROGRESS, "线速度校准完成")

        self.eventBus.publish(CalibrationResultEvent(
            source="CalibrationModule",
            calibration_type="linear",
            correction_factor=factor,
            message=f"线速度修正系数: {factor:.4f}",
            success=True,
        ))

    def _run_angular_calibration(self, target_angle: float) -> None:
        '''
        :brief 执行角速度校准
        '''
        factor = self._angular_calibrator.run(target_angle)
        if factor is None:
            self.eventBus.publish(CalibrationResultEvent(
                source="CalibrationModule",
                calibration_type="angular",
                correction_factor=1.0,
                message="角速度校准被取消或失败",
                success=False,
            ))
            return

        # 保存到配置
        self._save_correction_factor("angular", factor)

        result = {
            "type": "angular",
            "correction_factor": factor,
            "success": True,
            "message": f"角速度修正系数: {factor:.4f}",
        }
        self.stateStore.set(KEY_CALIBRATION_RESULT, result)
        self.stateStore.set(KEY_CALIBRATION_PROGRESS, "角速度校准完成")

        self.eventBus.publish(CalibrationResultEvent(
            source="CalibrationModule",
            calibration_type="angular",
            correction_factor=factor,
            message=f"角速度修正系数: {factor:.4f}",
            success=True,
        ))

    def _run_servo_calibration(self, target_value: float) -> None:
        '''
        :brief 执行舵机中位校准
        '''
        servo_id = int(target_value) if target_value > 0 else 1

        # 从 controller.json 读取当前中位值
        initial_position = 1500
        config_mgr = self.get_config_manager()
        if config_mgr:
            try:
                chassis_cfg = config_mgr.load("controller")
                servo_cfg = chassis_cfg.get("servo", {})
                initial_position = servo_cfg.get("steering_center", 1500)
            except Exception:
                pass

        # 获取 MotorDriver
        motor_driver = self.get_hal_device("motor")
        if motor_driver is None:
            self.logger.warning("[Calibration] MotorDriver 不可用，无法进行舵机校准")
            self.eventBus.publish(CalibrationResultEvent(
                source="CalibrationModule",
                calibration_type="servo",
                correction_factor=float(initial_position),
                message="MotorDriver 不可用",
                success=False,
            ))
            return

        new_position = self._servo_calibrator.run(
            servo_id=servo_id,
            initial_position=initial_position,
            motor_driver=motor_driver,
        )

        if new_position is None:
            self.eventBus.publish(CalibrationResultEvent(
                source="CalibrationModule",
                calibration_type="servo",
                correction_factor=float(initial_position),
                message="舵机校准被取消",
                success=False,
            ))
            return

        # 保存到配置
        self._save_servo_neutral(new_position)

        result = {
            "type": "servo",
            "servo_id": servo_id,
            "neutral_position": new_position,
            "success": True,
            "message": f"舵机 {servo_id} 中位值: {new_position}μs",
        }
        self.stateStore.set(KEY_CALIBRATION_RESULT, result)
        self.stateStore.set(KEY_CALIBRATION_PROGRESS, "舵机校准完成")

        self.eventBus.publish(CalibrationResultEvent(
            source="CalibrationModule",
            calibration_type="servo",
            correction_factor=float(new_position),
            message=f"舵机 {servo_id} 中位值: {new_position}μs",
            success=True,
        ))

    # ============ 配置保存 ============

    def _save_correction_factor(self, cal_type: str, factor: float) -> None:
        '''
        :brief 保存修正系数到 controller.json
        :param cal_type: "linear" 或 "angular"
        :param factor: 修正系数
        '''
        config_mgr = self.get_config_manager()
        if config_mgr is None:
            self.logger.warning("[Calibration] ConfigManager 不可用，无法保存修正系数")
            return

        try:
            chassis_cfg = config_mgr.load("controller")
            odometry = chassis_cfg.get("odometry", {})

            if cal_type == "linear":
                odometry["linear_correction_factor"] = round(factor, 6)
                self.logger.info(
                    f"[Calibration] 保存线速度修正系数: {factor:.6f}"
                )
            elif cal_type == "angular":
                odometry["angular_correction_factor"] = round(factor, 6)
                self.logger.info(
                    f"[Calibration] 保存角速度修正系数: {factor:.6f}"
                )

            chassis_cfg["odometry"] = odometry
            config_mgr.save("controller", chassis_cfg)
            self.logger.info("[Calibration] controller.json 已更新")

        except Exception as e:
            self.logger.error(f"[Calibration] 保存修正系数失败: {e}")

    def _save_servo_neutral(self, position: int) -> None:
        '''
        :brief 保存舵机中位值到 controller.json
        :param position: 中位 PWM 值 (μs)
        '''
        config_mgr = self.get_config_manager()
        if config_mgr is None:
            self.logger.warning("[Calibration] ConfigManager 不可用，无法保存舵机中位值")
            return

        try:
            chassis_cfg = config_mgr.load("controller")
            servo = chassis_cfg.get("servo", {})
            servo["steering_center"] = position
            chassis_cfg["servo"] = servo
            config_mgr.save("controller", chassis_cfg)
            self.logger.info(
                f"[Calibration] 舵机中位值已保存: {position}μs"
            )

        except Exception as e:
            self.logger.error(f"[Calibration] 保存舵机中位值失败: {e}")

    # ============ 辅助方法 ============

    def _cancel_active_calibration(self) -> None:
        '''
        :brief 取消当前活跃的校准
        '''
        if self._linear_calibrator and self._linear_calibrator.is_running:
            self._linear_calibrator.cancel()
        if self._angular_calibrator and self._angular_calibrator.is_running:
            self._angular_calibrator.cancel()
        if self._servo_calibrator and self._servo_calibrator.is_running:
            self._servo_calibrator.cancel()


__all__ = ["CalibrationModule"]
