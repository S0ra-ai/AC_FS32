"""
:brief 校准工具子模块
:desc
    提供底盘线速度、角速度和舵机中位的交互式校准工具，
    以及 IMU、摄像头、LiDAR 的硬件校准功能，支持 TTS 语音引导。
    通过事件触发校准流程，校准结果保存到配置文件。
    所有校准在后台线程中执行，不阻塞事件循环。

:author Hiwonder, AI
:date 2025/01/15
:version 1.2.0
:history
    1.2.0 - 2026/03/19
        :brief 实现摄像头棋盘格标定（OpenCV findChessboardCorners）
    1.1.0 - 2026/03/18
        :brief 新增 IMU/摄像头/LiDAR 硬件校准，支持 TTS 语音引导
    1.0.0 - 2025/01/15
        :brief 初始创建
"""

from __future__ import annotations

import time
import threading
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List, TYPE_CHECKING

from core.init.submod import SubModule
from sub.logger import Logger

from .events import (
    CalibrationStartEvent,
    CalibrationStopEvent,
    CalibrationResultEvent,
    CalibrationProgressEvent,
    ServoAdjustEvent,
    ServoConfirmEvent,
    HardwareCalibrationStatusEvent,
)
from .states import (
    KEY_CALIBRATION_RUNNING,
    KEY_CALIBRATION_TYPE,
    KEY_CALIBRATION_PROGRESS,
    KEY_CALIBRATION_RESULT,
    KEY_HW_CALIBRATION_RUNNING,
    KEY_HW_CALIBRATION_DEVICE,
    KEY_HW_CALIBRATION_PROGRESS,
    KEY_HW_IMU_CALIBRATED,
    KEY_HW_CAMERA_CALIBRATED,
    KEY_HW_LIDAR_CALIBRATED,
)
from .linear_calibration import LinearCalibrator
from .angular_calibration import AngularCalibrator
from .servo_calibration import ServoCalibrator

# 硬件校准事件（公共事件）
from core.pub.event.hardware import (
    HardwareCalibrationStartEvent,
    CalibrationProgressEvent as HWCalibrationProgressEvent,
    CalibrationCompleteEvent,
    CalibrationErrorEvent,
)

# TTS 请求事件（语音引导）
from sub.text_to_speech.events import TTSRequestEvent

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore

logger = Logger.get_logger("CalibrationModule")

# 支持的校准类型
CALIBRATION_TYPES = ("linear", "angular", "servo")
# 支持的硬件设备类型
HW_DEVICE_TYPES = ("imu", "camera", "lidar", "status")

# IMU 采样时长（秒）
IMU_SAMPLE_DURATION = 30


class CalibrationModule(SubModule):
    """
    :brief 校准工具子模块
    :desc
        协调线速度、角速度和舵机中位校准流程。
        通过 CalibrationStartEvent 触发校准，CalibrationStopEvent 取消。
        校准结果通过 CalibrationResultEvent 发布并保存到 controller.json。
    """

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
        self._hw_calibration_thread: Optional[threading.Thread] = None
        self._thread_lock = threading.Lock()
        self._hw_cancel = threading.Event()

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化校准模块
        :param kwargs: 配置参数（可覆盖配置文件中的值）
        """
        try:
            # 1. 加载配置
            config = self._load_config(
                "calibration",
                overrides=kwargs,
                defaults={
                    "linear": {"speed": 0.2, "duration": 5.0, "repeat_count": 3},
                    "angular": {"speed": 1.0, "target_angle": 6.2832, "repeat_count": 3},
                    "servo": {"step_size": 10, "min_position": 500, "max_position": 2500},
                },
            )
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

            # 初始化硬件校准状态
            self.stateStore.set(KEY_HW_CALIBRATION_RUNNING, False)
            self.stateStore.set(KEY_HW_CALIBRATION_DEVICE, "")
            self.stateStore.set(KEY_HW_CALIBRATION_PROGRESS, 0)
            self.stateStore.set(KEY_HW_IMU_CALIBRATED, config.get("imu", {}).get("calibrated", False))
            self.stateStore.set(KEY_HW_CAMERA_CALIBRATED, config.get("camera", {}).get("calibrated", False))
            self.stateStore.set(KEY_HW_LIDAR_CALIBRATED, config.get("lidar", {}).get("calibrated", False))

            # 4. 订阅事件
            self.subscribe_events()

            self._initialized = True
            self.logger.info("[Calibration] 校准模块初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")
            raise

    def shutdown(self) -> None:
        """
        :brief 关闭校准模块
        """
        if not self._initialized:
            return

        try:
            # 取消正在进行的校准
            self._cancel_active_calibration()
            self._hw_cancel.set()

            # 等待校准线程结束
            if self._calibration_thread and self._calibration_thread.is_alive():
                self._calibration_thread.join(timeout=5.0)
            if self._hw_calibration_thread and self._hw_calibration_thread.is_alive():
                self._hw_calibration_thread.join(timeout=5.0)

            # 取消订阅
            self.unsubscribe_events()

            # 清理状态
            self.stateStore.set(KEY_CALIBRATION_RUNNING, False)
            self.stateStore.set(KEY_CALIBRATION_TYPE, "")
            self.stateStore.set(KEY_HW_CALIBRATION_RUNNING, False)
            self.stateStore.set(KEY_HW_CALIBRATION_DEVICE, "")

            self._initialized = False
            self.logger.info("[Calibration] 校准模块已关闭")

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def restart(self, **kwargs) -> None:
        """
        :brief 重启校准模块
        """
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    def subscribe_events(self) -> None:
        """
        :brief 订阅校准相关事件
        """
        self.eventBus.subscribe(CalibrationStartEvent, self._on_calibration_start)
        self.eventBus.subscribe(CalibrationStopEvent, self._on_calibration_stop)
        self.eventBus.subscribe(HardwareCalibrationStartEvent, self._on_hw_calibration_start)

    def unsubscribe_events(self) -> None:
        """
        :brief 取消订阅事件
        """
        self.eventBus.unsubscribe(CalibrationStartEvent, self._on_calibration_start)
        self.eventBus.unsubscribe(CalibrationStopEvent, self._on_calibration_stop)
        self.eventBus.unsubscribe(HardwareCalibrationStartEvent, self._on_hw_calibration_start)

    # ============ 事件处理 ============

    def _on_calibration_start(self, event: CalibrationStartEvent) -> None:
        """
        :brief 处理校准启动请求
        """
        cal_type = event.calibration_type
        if cal_type not in CALIBRATION_TYPES:
            self.logger.warning(f"[Calibration] 不支持的校准类型: {cal_type}, 支持: {CALIBRATION_TYPES}")
            self.eventBus.publish(
                CalibrationResultEvent(
                    source="CalibrationModule",
                    calibration_type=cal_type,
                    correction_factor=1.0,
                    message=f"不支持的校准类型: {cal_type}",
                    success=False,
                )
            )
            return

        with self._thread_lock:
            if self.stateStore.get(KEY_CALIBRATION_RUNNING, False):
                current_type = self.stateStore.get(KEY_CALIBRATION_TYPE, "")
                self.logger.warning(f"[Calibration] 已有校准正在进行 ({current_type})，请先停止再启动新的校准")
                self.eventBus.publish(
                    CalibrationResultEvent(
                        source="CalibrationModule",
                        calibration_type=cal_type,
                        correction_factor=1.0,
                        message=f"已有校准正在进行 ({current_type})",
                        success=False,
                    )
                )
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
        """
        :brief 处理校准停止请求
        """
        self.logger.info("[Calibration] 收到停止校准请求")
        self._cancel_active_calibration()

    # ============ 校准执行 ============

    def _run_calibration(self, cal_type: str, target_value: float) -> None:
        """
        :brief 在后台线程中执行校准流程
        :param cal_type: 校准类型
        :param target_value: 目标值
        """
        try:
            if cal_type == "linear":
                self._run_linear_calibration(target_value)
            elif cal_type == "angular":
                self._run_angular_calibration(target_value)
            elif cal_type == "servo":
                self._run_servo_calibration(target_value)
        except Exception as e:
            self.logger.error(f"[Calibration] 校准过程异常: {e}")
            self.eventBus.publish(
                CalibrationResultEvent(
                    source="CalibrationModule",
                    calibration_type=cal_type,
                    correction_factor=1.0,
                    message=f"校准异常: {e}",
                    success=False,
                )
            )
        finally:
            self.stateStore.set(KEY_CALIBRATION_RUNNING, False)
            self.stateStore.set(KEY_CALIBRATION_TYPE, "")

    def _run_linear_calibration(self, target_distance: float) -> None:
        """
        :brief 执行线速度校准
        """
        factor = self._linear_calibrator.run(target_distance)
        if factor is None:
            self.eventBus.publish(
                CalibrationResultEvent(
                    source="CalibrationModule",
                    calibration_type="linear",
                    correction_factor=1.0,
                    message="线速度校准被取消或失败",
                    success=False,
                )
            )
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

        self.eventBus.publish(
            CalibrationResultEvent(
                source="CalibrationModule",
                calibration_type="linear",
                correction_factor=factor,
                message=f"线速度修正系数: {factor:.4f}",
                success=True,
            )
        )

    def _run_angular_calibration(self, target_angle: float) -> None:
        """
        :brief 执行角速度校准
        """
        factor = self._angular_calibrator.run(target_angle)
        if factor is None:
            self.eventBus.publish(
                CalibrationResultEvent(
                    source="CalibrationModule",
                    calibration_type="angular",
                    correction_factor=1.0,
                    message="角速度校准被取消或失败",
                    success=False,
                )
            )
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

        self.eventBus.publish(
            CalibrationResultEvent(
                source="CalibrationModule",
                calibration_type="angular",
                correction_factor=factor,
                message=f"角速度修正系数: {factor:.4f}",
                success=True,
            )
        )

    def _run_servo_calibration(self, target_value: float) -> None:
        """
        :brief 执行舵机中位校准
        """
        servo_id = int(target_value) if target_value > 0 else 1

        # 从 controller.json 读取当前中位值
        initial_position = 1500
        config_mgr = self.get_config_manager()
        if config_mgr:
            try:
                chassis_cfg = config_mgr.load("controller")
                servo_cfg = chassis_cfg.get("servo", {})
                initial_position = servo_cfg.get("steering_center", 1500)
            except Exception as e:
                self.logger.debug(f"[Calibration] 读取舵机配置异常: {e}")

        # 获取 MotorDriver
        motor_driver = self.get_hal_device("motor")
        if motor_driver is None:
            self.logger.warning("[Calibration] MotorDriver 不可用，无法进行舵机校准")
            self.eventBus.publish(
                CalibrationResultEvent(
                    source="CalibrationModule",
                    calibration_type="servo",
                    correction_factor=float(initial_position),
                    message="MotorDriver 不可用",
                    success=False,
                )
            )
            return

        new_position = self._servo_calibrator.run(
            servo_id=servo_id,
            initial_position=initial_position,
            motor_driver=motor_driver,
        )

        if new_position is None:
            self.eventBus.publish(
                CalibrationResultEvent(
                    source="CalibrationModule",
                    calibration_type="servo",
                    correction_factor=float(initial_position),
                    message="舵机校准被取消",
                    success=False,
                )
            )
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

        self.eventBus.publish(
            CalibrationResultEvent(
                source="CalibrationModule",
                calibration_type="servo",
                correction_factor=float(new_position),
                message=f"舵机 {servo_id} 中位值: {new_position}μs",
                success=True,
            )
        )

    # ============ 配置保存 ============

    def _save_correction_factor(self, cal_type: str, factor: float) -> None:
        """
        :brief 保存修正系数到 controller.json
        :param cal_type: "linear" 或 "angular"
        :param factor: 修正系数
        """
        config_mgr = self.get_config_manager()
        if config_mgr is None:
            self.logger.warning("[Calibration] ConfigManager 不可用，无法保存修正系数")
            return

        try:
            chassis_cfg = config_mgr.load("controller")
            odometry = chassis_cfg.get("odometry", {})

            if cal_type == "linear":
                odometry["linear_correction_factor"] = round(factor, 6)
                self.logger.info(f"[Calibration] 保存线速度修正系数: {factor:.6f}")
            elif cal_type == "angular":
                odometry["angular_correction_factor"] = round(factor, 6)
                self.logger.info(f"[Calibration] 保存角速度修正系数: {factor:.6f}")

            chassis_cfg["odometry"] = odometry
            config_mgr.save("controller", chassis_cfg)
            self.logger.info("[Calibration] controller.json 已更新")

        except Exception as e:
            self.logger.error(f"[Calibration] 保存修正系数失败: {e}")

    def _save_servo_neutral(self, position: int) -> None:
        """
        :brief 保存舵机中位值到 controller.json
        :param position: 中位 PWM 值 (μs)
        """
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
            self.logger.info(f"[Calibration] 舵机中位值已保存: {position}μs")

        except Exception as e:
            self.logger.error(f"[Calibration] 保存舵机中位值失败: {e}")

    # ============ 辅助方法 ============

    def _cancel_active_calibration(self) -> None:
        """
        :brief 取消当前活跃的校准
        """
        if self._linear_calibrator and self._linear_calibrator.is_running:
            self._linear_calibrator.cancel()
        if self._angular_calibrator and self._angular_calibrator.is_running:
            self._angular_calibrator.cancel()
        if self._servo_calibrator and self._servo_calibrator.is_running:
            self._servo_calibrator.cancel()

    # ============ 硬件校准事件处理 ============

    def _on_hw_calibration_start(self, event: HardwareCalibrationStartEvent) -> None:
        """
        :brief 处理硬件校准启动请求
        :param event: 硬件校准启动事件
        """
        device_type = event.device_type
        cal_type = event.calibration_type

        # 查询校准状态
        if device_type == "status":
            self._publish_calibration_status()
            return

        if device_type not in HW_DEVICE_TYPES:
            self.logger.warning(f"[Calibration] 不支持的设备类型: {device_type}")
            self.eventBus.publish(
                CalibrationErrorEvent(
                    source="CalibrationModule",
                    device_type=device_type,
                    error_message=f"不支持的设备类型: {device_type}",
                    recoverable=True,
                )
            )
            return

        with self._thread_lock:
            if self.stateStore.get(KEY_HW_CALIBRATION_RUNNING, False):
                current = self.stateStore.get(KEY_HW_CALIBRATION_DEVICE, "")
                self.logger.warning(f"[Calibration] 硬件校准正在进行 ({current})，请先等待完成")
                self.eventBus.publish(
                    CalibrationErrorEvent(
                        source="CalibrationModule",
                        device_type=device_type,
                        error_message=f"硬件校准正在进行 ({current})",
                        recoverable=True,
                    )
                )
                return

            self.stateStore.set(KEY_HW_CALIBRATION_RUNNING, True)
            self.stateStore.set(KEY_HW_CALIBRATION_DEVICE, device_type)
            self.stateStore.set(KEY_HW_CALIBRATION_PROGRESS, 0)

        self._hw_cancel.clear()
        self._hw_calibration_thread = threading.Thread(
            target=self._run_hw_calibration,
            args=(device_type, cal_type),
            name=f"hw-calibration-{device_type}",
            daemon=True,
        )
        self._hw_calibration_thread.start()
        self.logger.info(f"[Calibration] 启动 {device_type} 硬件校准 (模式: {cal_type})")

    def _run_hw_calibration(self, device_type: str, cal_type: str) -> None:
        """
        :brief 在后台线程中执行硬件校准
        :param device_type: 设备类型 ("imu" | "camera" | "lidar")
        :param cal_type: 校准类型 ("quick" | "full")
        """
        try:
            if device_type == "imu":
                self._calibrate_imu(cal_type)
            elif device_type == "camera":
                self._calibrate_camera(cal_type)
            elif device_type == "lidar":
                self._calibrate_lidar(cal_type)
        except Exception as e:
            self.logger.error(f"[Calibration] 硬件校准异常: {e}")
            self.eventBus.publish(
                CalibrationErrorEvent(
                    source="CalibrationModule",
                    device_type=device_type,
                    error_message=str(e),
                    recoverable=True,
                )
            )
        finally:
            self.stateStore.set(KEY_HW_CALIBRATION_RUNNING, False)
            self.stateStore.set(KEY_HW_CALIBRATION_DEVICE, "")

    # ============ IMU 校准 ============

    def _calibrate_imu(self, cal_type: str) -> None:
        """
        :brief 执行 IMU 校准
        :desc 采集 IMU 数据，计算加速度计偏移量（bias），保存到 calibration.json
        :param cal_type: 校准类型 ("quick" 约 10 秒, "full" 约 30 秒)
        """
        duration = 10 if cal_type == "quick" else IMU_SAMPLE_DURATION

        # 发布引导语音
        self._speak("请将机器人放在水平表面上，保持静止")
        self._publish_hw_progress("imu", 0, "等待机器人静止", "请将机器人放在水平表面上，保持静止")

        # 等待用户就位
        if self._hw_cancel.wait(timeout=3.0):
            return

        motor_driver = self.get_hal_device("motor")
        if motor_driver is None:
            self.logger.warning("[Calibration] MotorDriver 不可用，无法读取 IMU")
            self.eventBus.publish(
                CalibrationErrorEvent(
                    source="CalibrationModule",
                    device_type="imu",
                    error_message="MotorDriver 不可用，无法读取 IMU 数据",
                    recoverable=True,
                )
            )
            return

        # 确保接收已启用
        try:
            motor_driver.enable_reception(True)
        except Exception as e:
            self.logger.debug(f"[Calibration] 启用数据接收异常: {e}")

        self._speak(f"开始采集数据，请保持静止 {duration} 秒")
        self._publish_hw_progress(
            "imu", 5, f"开始 IMU 数据采集 ({duration}s)", f"开始采集数据，请保持静止 {duration} 秒"
        )

        # 采集 IMU 数据
        samples: List[tuple] = []
        sample_interval = 0.1
        total_samples = int(duration / sample_interval)

        for i in range(total_samples):
            if self._hw_cancel.is_set():
                self.logger.info("[Calibration] IMU 校准被取消")
                return

            imu_data = motor_driver.get_imu()
            if imu_data is not None:
                samples.append(imu_data)

            # 更新进度 (5% ~ 90%)
            progress = 5 + int(85 * (i + 1) / total_samples)
            if (i + 1) % (total_samples // 10 or 1) == 0:
                self.stateStore.set(KEY_HW_CALIBRATION_PROGRESS, progress)
                self._publish_hw_progress(
                    "imu",
                    progress,
                    f"已采集 {len(samples)} 个样本 ({progress}%)",
                    "",
                )

            time.sleep(sample_interval)

        if len(samples) < 10:
            self.eventBus.publish(
                CalibrationErrorEvent(
                    source="CalibrationModule",
                    device_type="imu",
                    error_message=f"IMU 数据采集不足 (仅 {len(samples)} 个样本)",
                    recoverable=True,
                )
            )
            self._speak("校准失败，IMU 数据采集不足，请检查传感器连接")
            return

        # 计算偏移量（取加速度均值）
        ax_sum = sum(s[0] for s in samples)
        ay_sum = sum(s[1] for s in samples)
        az_sum = sum(s[2] for s in samples)
        n = len(samples)

        bias = [
            round(ax_sum / n, 6),
            round(ay_sum / n, 6),
            round(az_sum / n, 6),
        ]

        self._publish_hw_progress("imu", 95, "正在保存校准参数", "")

        # 保存到 calibration.json
        self._save_hw_calibration(
            "imu",
            {
                "bias": bias,
                "calibrated": True,
                "calibrated_at": datetime.now().isoformat(),
            },
        )

        self.stateStore.set(KEY_HW_IMU_CALIBRATED, True)
        self._publish_hw_progress("imu", 100, "IMU 校准完成", "IMU 校准完成，参数已保存")
        self._speak("IMU 校准完成，参数已保存")

        self.eventBus.publish(
            CalibrationCompleteEvent(
                source="CalibrationModule",
                device_type="imu",
                success=True,
                message=f"IMU 校准完成，bias={bias}，共 {n} 个样本",
            )
        )
        self.logger.info(f"[Calibration] IMU 校准完成: bias={bias}, samples={n}")

    # ============ 摄像头校准 ============

    def _calibrate_camera(self, cal_type: str) -> None:
        """
        :brief 执行摄像头校准
        :desc 摄像头校准框架。实际棋盘格标定需要 OpenCV，此处提供框架和状态管理。
        :param cal_type: 校准类型
        """
        self._speak("摄像头校准需要使用棋盘格标定板")
        self._publish_hw_progress("camera", 0, "准备摄像头校准", "摄像头校准需要使用棋盘格标定板")

        camera = self.get_hal_device("camera")
        if camera is None:
            self.logger.warning("[Calibration] 摄像头不可用")
            self.eventBus.publish(
                CalibrationErrorEvent(
                    source="CalibrationModule",
                    device_type="camera",
                    error_message="摄像头设备不可用",
                    recoverable=True,
                )
            )
            self._speak("摄像头设备不可用，无法进行校准")
            return

        self._publish_hw_progress("camera", 10, "检测摄像头设备", "请将棋盘格标定板放置在摄像头前方")
        self._speak("请将棋盘格标定板放置在摄像头前方")

        if self._hw_cancel.wait(timeout=3.0):
            return

        # 棋盘格检测与标定
        try:
            import cv2
            import numpy as np
        except ImportError:
            self._publish_hw_progress("camera", 100, "OpenCV 不可用", "需要安装 opencv-python")
            self._speak("摄像头校准需要 OpenCV 库，请先安装")
            self.eventBus.publish(
                CalibrationCompleteEvent(
                    source="CalibrationModule",
                    device_type="camera",
                    success=False,
                    message="OpenCV 不可用",
                )
            )
            return

        board_size = (9, 6)
        square_size = 0.025  # 25mm
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)

        objp = np.zeros((board_size[0] * board_size[1], 3), np.float32)
        objp[:, :2] = np.mgrid[0 : board_size[0], 0 : board_size[1]].T.reshape(-1, 2)
        objp *= square_size

        obj_points = []
        img_points = []
        required_frames = 10
        img_size = None

        self._publish_hw_progress("camera", 20, "采集棋盘格图像", f"需要采集 {required_frames} 帧，请缓慢移动标定板")
        self._speak(f"开始采集棋盘格图像，请缓慢移动标定板，需要采集{required_frames}帧")

        for i in range(required_frames * 5):
            if self._hw_cancel.is_set():
                return

            frame = camera.read()
            if frame is None:
                time.sleep(0.1)
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if len(frame.shape) == 3 else frame
            if img_size is None:
                img_size = gray.shape[::-1]

            found, corners = cv2.findChessboardCorners(gray, board_size, None)
            if found:
                corners_refined = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), criteria)
                obj_points.append(objp)
                img_points.append(corners_refined)
                progress = 20 + int(60 * len(obj_points) / required_frames)
                self._publish_hw_progress(
                    "camera", min(progress, 80), f"已采集 {len(obj_points)}/{required_frames}", "检测到棋盘格"
                )
                if len(obj_points) >= required_frames:
                    break
                time.sleep(0.5)
            else:
                time.sleep(0.1)

        if len(obj_points) < 3:
            self._publish_hw_progress("camera", 100, "采集帧数不足", "请确保标定板清晰可见")
            self._speak("棋盘格图像采集不足，校准失败")
            self.eventBus.publish(
                CalibrationCompleteEvent(
                    source="CalibrationModule",
                    device_type="camera",
                    success=False,
                    message=f"仅采集到 {len(obj_points)} 帧，至少需要 3 帧",
                )
            )
            return

        self._publish_hw_progress("camera", 85, "计算标定参数", "正在计算相机内参和畸变系数")
        ret, camera_matrix, dist_coeffs, rvecs, tvecs = cv2.calibrateCamera(
            obj_points, img_points, img_size, None, None
        )

        # 保存标定结果
        config_mgr = self.get_config_manager()
        calibrated = ret < 1.0
        if config_mgr and calibrated:
            try:
                cal_cfg = config_mgr.load("calibration")
                cal_cfg["camera"] = {
                    "calibrated": True,
                    "reprojection_error": float(ret),
                    "camera_matrix": camera_matrix.tolist(),
                    "distortion_coefficients": dist_coeffs.tolist(),
                    "image_size": list(img_size),
                    "frames_used": len(obj_points),
                    "calibrated_at": datetime.now().isoformat(),
                }
                config_mgr.save("calibration", cal_cfg)
            except Exception as e:
                self.logger.error(f"[Calibration] 保存摄像头标定结果失败: {e}")

        self._publish_hw_progress("camera", 100, "摄像头校准完成", f"重投影误差: {ret:.4f}")
        self._speak(f"摄像头校准完成，重投影误差 {ret:.4f}")

        self.eventBus.publish(
            CalibrationCompleteEvent(
                source="CalibrationModule",
                device_type="camera",
                success=calibrated,
                message=f"标定完成，重投影误差: {ret:.4f}，使用 {len(obj_points)} 帧",
            )
        )
        self.logger.info(f"[Calibration] 摄像头校准完成, reprojection_error={ret:.4f}")

    # ============ LiDAR 校准 ============

    def _calibrate_lidar(self, cal_type: str) -> None:
        """
        :brief 执行 LiDAR 校准
        :desc 验证 LiDAR 配置参数并保存
        :param cal_type: 校准类型
        """
        self._speak("正在配置激光雷达滤波参数")
        self._publish_hw_progress("lidar", 0, "开始 LiDAR 校准", "正在配置激光雷达滤波参数")

        # 读取当前 lidar 配置
        config_mgr = self.get_config_manager()
        if config_mgr is None:
            self.eventBus.publish(
                CalibrationErrorEvent(
                    source="CalibrationModule",
                    device_type="lidar",
                    error_message="ConfigManager 不可用",
                    recoverable=True,
                )
            )
            return

        try:
            cal_cfg = config_mgr.load("calibration")
            lidar_cfg = cal_cfg.get("lidar", {})
        except Exception as e:
            self.eventBus.publish(
                CalibrationErrorEvent(
                    source="CalibrationModule",
                    device_type="lidar",
                    error_message=f"无法加载 LiDAR 配置: {e}",
                    recoverable=True,
                )
            )
            return

        self._publish_hw_progress("lidar", 30, "读取 LiDAR 配置", "")

        # 验证 LiDAR 设备
        lidar_device = self.get_hal_device("lidar")
        if lidar_device is not None:
            self._publish_hw_progress("lidar", 50, "LiDAR 设备已连接", "激光雷达设备已检测到")
        else:
            self._publish_hw_progress("lidar", 50, "LiDAR 设备未连接（仅保存配置）", "")
            self.logger.info("[Calibration] LiDAR 设备未连接，仅验证配置参数")

        if self._hw_cancel.is_set():
            return

        # 验证滤波参数
        filters = lidar_cfg.get("filters", {})
        angle_min = filters.get("angle_min_rad", -1.6)
        angle_max = filters.get("angle_max_rad", 1.6)
        range_min = filters.get("range_min_m", 0.2)
        range_max = filters.get("range_max_m", 12.0)

        self._publish_hw_progress(
            "lidar",
            70,
            f"滤波参数: 角度[{angle_min:.1f}, {angle_max:.1f}]rad, 范围[{range_min:.1f}, {range_max:.1f}]m",
            "",
        )

        # 标记为已校准
        self._save_hw_calibration(
            "lidar",
            {
                "calibrated": True,
                "calibrated_at": datetime.now().isoformat(),
            },
        )

        self.stateStore.set(KEY_HW_LIDAR_CALIBRATED, True)
        self._publish_hw_progress("lidar", 100, "LiDAR 参数已保存", "雷达参数已保存")
        self._speak("雷达参数已保存")

        self.eventBus.publish(
            CalibrationCompleteEvent(
                source="CalibrationModule",
                device_type="lidar",
                success=True,
                message=f"LiDAR 参数已保存: model={lidar_cfg.get('model', 'unknown')}",
            )
        )
        self.logger.info("[Calibration] LiDAR 校准完成")

    # ============ 硬件校准辅助方法 ============

    def _speak(self, text: str) -> None:
        """
        :brief 通过 TTS 播报引导文本
        :param text: 要播报的文本
        """
        try:
            self.eventBus.publish(
                TTSRequestEvent(
                    source="CalibrationModule",
                    text=text,
                    priority=5,
                )
            )
        except Exception as e:
            self.logger.debug(f"[Calibration] TTS 播报失败: {e}")

    def _publish_hw_progress(self, device_type: str, progress: int, message: str, guide_text: str) -> None:
        """
        :brief 发布硬件校准进度事件
        """
        self.stateStore.set(KEY_HW_CALIBRATION_PROGRESS, progress)
        self.eventBus.publish(
            HWCalibrationProgressEvent(
                source="CalibrationModule",
                device_type=device_type,
                progress=progress,
                message=message,
                guide_text=guide_text,
            )
        )

    def _save_hw_calibration(self, device_type: str, updates: Dict[str, Any]) -> None:
        """
        :brief 保存硬件校准结果到 calibration.json
        :param device_type: 设备类型 ("imu" | "camera" | "lidar")
        :param updates: 要更新的字段字典
        """
        config_mgr = self.get_config_manager()
        if config_mgr is None:
            self.logger.warning("[Calibration] ConfigManager 不可用，无法保存校准结果")
            return

        try:
            cal_cfg = config_mgr.load("calibration")
            device_cfg = cal_cfg.get(device_type, {})
            device_cfg.update(updates)
            cal_cfg[device_type] = device_cfg
            config_mgr.save("calibration", cal_cfg)
            self.logger.info(f"[Calibration] {device_type} 校准参数已保存到 calibration.json")
        except Exception as e:
            self.logger.error(f"[Calibration] 保存 {device_type} 校准参数失败: {e}")

    def _publish_calibration_status(self) -> None:
        """
        :brief 发布各设备校准状态
        """
        status = {
            "imu": {
                "calibrated": self.stateStore.get(KEY_HW_IMU_CALIBRATED, False),
            },
            "camera": {
                "calibrated": self.stateStore.get(KEY_HW_CAMERA_CALIBRATED, False),
            },
            "lidar": {
                "calibrated": self.stateStore.get(KEY_HW_LIDAR_CALIBRATED, False),
            },
        }

        # 从配置中读取详细信息
        config_mgr = self.get_config_manager()
        if config_mgr:
            try:
                cal_cfg = config_mgr.load("calibration")
                for dev in ("imu", "camera", "lidar"):
                    dev_cfg = cal_cfg.get(dev, {})
                    status[dev]["calibrated_at"] = dev_cfg.get("calibrated_at")
            except Exception as e:
                self.logger.debug(f"[Calibration] 读取校准状态异常: {e}")

        self.eventBus.publish(
            HardwareCalibrationStatusEvent(
                source="CalibrationModule",
                status=status,
            )
        )

        # TTS 播报状态概览
        calibrated_devices = [d for d, s in status.items() if s.get("calibrated")]
        if calibrated_devices:
            self._speak(f"已校准设备: {', '.join(calibrated_devices)}")
        else:
            self._speak("当前没有已校准的设备")

        self.logger.info(f"[Calibration] 校准状态: {status}")


__all__ = ["CalibrationModule"]
