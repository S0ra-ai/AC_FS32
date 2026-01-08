#!/usr/bin/env python3
# coding=utf-8

"""
:brief 阿克曼底盘综合测试脚本
:desc 测试前进 / 后退 / 左右转，并在运动前中后监控电压温度等状态
"""

import time
from controller import AckermannChassisController
from config import AckermannConfig


def main():

    print("=== 初始化底盘控制器 ===")
    cfg = AckermannConfig()
    car = AckermannChassisController(cfg)

    # --------------------------------------------------------
    #  1️⃣ 前进 2 秒 并实时监测
    # --------------------------------------------------------
    print("\n>>> 测试：前进 2 秒")
    car.drive_with_monitor(
        linear_speed=0.6,
        angular_speed=0.0,
        duration=2.0,
        interval=0.3,
    )

    time.sleep(1)

    # --------------------------------------------------------
    #  2️⃣ 左转 2 秒 并实时监测
    # --------------------------------------------------------
    print("\n>>> 测试：左转 2 秒")
    car.drive_with_monitor(
        linear_speed=0.5,
        angular_speed=0.6,
        duration=2.0,
        interval=0.3,
    )

    time.sleep(1)

    # --------------------------------------------------------
    #  3️⃣ 右转 2 秒 并实时监测
    # --------------------------------------------------------
    print("\n>>> 测试：右转 2 秒")
    car.drive_with_monitor(
        linear_speed=0.5,
        angular_speed=-0.6,
        duration=2.0,
        interval=0.3,
    )

    time.sleep(1)

    # --------------------------------------------------------
    #  4️⃣ 停车
    # --------------------------------------------------------
    print("\n>>> 停车")
    car.stop()

    print("\n=== 测试完成 ===")


if __name__ == "__main__":
    main()
