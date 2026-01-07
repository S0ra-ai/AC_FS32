#!/usr/bin/env python3
# coding=utf-8

"""
:brief 小车状态实时监测模块
:desc 读取并记录底盘运行状态（电压、温度、电流等），集成错误处理功能

:author yy
:date 2026/01/07
:version 0.1.0
:history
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
        temperature = None
        current = None

        # ---------- Voltage ----------
        try:
            voltage = self.board.get_voltage()
        except Exception as e:
            self._report("READ_VOLTAGE_FAIL", "读取电压失败", e)

        # ---------- Temperature ----------
        try:
            temperature = self.board.get_temperature()
        except Exception as e:
            self._report("READ_TEMPERATURE_FAIL", "读取温度失败", e)

        # ---------- Current ----------
        try:
            current = self.board.get_current()
        except Exception as e:
            self._report("READ_CURRENT_FAIL", "读取电流失败", e)

        logger.info(f"[STATUS] Voltage={voltage} V, Temp={temperature} °C, Current={current} A")

        return {
            "voltage": voltage,
            "temperature": temperature,
            "current": current,
        }

    def monitor_during_motion(self, duration: float, interval: float = 0.3):
        """
        :brief 动作过程中周期采样
        """

        start = time.time()
        while time.time() - start < duration:
            self.read_once()
            time.sleep(interval)