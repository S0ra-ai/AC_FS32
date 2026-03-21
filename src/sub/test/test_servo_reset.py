'''
:brief 舵机复位测试脚本
:desc
    测试 MotorDriver.servo_reset_to_home() 功能。
    1. 初始化 HAL 电机驱动
    2. 读取 hal.json 中 home_positions 配置
    3. 将所有舵机移动到 home 位置
    4. 退出时自动复位 (atexit 钩子)

    使用方法: python test_servo_reset.py
    支持 Ctrl+C 安全中断。

:author AI
:date 2026/03/22
:version 1.0.0
:history
    1.0.0 - 2026/03/22
        :brief 初始版本
'''
import sys
import json
import time
import atexit
import signal
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from config import CONFIG_PATH

import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(name)s] %(levelname)s: %(message)s')
logger = logging.getLogger("TestServoReset")

# 全局引用，供 atexit 使用
_motor = None
_home_positions = None


def _load_hal_config():
    '''加载 HAL 配置并返回 home_positions'''
    hal_json = Path(CONFIG_PATH) / "hal.json"
    if not hal_json.exists():
        logger.warning("hal.json 不存在，使用默认 home_positions")
        return {"pwm": [[1, 1500]], "bus": [[1, 500]]}
    
    with open(hal_json, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    motor_cfg = config.get("motor", {})
    return motor_cfg.get("home_positions", {"pwm": [[1, 1500]], "bus": [[1, 500]]})


def _reset_on_exit():
    '''atexit 钩子: 退出时自动复位舵机'''
    global _motor, _home_positions
    if _motor is not None and _motor.is_connected():
        logger.info("[Reset] 正在复位舵机到 home 位置...")
        _motor.servo_reset_to_home(duration=500, home_positions=_home_positions)
        time.sleep(0.6)
        logger.info("[Reset] 舵机已复位")


def main():
    global _motor, _home_positions
    
    _home_positions = _load_hal_config()
    logger.info(f"[Config] home_positions: {_home_positions}")
    
    # 初始化电机驱动
    hal_json = Path(CONFIG_PATH) / "hal.json"
    with open(hal_json, 'r', encoding='utf-8') as f:
        hal_config = json.load(f)
    
    motor_cfg = hal_config.get("motor", {})
    device = motor_cfg.get("device", "/dev/rrc")
    baudrate = motor_cfg.get("baudrate", 1000000)
    timeout = motor_cfg.get("timeout", 0.5)
    
    # 平台检测
    import platform
    if platform.system() == "Windows":
        logger.info("[Platform] Windows 环境，使用模拟模式")
        logger.info("[Test] PWM 舵机 home: %s", _home_positions.get("pwm", []))
        logger.info("[Test] 总线舵机 home: %s", _home_positions.get("bus", []))
        logger.info("[Test] servo_reset_to_home() 在 Windows 上为 mock 调用，跳过实际通信")
        return
    
    from core.hal.motor_driver import MotorDriver
    _motor = MotorDriver(device=device, baudrate=baudrate, timeout=timeout)
    
    # 注册 atexit 钩子
    atexit.register(_reset_on_exit)
    
    if not _motor.open():
        logger.error("[Init] 无法打开串口 %s", device)
        return
    
    logger.info("[Init] 电机驱动已连接: %s @ %d", device, baudrate)
    
    # 测试 1: 复位到 home
    logger.info("[Test 1] 复位所有舵机到 home 位置...")
    result = _motor.servo_reset_to_home(duration=800, home_positions=_home_positions)
    logger.info("[Test 1] 结果: %s", "成功" if result else "失败")
    time.sleep(1.0)
    
    # 测试 2: 移动到非 home 位置
    pwm_homes = _home_positions.get("pwm", [])
    if pwm_homes:
        test_pos = [[sid, 1000] for sid, _ in pwm_homes[:2]]
        logger.info("[Test 2] 移动 PWM 舵机到测试位置: %s", test_pos)
        _motor.pwm_servo_set_position(500, test_pos)
        time.sleep(1.0)
    
    # 测试 3: 再次复位
    logger.info("[Test 3] 再次复位到 home...")
    result = _motor.servo_reset_to_home(duration=500, home_positions=_home_positions)
    logger.info("[Test 3] 结果: %s", "成功" if result else "失败")
    time.sleep(1.0)
    
    logger.info("[Done] 测试完成。退出时 atexit 将自动复位。")


if __name__ == '__main__':
    signal.signal(signal.SIGINT, lambda s, f: sys.exit(0))
    main()
