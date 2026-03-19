'''
:brief 底盘动作验证脚本
:desc 
    逐步执行底盘所有动作，每步间隔 5 秒供肉眼观察。
    包括：前进、后退、左转前进、右转前进、制动、定时运动、紧急停止/恢复。
    使用方法：python test_chassis_actions.py
    支持 Ctrl+C 安全中断。

:author AI
:date 2026/02/05
:version 1.0.0
:history
    1.0.0 - 2026/02/05
        :brief 初始版本
'''
import sys
import time
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from sub.logger import Logger
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel

from sub.controller import ChassisController
from sub.controller.events import (
    ChassisMoveEvent,
    ChassisStopEvent,
    ChassisBrakeEvent,
    ChassisEmergencyStopEvent,
    ChassisRecoveryEvent,
    ChassisTeleopEvent,
    MotionEvent,
    MotionCompleteEvent,
)
from sub.controller.states import (
    KEY_CHASSIS_STATE,
    KEY_CHASSIS_CURRENT_LINEAR_SPEED,
    KEY_CHASSIS_MOTION_STATUS,
    STATE_CHASSIS_IDLE,
)

logger = Logger.get_logger("TestChassisActions")

WAIT = 5  # 每步观察间隔 (秒)


class TestMainController:
    '''测试用主控类'''
    def __init__(self):
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()
        self.stream_channel = StreamChannel(name="test")
        self.controller: 'ChassisController | None' = None
    
    def initialize(self):
        self.controller = ChassisController(
            self.event_bus, self.state_store,
            self.data_buffer, self.stream_channel
        )
        # 无硬件时使用默认配置初始化
        self.controller.initialize()
        logger.info("=== 底盘控制器初始化完成 ===")


def wait(msg: str):
    '''等待并打印提示'''
    logger.info(f">>> 等待 {WAIT} 秒观察: {msg}")
    time.sleep(WAIT)


def run_tests(mc: TestMainController):
    eb = mc.event_bus
    ss = mc.state_store
    
    # ---- 1. 前进 ----
    logger.info("==== 测试 1: 前进 (0.3 m/s) ====")
    eb.publish(ChassisMoveEvent(linear_speed=0.3, angular_speed=0.0))
    wait("底盘应匀速前进")
    
    # ---- 2. 停止 ----
    logger.info("==== 测试 2: 正常停止 ====")
    eb.publish(ChassisStopEvent(emergency=False))
    wait("底盘应已停止")
    
    # ---- 3. 后退 ----
    logger.info("==== 测试 3: 后退 (0.2 m/s) ====")
    eb.publish(ChassisMoveEvent(linear_speed=-0.2, angular_speed=0.0))
    wait("底盘应匀速后退")
    eb.publish(ChassisStopEvent())
    time.sleep(1)
    
    # ---- 4. 左转前进 ----
    logger.info("==== 测试 4: 左转前进 ====")
    eb.publish(ChassisMoveEvent(linear_speed=0.3, angular_speed=-0.5))
    wait("底盘应向左转弯前进")
    eb.publish(ChassisStopEvent())
    time.sleep(1)
    
    # ---- 5. 右转前进 ----
    logger.info("==== 测试 5: 右转前进 ====")
    eb.publish(ChassisMoveEvent(linear_speed=0.3, angular_speed=0.5))
    wait("底盘应向右转弯前进")
    eb.publish(ChassisStopEvent())
    time.sleep(1)
    
    # ---- 6. 制动 ----
    logger.info("==== 测试 6: 制动 (ChassisBrakeEvent) ====")
    eb.publish(ChassisMoveEvent(linear_speed=0.4, angular_speed=0.0))
    time.sleep(2)
    eb.publish(ChassisBrakeEvent(strength=1.0))
    wait("底盘应已制动停止")
    
    # ---- 7. 遥控 ----
    logger.info("==== 测试 7: 遥控 (ChassisTeleopEvent) ====")
    eb.publish(ChassisTeleopEvent(linear_x=0.5, angular_z=0.3))
    wait("底盘应按遥控速度移动")
    eb.publish(ChassisStopEvent())
    time.sleep(1)
    
    # ---- 8. 定时运动: 直行 2 秒 ----
    logger.info("==== 测试 8: 定时运动 直行 2 秒 (MotionEvent) ====")
    motion_done = []
    def on_motion_complete(event: MotionCompleteEvent):
        motion_done.append(event)
        logger.info(f"  收到 MotionCompleteEvent: success={event.success}, duration={event.actual_duration:.2f}s")
    
    eb.subscribe(MotionCompleteEvent, on_motion_complete)
    eb.publish(MotionEvent(steering_angle=0.0, speed=0.3, duration=2.0))
    wait("底盘应前进 2 秒后自动停止")
    assert len(motion_done) > 0, "未收到 MotionCompleteEvent"
    logger.info(f"  MotionCompleteEvent 已收到 {len(motion_done)} 个")
    eb.unsubscribe(MotionCompleteEvent, on_motion_complete)
    
    # ---- 9. 定时运动: 右转 3 秒 ----
    logger.info("==== 测试 9: 定时运动 右转 15° 持续 3 秒 ====")
    eb.publish(MotionEvent(steering_angle=15.0, speed=0.2, duration=3.0))
    wait("底盘应右转前进 3 秒后自动停止")
    
    # ---- 10. 定时运动: 中途取消 ----
    logger.info("==== 测试 10: 定时运动 中途取消 ====")
    eb.publish(MotionEvent(steering_angle=0.0, speed=0.3, duration=10.0))
    time.sleep(2)
    logger.info("  2 秒后发送 BrakeEvent 取消定时运动")
    eb.publish(ChassisBrakeEvent(strength=1.0))
    wait("底盘应在 2 秒后停止（而非 10 秒）")
    
    # ---- 11. 紧急停止 ----
    logger.info("==== 测试 11: 紧急停止 ====")
    eb.publish(ChassisMoveEvent(linear_speed=0.3, angular_speed=0.0))
    time.sleep(1)
    eb.publish(ChassisEmergencyStopEvent(reason="测试紧急停止"))
    wait("底盘应紧急停止，状态为 EMERGENCY_STOP")
    state = ss.get(KEY_CHASSIS_STATE)
    logger.info(f"  底盘状态: {state}")
    
    # ---- 12. 从紧急停止恢复 ----
    logger.info("==== 测试 12: 从紧急停止恢复 ====")
    from sub.controller.events import ChassisRecoveryEvent
    eb.publish(ChassisRecoveryEvent())
    wait("底盘应恢复为 IDLE 状态")
    state = ss.get(KEY_CHASSIS_STATE)
    logger.info(f"  底盘状态: {state}")
    assert state == STATE_CHASSIS_IDLE, f"期望 IDLE，实际 {state}"
    
    # ---- 13. 恢复后再次前进 ----
    logger.info("==== 测试 13: 恢复后前进验证 ====")
    eb.publish(ChassisMoveEvent(linear_speed=0.2, angular_speed=0.0))
    wait("底盘应正常前进")
    eb.publish(ChassisStopEvent())
    time.sleep(1)
    
    # ---- 14. 完成 ----
    logger.info("========================================")
    logger.info("  所有底盘动作测试完成！")
    logger.info("========================================")


def main():
    mc = TestMainController()
    mc.initialize()
    
    try:
        run_tests(mc)
    except KeyboardInterrupt:
        logger.info("\n用户中断 (Ctrl+C)")
    except Exception as e:
        logger.error(f"测试异常: {e}", exc_info=True)
    finally:
        if mc.controller:
            mc.controller.shutdown()
        logger.info("测试结束")


if __name__ == "__main__":
    main()
