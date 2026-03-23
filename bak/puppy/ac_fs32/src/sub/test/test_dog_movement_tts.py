'''
:brief 小狗移动能力 + 语音播报综合测试
:desc 
    一站式测试小狗平台的舵机运动和 TTS 语音播报功能。
    通过 MainController 初始化系统，依次执行：
    1. TTS 语音播报测试
    2. 舵机读取 / 回中
    3. 站立 / 蹲下 / 踏步等动作
    4. 摄像头舵机定位（仰卧起坐观测位）
    每步附带语音提示，支持 Ctrl+C 安全退出。

    使用方法：python test_dog_movement_tts.py
    需在树莓派 (Linux/ARM) 上运行，连接 STM32 电机驱动板。

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''
import sys
import time
import json
import logging
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
)
logger = logging.getLogger("TestDogMovementTTS")

# ============ 舵机配置 ============
# 根据实际接线修改，默认 8 舵机（每腿 2 个）
LEG_SERVOS = {
    "left_front":  {"hip": 1, "knee": 2},
    "right_front": {"hip": 3, "knee": 4},
    "left_rear":   {"hip": 5, "knee": 6},
    "right_rear":  {"hip": 7, "knee": 8},
}

CAMERA_SERVO_ID = 9
ALL_SERVO_IDS = [CAMERA_SERVO_ID]
for leg in LEG_SERVOS.values():
    ALL_SERVO_IDS.extend(leg.values())

POS_CENTER = 500
POS_STAND_HIP = 500
POS_STAND_KNEE = 300
POS_SQUAT_KNEE = 650
POS_LIFT_KNEE = 200
CAMERA_OBSERVE = 500
CAMERA_REST = 150

WAIT = 4
MOVE_DURATION = 600


def create_main_controller():
    '''创建并初始化 MainController'''
    from core.MainController import MainController
    mc = MainController()
    mc.initialize()
    mc.setup_hardware()
    return mc


def get_motor(mc):
    '''获取 MotorDriver'''
    motor = mc.get_hal_device("motor")
    if motor is None:
        logger.error("MotorDriver 不可用，请检查硬件连接")
        sys.exit(1)
    motor.enable_reception(True)
    return motor


def speak(mc, text: str):
    '''通过 TTS 播报并等待'''
    try:
        from sub.text_to_speech import TTSRequestEvent
        mc.event_bus.publish(TTSRequestEvent(
            source="test_dog_movement_tts",
            text=text,
        ))
        time.sleep(max(1.0, len(text) * 0.15))
    except Exception as e:
        logger.warning(f"TTS 播报失败: {e}")


def step(msg: str):
    '''打印测试步骤并等待'''
    logger.info(f">>> {msg}  (等待 {WAIT}s)")
    time.sleep(WAIT)


def release_all(motor):
    '''释放所有舵机扭矩'''
    for sid in ALL_SERVO_IDS:
        try:
            motor.bus_servo_enable_torque(sid, False)
        except Exception:
            pass


# ============ 测试流程 ============

def test_tts(mc):
    '''测试 TTS 语音播报'''
    logger.info("=" * 40)
    logger.info("  阶段 1: TTS 语音播报测试")
    logger.info("=" * 40)

    speak(mc, "你好，我是小狗机器人，开始运动测试")
    step("应听到欢迎语音")

    speak(mc, "一二三四五六七八九十")
    step("应听到数字播报")

    logger.info("TTS 测试完成\n")


def test_servo_read(motor):
    '''读取舵机位置'''
    logger.info("=" * 40)
    logger.info("  阶段 2: 读取舵机位置")
    logger.info("=" * 40)

    for leg_name, servos in LEG_SERVOS.items():
        for joint, sid in servos.items():
            pos = motor.bus_servo_read_position(sid)
            status = str(pos) if pos is not None else "失败"
            logger.info(f"  {leg_name}.{joint} (ID={sid}): {status}")

    cam_pos = motor.bus_servo_read_position(CAMERA_SERVO_ID)
    logger.info(f"  camera (ID={CAMERA_SERVO_ID}): {cam_pos if cam_pos is not None else '失败'}")
    step("查看舵机位置读数")


def test_movements(mc, motor):
    '''测试各种动作'''
    logger.info("=" * 40)
    logger.info("  阶段 3: 运动动作测试")
    logger.info("=" * 40)

    def set_all_legs(hip, knee, duration=MOVE_DURATION):
        positions = []
        for leg in LEG_SERVOS.values():
            positions.append([leg["hip"], hip])
            positions.append([leg["knee"], knee])
        motor.bus_servo_set_position(duration, positions)

    # 回中
    speak(mc, "全部舵机回中")
    set_all_legs(POS_CENTER, POS_CENTER, 1000)
    step("所有舵机应移动到中位 (500)")

    # 站立
    speak(mc, "站立姿态")
    set_all_legs(POS_STAND_HIP, POS_STAND_KNEE, 800)
    step("小狗应进入站立姿态")

    # 抬左前腿
    speak(mc, "左前腿抬起")
    lf = LEG_SERVOS["left_front"]
    motor.bus_servo_set_position(MOVE_DURATION, [[lf["knee"], POS_LIFT_KNEE]])
    step("左前腿应抬起")

    # 放下
    motor.bus_servo_set_position(MOVE_DURATION, [[lf["knee"], POS_STAND_KNEE]])
    time.sleep(0.5)

    # 蹲下
    speak(mc, "蹲下")
    set_all_legs(POS_STAND_HIP, POS_SQUAT_KNEE, 800)
    step("小狗应蹲下")

    # 站起
    speak(mc, "站起来")
    set_all_legs(POS_STAND_HIP, POS_STAND_KNEE, 800)
    step("小狗应站起来")

    # 踏步
    speak(mc, "开始踏步")
    lf = LEG_SERVOS["left_front"]
    rr = LEG_SERVOS["right_rear"]
    rf = LEG_SERVOS["right_front"]
    lr = LEG_SERVOS["left_rear"]

    for i in range(3):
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

    step("应看到对角腿交替踏步 3 次")

    logger.info("运动测试完成\n")


def test_camera_servo(mc, motor):
    '''测试摄像头舵机（仰卧起坐观测位）'''
    logger.info("=" * 40)
    logger.info("  阶段 4: 摄像头舵机定位")
    logger.info("=" * 40)

    speak(mc, "摄像头移动到观测位置")
    motor.bus_servo_set_position(800, [[CAMERA_SERVO_ID, CAMERA_OBSERVE]])
    step("摄像头应朝下（仰卧起坐观测位）")

    speak(mc, "摄像头复位")
    motor.bus_servo_set_position(800, [[CAMERA_SERVO_ID, CAMERA_REST]])
    step("摄像头应回到默认位置")

    logger.info("摄像头舵机测试完成\n")


def test_peripherals(motor):
    '''简单外设测试（蜂鸣器 + RGB）'''
    logger.info("=" * 40)
    logger.info("  阶段 5: 外设快速测试")
    logger.info("=" * 40)

    logger.info("蜂鸣器短响...")
    motor.set_buzzer(1000, 0.3)
    time.sleep(0.5)

    logger.info("RGB 绿色闪烁...")
    motor.set_rgb([(0, 0, 255, 0), (1, 0, 255, 0)])
    time.sleep(1)
    motor.set_rgb([(0, 0, 0, 0), (1, 0, 0, 0)])

    step("应听到短响 + 看到绿色 LED 闪烁")
    logger.info("外设测试完成\n")


# ============ 入口 ============

def main():
    logger.info("=" * 50)
    logger.info("  小狗移动能力 + TTS 综合测试")
    logger.info("  Ctrl+C 安全退出（自动掉电）")
    logger.info("=" * 50)
    logger.info("")

    mc = create_main_controller()
    motor = get_motor(mc)

    try:
        test_tts(mc)
        test_servo_read(motor)
        test_movements(mc, motor)
        test_camera_servo(mc, motor)
        test_peripherals(motor)

        speak(mc, "所有测试完成，准备掉电")
        logger.info("=" * 50)
        logger.info("  全部测试完成!")
        logger.info("=" * 50)

    except KeyboardInterrupt:
        logger.warning("\n用户中断，安全退出...")
    finally:
        logger.info("释放所有舵机...")
        release_all(motor)
        motor.close()

        try:
            mc.shutdown()
        except Exception:
            pass

        logger.info("已安全退出")


if __name__ == "__main__":
    main()
