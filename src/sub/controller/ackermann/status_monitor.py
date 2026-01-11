#!/usr/bin/env python3
# coding=utf-8

'''
:brief 小车状态实时监测模块
:desc 读取并记录底盘运行状态（电压、IMU、按键等），集成错误处理功能

:author yy
:date 2026/01/09
:version 0.2.0
:history
    0.2.0 - 2026/01/09
        :brief 优化传感器数据读取
        :details 集成所有sdk.py支持的传感器数据读取
    0.1.0 - 2026/01/07
        :brief First Commit
'''

import time
import logging

logger = logging.getLogger(__name__)


class ChassisStatusMonitor:
    """
    :brief 小车运行状态监测
    """

    def __init__(self, board, controller_ref=None):
        """
        :param board: sdk.Board 实例
        :param controller_ref: AckermannChassisController，用于统一错误格式
        """
        self.board = board
        self.controller = controller_ref

    def _report(self, err_type: str, message: str, exc: Exception | None = None):
        """
        :brief 转发到控制器的错误处理（普通错误）
        """
        if self.controller and hasattr(self.controller, "_report_error"):
            self.controller._report_error(err_type, message, exc)
        else:
            logger.warning(f"[STATUS-ERROR] {err_type}: {message}")
            if exc:
                logger.exception(exc)

    def read_once(self) -> dict:
        """
        :brief 读取一次底盘状态
        :return: dict
        """

        voltage = None
        imu_data = None
        button_data = None
        gamepad_data = None
        sbus_data = None

        # ---------- Battery Voltage ----------
        try:
            voltage = self.board.get_battery()
        except Exception as e:
            self._report("READ_VOLTAGE_FAIL", "读取电池电压失败", e)

        # ---------- IMU Data ----------
        try:
            imu_data = self.board.get_imu()
        except Exception as e:
            self._report("READ_IMU_FAIL", "读取IMU数据失败", e)

        # ---------- Button Status ----------
        try:
            button_data = self.board.get_button()
        except Exception as e:
            self._report("READ_BUTTON_FAIL", "读取按键状态失败", e)

        # ---------- Gamepad Data ----------
        try:
            gamepad_data = self.board.get_gamepad()
        except Exception as e:
            self._report("READ_GAMEPAD_FAIL", "读取手柄数据失败", e)

        # ---------- SBUS Data ----------
        try:
            sbus_data = self.board.get_sbus()
        except Exception as e:
            self._report("READ_SBUS_FAIL", "读取SBUS数据失败", e)

        # 构建状态信息字符串
        status_info = f"[STATUS] Voltage={voltage} mAh"
        
        if imu_data:
            status_info += f", IMU=({imu_data[0]:.2f}, {imu_data[1]:.2f}, {imu_data[2]:.2f})"
        
        if button_data:
            status_info += f", Button={button_data}"
        
        logger.info(status_info)

        return {
            "voltage": voltage,
            "imu_data": imu_data,
            "button_data": button_data,
            "gamepad_data": gamepad_data,
            "sbus_data": sbus_data,
        }

    def monitor_during_motion(self, duration: float, interval: float = 0.3):
        """
        :brief 动作过程中周期采样
        """

        start = time.time()
        while time.time() - start < duration:
            self.read_once()
            time.sleep(interval)
    
    def get_comprehensive_status(self) -> dict:
        """
        :brief 获取综合状态信息
        :return: dict 包含所有传感器数据的综合状态
        """
        status = self.read_once()
        
        # 添加时间戳
        status["timestamp"] = time.time()
        
        return status