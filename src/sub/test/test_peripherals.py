'''
:brief 外设验证脚本
:desc 
    逐步测试板载外设：蜂鸣器、LED、RGB 灯、OLED 显示、传感器读取。
    每步间隔 5 秒供观察。
    使用方法：python test_peripherals.py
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
    BuzzerEvent,
    LEDEvent,
    RGBEvent,
    OLEDEvent,
    SensorRequestEvent,
    SensorDataEvent,
)
from sub.controller.states import (
    KEY_CHASSIS_IMU_DATA,
    KEY_CHASSIS_BATTERY_MV,
)

logger = Logger.get_logger("TestPeripherals")

WAIT = 5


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
        self.controller.initialize()
        logger.info("=== 控制器初始化完成 ===")


def wait(msg: str):
    logger.info(f">>> 等待 {WAIT} 秒观察: {msg}")
    time.sleep(WAIT)


def run_tests(mc: TestMainController):
    eb = mc.event_bus
    ss = mc.state_store
    
    # ---- 1. 蜂鸣器 ----
    logger.info("==== 测试 1: 蜂鸣器 1000Hz 0.5s ====")
    eb.publish(BuzzerEvent(frequency=1000, duration=0.5))
    wait("应听到短促蜂鸣声")
    
    # ---- 2. 蜂鸣器不同频率 ----
    logger.info("==== 测试 2: 蜂鸣器 2000Hz 1s ====")
    eb.publish(BuzzerEvent(frequency=2000, duration=1.0))
    wait("应听到更高频蜂鸣声")
    
    # ---- 3. LED 开 ----
    logger.info("==== 测试 3: LED 开 ====")
    eb.publish(LEDEvent(on=True))
    wait("LED 应亮起")
    
    # ---- 4. LED 关 ----
    logger.info("==== 测试 4: LED 关 ====")
    eb.publish(LEDEvent(on=False))
    wait("LED 应熄灭")
    
    # ---- 5. LED 闪烁 ----
    logger.info("==== 测试 5: LED 闪烁 3 次 ====")
    eb.publish(LEDEvent(blink=True, on_time=0.3, off_time=0.3, repeat=3))
    wait("LED 应闪烁 3 次")
    
    # ---- 6. RGB 红色 ----
    logger.info("==== 测试 6: RGB 全部设为红色 ====")
    eb.publish(RGBEvent(colors=[(0, 255, 0, 0), (1, 255, 0, 0)]))
    wait("RGB 灯应显示红色")
    
    # ---- 7. RGB 绿色 ----
    logger.info("==== 测试 7: RGB 全部设为绿色 ====")
    eb.publish(RGBEvent(colors=[(0, 0, 255, 0), (1, 0, 255, 0)]))
    wait("RGB 灯应显示绿色")
    
    # ---- 8. RGB 蓝色 ----
    logger.info("==== 测试 8: RGB 全部设为蓝色 ====")
    eb.publish(RGBEvent(colors=[(0, 0, 0, 255), (1, 0, 0, 255)]))
    wait("RGB 灯应显示蓝色")
    
    # ---- 9. RGB 关闭 ----
    logger.info("==== 测试 9: RGB 关闭 ====")
    eb.publish(RGBEvent(colors=[(0, 0, 0, 0), (1, 0, 0, 0)]))
    wait("RGB 灯应熄灭")
    
    # ---- 10. OLED 显示 ----
    logger.info("==== 测试 10: OLED 显示文字 ====")
    eb.publish(OLEDEvent(line=0, text="AC_FS32"))
    eb.publish(OLEDEvent(line=1, text="Hello World"))
    wait("OLED 应显示两行文字")
    
    # ---- 11. 传感器一次性读取 ----
    logger.info("==== 测试 11: 传感器一次性读取 ====")
    sensor_results = []
    def on_sensor_data(event: SensorDataEvent):
        sensor_results.append(event)
        logger.info(f"  IMU: {event.imu}")
        logger.info(f"  Battery: {event.battery_mv} mV")
    
    eb.subscribe(SensorDataEvent, on_sensor_data)
    eb.publish(SensorRequestEvent(sensor_type="all"))
    time.sleep(1)
    
    if sensor_results:
        logger.info("  传感器数据已收到")
    else:
        logger.warning("  未收到传感器数据（可能 MotorDriver 不可用）")
    
    imu = ss.get(KEY_CHASSIS_IMU_DATA)
    battery = ss.get(KEY_CHASSIS_BATTERY_MV)
    logger.info(f"  StateStore IMU: {imu}")
    logger.info(f"  StateStore Battery: {battery} mV")
    
    eb.unsubscribe(SensorDataEvent, on_sensor_data)
    wait("检查传感器数据输出")
    
    # ---- 12. 传感器轮询 ----
    logger.info("==== 测试 12: 传感器轮询 (3 秒) ====")
    assert mc.controller is not None
    mc.controller.start_sensor_loop(interval=1.0)
    time.sleep(3)
    mc.controller.stop_sensor_loop()
    imu = ss.get(KEY_CHASSIS_IMU_DATA)
    battery = ss.get(KEY_CHASSIS_BATTERY_MV)
    logger.info(f"  轮询后 IMU: {imu}")
    logger.info(f"  轮询后 Battery: {battery} mV")
    wait("传感器轮询已停止")
    
    # ---- 完成 ----
    logger.info("========================================")
    logger.info("  所有外设测试完成！")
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
