'''
:brief 小狗机器人舵机测试脚本
:desc 
    逐步测试四足（小狗）机器人的总线舵机，每步间隔 5 秒供肉眼观察。
    直接通过 MotorDriver 操控总线舵机，不依赖底盘控制器。
    
    测试内容：
    1. 读取所有舵机当前位置
    2. 全部舵机回中（500）
    3. 单腿抬起/放下
    4. 全部腿交替运动（踏步）
    5. 简单站立姿态
    6. 简单蹲下姿态
    7. 全部舵机掉电（松力）

    使用方法：python test_dog_servos.py
    支持 Ctrl+C 安全中断，退出时自动掉电。

:author AI
:date 2026/03/15
:version 1.0.0
:history
    1.0.0 - 2026/03/15
        :brief 初始版本
'''
import sys
import time
import logging
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
)
logger = logging.getLogger("TestDogServos")

# ============ 小狗舵机配置 ============
# 根据实际接线修改舵机 ID
# 四足机器人每条腿一般有 2~3 个舵机（髋关节、膝关节、可选肩关节）
# 以下假设 8 舵机配置（每腿 2 个），ID 1-8
# 修改这里适配你的实际接线

LEG_SERVOS = {
    "left_front":  {"hip": 1, "knee": 2},   # 左前腿
    "right_front": {"hip": 3, "knee": 4},   # 右前腿
    "left_rear":   {"hip": 5, "knee": 6},   # 左后腿
    "right_rear":  {"hip": 7, "knee": 8},   # 右后腿
}

ALL_SERVO_IDS = []
for leg in LEG_SERVOS.values():
    ALL_SERVO_IDS.extend(leg.values())

# 舵机位置范围: 0-1000，中位 500
POS_CENTER = 500    # 中位
POS_STAND_HIP = 500   # 站立时髋关节位置
POS_STAND_KNEE = 300  # 站立时膝关节位置（腿伸直）
POS_SQUAT_KNEE = 650  # 蹲下时膝关节位置（腿弯曲）
POS_LIFT_KNEE = 200   # 抬腿时膝关节位置

WAIT = 5        # 每步观察间隔
MOVE_DURATION = 500  # 舵机运动时间 (ms)

# ============ 辅助函数 ============

def create_motor_driver():
    '''创建并连接 MotorDriver'''
    from core.hal.motor_driver import MotorDriver
    
    # 从配置读取串口参数
    try:
        import json
        hal_config_path = project_root.parent / "config" / "hal.json"
        with open(hal_config_path, 'r', encoding='utf-8') as f:
            hal_config = json.load(f)
        device = hal_config.get("motor", {}).get("device", "/dev/rrc")
        baudrate = hal_config.get("motor", {}).get("baudrate", 1000000)
    except Exception:
        device = "/dev/rrc"
        baudrate = 1000000
    
    logger.info(f"连接 MotorDriver: {device} @ {baudrate}")
    motor = MotorDriver(device=device, baudrate=baudrate)
    
    if not motor.open():
        logger.error("MotorDriver 连接失败！请检查串口设备。")
        sys.exit(1)
    
    motor.enable_reception(True)
    logger.info("MotorDriver 连接成功")
    return motor


def wait(msg: str):
    logger.info(f">>> 等待 {WAIT} 秒观察: {msg}")
    time.sleep(WAIT)


def read_all_positions(motor) -> dict:
    '''读取所有舵机当前位置'''
    positions = {}
    for leg_name, servos in LEG_SERVOS.items():
        for joint, servo_id in servos.items():
            pos = motor.bus_servo_read_position(servo_id)
            positions[f"{leg_name}.{joint}(ID={servo_id})"] = pos
    return positions


def set_all_servos(motor, hip_pos: int, knee_pos: int, duration: int = MOVE_DURATION):
    '''设置所有腿到指定位置'''
    positions = []
    for leg in LEG_SERVOS.values():
        positions.append([leg["hip"], hip_pos])
        positions.append([leg["knee"], knee_pos])
    motor.bus_servo_set_position(duration, positions)


def release_all_servos(motor):
    '''释放所有舵机扭矩（掉电松力）'''
    for servo_id in ALL_SERVO_IDS:
        motor.bus_servo_enable_torque(servo_id, False)


# ============ 测试步骤 ============

def run_tests(motor):
    # ---- 1. 读取当前位置 ----
    logger.info("==== 测试 1: 读取所有舵机当前位置 ====")
    positions = read_all_positions(motor)
    for name, pos in positions.items():
        status = f"{pos}" if pos is not None else "读取失败"
        logger.info(f"  {name}: {status}")
    wait("查看舵机位置读数")

    # ---- 2. 全部回中 ----
    logger.info("==== 测试 2: 全部舵机回中 (500) ====")
    set_all_servos(motor, POS_CENTER, POS_CENTER, 1000)
    wait("所有舵机应移动到中位")

    # ---- 3. 站立姿态 ----
    logger.info("==== 测试 3: 站立姿态 ====")
    set_all_servos(motor, POS_STAND_HIP, POS_STAND_KNEE, 800)
    wait("小狗应进入站立姿态")

    # ---- 4. 左前腿抬起 ----
    logger.info("==== 测试 4: 左前腿抬起 ====")
    lf = LEG_SERVOS["left_front"]
    motor.bus_servo_set_position(MOVE_DURATION, [
        [lf["knee"], POS_LIFT_KNEE],
    ])
    wait("左前腿应抬起")

    # ---- 5. 左前腿放下 ----
    logger.info("==== 测试 5: 左前腿放下（恢复站立） ====")
    motor.bus_servo_set_position(MOVE_DURATION, [
        [lf["knee"], POS_STAND_KNEE],
    ])
    wait("左前腿应放回站立位置")

    # ---- 6. 右前腿抬起 ----
    logger.info("==== 测试 6: 右前腿抬起 ====")
    rf = LEG_SERVOS["right_front"]
    motor.bus_servo_set_position(MOVE_DURATION, [
        [rf["knee"], POS_LIFT_KNEE],
    ])
    wait("右前腿应抬起")

    # ---- 7. 右前腿放下 ----
    logger.info("==== 测试 7: 右前腿放下（恢复站立） ====")
    motor.bus_servo_set_position(MOVE_DURATION, [
        [rf["knee"], POS_STAND_KNEE],
    ])
    wait("右前腿应放回站立位置")

    # ---- 8. 蹲下 ----
    logger.info("==== 测试 8: 蹲下姿态 ====")
    set_all_servos(motor, POS_STAND_HIP, POS_SQUAT_KNEE, 800)
    wait("小狗应蹲下")

    # ---- 9. 站起 ----
    logger.info("==== 测试 9: 重新站起 ====")
    set_all_servos(motor, POS_STAND_HIP, POS_STAND_KNEE, 800)
    wait("小狗应站起来")

    # ---- 10. 踏步（交替抬腿） ----
    logger.info("==== 测试 10: 踏步（对角腿交替） ====")
    lf = LEG_SERVOS["left_front"]
    rr = LEG_SERVOS["right_rear"]
    rf = LEG_SERVOS["right_front"]
    lr = LEG_SERVOS["left_rear"]

    for i in range(3):
        logger.info(f"  踏步 {i+1}/3 - 左前+右后抬起")
        motor.bus_servo_set_position(300, [
            [lf["knee"], POS_LIFT_KNEE],
            [rr["knee"], POS_LIFT_KNEE],
        ])
        time.sleep(0.5)

        motor.bus_servo_set_position(300, [
            [lf["knee"], POS_STAND_KNEE],
            [rr["knee"], POS_STAND_KNEE],
        ])
        time.sleep(0.3)

        logger.info(f"  踏步 {i+1}/3 - 右前+左后抬起")
        motor.bus_servo_set_position(300, [
            [rf["knee"], POS_LIFT_KNEE],
            [lr["knee"], POS_LIFT_KNEE],
        ])
        time.sleep(0.5)

        motor.bus_servo_set_position(300, [
            [rf["knee"], POS_STAND_KNEE],
            [lr["knee"], POS_STAND_KNEE],
        ])
        time.sleep(0.3)

    wait("应看到对角腿交替踏步 3 次")

    # ---- 11. 回中后掉电 ----
    logger.info("==== 测试 11: 回中后掉电 ====")
    set_all_servos(motor, POS_CENTER, POS_CENTER, 800)
    time.sleep(1)
    release_all_servos(motor)
    wait("所有舵机应回中后松力（可以手动掰动）")

    logger.info("==== 全部测试完成 ====")


# ============ 入口 ============

def main():
    logger.info("=" * 50)
    logger.info("  小狗机器人舵机测试")
    logger.info("  Ctrl+C 安全退出（自动掉电）")
    logger.info("=" * 50)
    logger.info("")
    logger.info("舵机配置:")
    for leg_name, servos in LEG_SERVOS.items():
        ids = ", ".join(f"{j}=ID{sid}" for j, sid in servos.items())
        logger.info(f"  {leg_name}: {ids}")
    logger.info("")

    motor = create_motor_driver()

    try:
        run_tests(motor)
    except KeyboardInterrupt:
        logger.warning("\n用户中断，正在安全退出...")
    finally:
        logger.info("释放所有舵机...")
        try:
            release_all_servos(motor)
        except Exception:
            pass
        motor.close()
        logger.info("MotorDriver 已关闭")


if __name__ == "__main__":
    main()
