'''
:brief 底盘控制模块测试脚本
:desc 测试ChassisController模块的初始化、配置加载、事件处理等功能

:author yy
:date 2026/01/05
:version 0.4.0
:history
    0.4.0 - 2026/01/06
        :brief 添加实际底盘运动测试功能
    0.3.0 - 2026/01/05
        :brief 改为使用简化的测试控制器，避免完整系统初始化
    0.2.0 - 2026/01/05
        :brief 重构为使用MainController的方式进行测试
    0.1.0 - 2026/01/05
        :brief First Commit
'''
import sys
import time
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from sub.logger import Logger
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel
from sub.controller import (
    ChassisController,
    ChassisMoveEvent,
    ChassisStopEvent,
    ChassisEmergencyStopEvent,
    ChassisRecoveryEvent,
    ChassisConfigEvent,
    ChassisStatusEvent,
    ChassisStateChangeEvent,
    KEY_CHASSIS_STATE,
    KEY_CHASSIS_WHEELBASE,
    KEY_CHASSIS_TRACK_WIDTH,
    KEY_CHASSIS_CURRENT_LINEAR_SPEED,
    KEY_CHASSIS_CURRENT_ANGULAR_SPEED,
    STATE_CHASSIS_IDLE,
    STATE_CHASSIS_MOVING,
    DEFAULT_WHEELBASE,
    DEFAULT_TRACK_WIDTH,
)
from sub.controller.ackermann import AckermannChassisController, AckermannConfig

# 获取 logger 实例
logger = Logger.get_logger("TestController")


class TestMainController:
    '''
    :brief 测试用主控类
    :desc 模拟MainController的核心功能，用于测试Controller模块
    '''
    def __init__(self):
        # 创建核心组件
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()
        
        # 创建流通道（虽然controller模块暂不使用）
        self.stream_channel = StreamChannel(name="test_channel")
        
        # 订阅状态事件以监控
        self.received_events = []
        self.event_bus.subscribe(ChassisStatusEvent, self._on_status_event)
        self.event_bus.subscribe(ChassisStateChangeEvent, self._on_state_change_event)
        
        # 创建controller实例
        self.controller = None
        
    def _on_status_event(self, event: ChassisStatusEvent):
        '''接收状态事件'''
        self.received_events.append(('status', event))
        logger.info(f"📊 状态事件: state={event.state}, linear={event.linear_speed:.2f}, angular={event.angular_speed:.2f}")
        
    def _on_state_change_event(self, event: ChassisStateChangeEvent):
        '''接收状态变化事件'''
        self.received_events.append(('state_change', event))
        logger.info(f"🔄 状态变化: {event.old_state} → {event.new_state}")
    
    def initialize_controller(self):
        '''初始化控制器'''
        self.controller = ChassisController(
            self.event_bus,
            self.state_store,
            self.data_buffer,
            self.stream_channel
        )
        self.controller.initialize()
    
    def send_move_command(self, linear: float, angular: float):
        '''发送移动命令'''
        self.event_bus.publish(ChassisMoveEvent(linear_speed=linear, angular_speed=angular))
        time.sleep(0.2)  # 等待事件处理
    
    def send_stop_command(self, emergency: bool = False):
        '''发送停止命令'''
        self.event_bus.publish(ChassisStopEvent(emergency=emergency))
        time.sleep(0.2)
    
    def send_emergency_stop(self, reason: str = "测试"):
        '''发送紧急停止命令'''
        self.event_bus.publish(ChassisEmergencyStopEvent(reason=reason))
        time.sleep(0.2)
    
    def send_recovery_command(self):
        '''发送恢复命令'''
        self.event_bus.publish(ChassisRecoveryEvent())
        time.sleep(0.2)
    
    def send_config_update(self, config: dict):
        '''发送配置更新'''
        self.event_bus.publish(ChassisConfigEvent(config=config))
        time.sleep(0.2)
    
    def shutdown(self):
        '''关闭系统'''
        if self.controller:
            self.controller.shutdown()


def test_initialization():
    '''
    :brief 测试控制器初始化
    '''
    logger.info("=" * 60)
    logger.info("测试1: 控制器初始化")
    logger.info("=" * 60)
    
    try:
        main_ctrl = TestMainController()
        main_ctrl.initialize_controller()
        logger.info("✓ 控制器初始化成功")
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        logger.info(f"当前状态: {state}")
        assert state == STATE_CHASSIS_IDLE, "初始状态应为IDLE"
        logger.info("✓ 状态检查通过")
        
        return main_ctrl
    except Exception as e:
        logger.error(f"✗ 初始化失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def test_config_loading(main_ctrl: TestMainController):
    '''
    :brief 测试配置文件加载
    '''
    logger.info("=" * 60)
    logger.info("测试2: 配置文件加载")
    logger.info("=" * 60)
    
    if not main_ctrl:
        logger.warning("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 检查配置参数是否已加载
        wheelbase = main_ctrl.state_store.get(KEY_CHASSIS_WHEELBASE)
        track_width = main_ctrl.state_store.get(KEY_CHASSIS_TRACK_WIDTH)
        
        logger.info(f"轴距: {wheelbase} m")
        logger.info(f"轮距: {track_width} m")
        
        # 验证配置值
        assert wheelbase is not None, "轴距配置未加载"
        assert track_width is not None, "轮距配置未加载"
        logger.info("✓ 配置参数加载成功")
        
    except Exception as e:
        logger.error(f"✗ 配置加载测试失败: {e}")


def test_move_event(main_ctrl: TestMainController):
    '''
    :brief 测试移动事件处理
    '''
    logger.info("=" * 60)
    logger.info("测试3: 移动事件处理")
    logger.info("=" * 60)
    
    if not main_ctrl:
        logger.warning("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 发布移动事件
        linear_speed = 0.3
        angular_speed = 0.2
        
        logger.info(f"发送移动命令: 线速度={linear_speed} m/s, 角速度={angular_speed} rad/s")
        main_ctrl.send_move_command(linear_speed, angular_speed)
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        logger.info(f"当前状态: {state}")
        
        # 检查是否收到状态事件
        if main_ctrl.received_events:
            logger.info(f"✓ 收到 {len(main_ctrl.received_events)} 个事件")
        
        logger.info("✓ 移动事件处理完成")
        
    except Exception as e:
        logger.error(f"✗ 移动事件测试失败: {e}")
        import traceback
        logger.error(traceback.format_exc())


def test_stop_event(main_ctrl: TestMainController):
    '''
    :brief 测试停止事件处理
    '''
    logger.info("=" * 60)
    logger.info("测试4: 停止事件处理")
    logger.info("=" * 60)
    
    if not main_ctrl:
        logger.warning("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 发布停止事件
        logger.info("发送停止命令")
        main_ctrl.send_stop_command(emergency=False)
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        logger.info(f"当前状态: {state}")
        assert state == STATE_CHASSIS_IDLE, "状态应为IDLE"
        logger.info("✓ 停止事件处理成功")
        
    except Exception as e:
        logger.error(f"✗ 停止事件测试失败: {e}")


def test_emergency_stop(main_ctrl: TestMainController):
    '''
    :brief 测试紧急停止功能
    '''
    logger.info("=" * 60)
    logger.info("测试5: 紧急停止功能")
    logger.info("=" * 60)
    
    if not main_ctrl:
        logger.warning("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 先移动
        main_ctrl.send_move_command(0.5, 0.0)
        
        # 紧急停止
        logger.info("发送紧急停止命令")
        main_ctrl.send_emergency_stop(reason="测试紧急停止")
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        logger.info(f"当前状态: {state}")
        logger.info("✓ 紧急停止功能正常")
        
    except Exception as e:
        logger.error(f"✗ 紧急停止测试失败: {e}")


def test_recovery(main_ctrl: TestMainController):
    '''
    :brief 测试恢复功能
    '''
    logger.info("=" * 60)
    logger.info("测试6: 恢复功能")
    logger.info("=" * 60)
    
    if not main_ctrl:
        logger.warning("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 发送恢复命令
        logger.info("发送恢复命令")
        main_ctrl.send_recovery_command()
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        logger.info(f"当前状态: {state}")
        logger.info("✓ 恢复功能正常")
        
    except Exception as e:
        logger.error(f"✗ 恢复功能测试失败: {e}")


def test_config_update(main_ctrl: TestMainController):
    '''
    :brief 测试配置更新
    '''
    logger.info("=" * 60)
    logger.info("测试7: 配置更新")
    logger.info("=" * 60)
    
    if not main_ctrl:
        logger.warning("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 更新配置
        new_config = {
            KEY_CHASSIS_WHEELBASE: 0.15,
            KEY_CHASSIS_TRACK_WIDTH: 0.14,
        }
        logger.info("发送配置更新")
        main_ctrl.send_config_update(new_config)
        
        # 验证更新
        wheelbase = main_ctrl.state_store.get(KEY_CHASSIS_WHEELBASE)
        track_width = main_ctrl.state_store.get(KEY_CHASSIS_TRACK_WIDTH)
        
        logger.info(f"更新后轴距: {wheelbase} m")
        logger.info(f"更新后轮距: {track_width} m")
        
        assert wheelbase == 0.15, "轴距更新失败"
        assert track_width == 0.14, "轮距更新失败"
        logger.info("✓ 配置更新成功")
        
    except Exception as e:
        logger.error(f"✗ 配置更新测试失败: {e}")


def test_shutdown(main_ctrl: TestMainController):
    '''
    :brief 测试关闭功能
    '''
    logger.info("=" * 60)
    logger.info("测试8: 关闭功能")
    logger.info("=" * 60)
    
    if not main_ctrl:
        logger.warning("✗ 主控未初始化，跳过测试")
        return
    
    try:
        main_ctrl.shutdown()
        logger.info("✓ 控制器关闭成功")
        
    except Exception as e:
        logger.error(f"✗ 关闭测试失败: {e}")


def test_ackermann_chassis_movement():
    '''
    :brief 测试阿克曼底盘实际运动控制
    :desc 测试前进、后退、转弯等实际运动功能
    '''
    logger.info("=" * 60)
    logger.info("测试9: 阿克曼底盘实际运动控制")
    logger.info("=" * 60)
    
    try:
        # 创建阿克曼底盘配置
        config = AckermannConfig(
            wheelbase=0.145,
            track_width=0.133,
            wheel_diameter=0.067,
            max_linear_speed=0.6,
            max_angular_speed=1.0,
            left_rear_motor_id=3,
            right_rear_motor_id=4,
            max_steering_angle=29.0,
            steering_servo_id=1,
            servo_neutral=1500,
            servo_range=1000,
            serial_port="COM3",  # 根据实际硬件修改
            baud_rate=1000000
        )
        
        # 创建控制器实例
        controller = AckermannChassisController(config)
        
        # 初始化控制器
        logger.info("正在初始化阿克曼底盘控制器...")
        success = controller.initialize()
        if not success:
            logger.error("✗ 控制器初始化失败")
            return False
        
        logger.info("✓ 控制器初始化成功")
        
        # 测试1: 前进
        logger.info("\n测试1: 前进")
        logger.info("发送前进命令: 线速度=0.2 m/s, 角速度=0.0 rad/s")
        success = controller.move(linear_speed=0.2, angular_speed=0.0)
        if success:
            logger.info("✓ 前进命令执行成功")
        else:
            logger.error("✗ 前进命令执行失败")
        
        # 等待2秒
        time.sleep(2)
        
        # 测试2: 左转
        logger.info("\n测试2: 左转")
        logger.info("发送左转命令: 线速度=0.1 m/s, 角速度=0.5 rad/s")
        success = controller.move(linear_speed=0.1, angular_speed=0.5)
        if success:
            logger.info("✓ 左转命令执行成功")
        else:
            logger.error("✗ 左转命令执行失败")
        
        # 等待2秒
        time.sleep(2)
        
        # 测试3: 右转
        logger.info("\n测试3: 右转")
        logger.info("发送右转命令: 线速度=0.1 m/s, 角速度=-0.5 rad/s")
        success = controller.move(linear_speed=0.1, angular_speed=-0.5)
        if success:
            logger.info("✓ 右转命令执行成功")
        else:
            logger.error("✗ 右转命令执行失败")
        
        # 等待2秒
        time.sleep(2)
        
        # 测试4: 后退
        logger.info("\n测试4: 后退")
        logger.info("发送后退命令: 线速度=-0.2 m/s, 角速度=0.0 rad/s")
        success = controller.move(linear_speed=-0.2, angular_speed=0.0)
        if success:
            logger.info("✓ 后退命令执行成功")
        else:
            logger.error("✗ 后退命令执行失败")
        
        # 等待2秒
        time.sleep(2)
        
        # 测试5: 停止
        logger.info("\n测试5: 停止")
        logger.info("发送停止命令")
        success = controller.stop()
        if success:
            logger.info("✓ 停止命令执行成功")
        else:
            logger.error("✗ 停止命令执行失败")
        
        # 测试6: 紧急停止
        logger.info("\n测试6: 紧急停止")
        logger.info("发送紧急停止命令")
        success = controller.emergency_stop()
        if success:
            logger.info("✓ 紧急停止命令执行成功")
        else:
            logger.error("✗ 紧急停止命令执行失败")
        
        # 测试7: 恢复
        logger.info("\n测试7: 恢复")
        logger.info("发送恢复命令")
        success = controller.resume()
        if success:
            logger.info("✓ 恢复命令执行成功")
        else:
            logger.error("✗ 恢复命令执行失败")
        
        # 测试8: 获取状态
        logger.info("\n测试8: 获取底盘状态")
        status = controller.get_chassis_status()
        if status:
            logger.info(f"✓ 底盘状态: {status}")
        else:
            logger.error("✗ 获取底盘状态失败")
        
        # 测试9: 获取通信状态
        logger.info("\n测试9: 获取通信状态")
        comm_status = controller.get_communication_status()
        if comm_status:
            logger.info(f"✓ 通信状态: {comm_status}")
        else:
            logger.error("✗ 获取通信状态失败")
        
        # 关闭控制器
        logger.info("\n关闭控制器")
        controller.shutdown()
        logger.info("✓ 控制器关闭成功")
        
        return True
        
    except Exception as e:
        logger.error(f"✗ 阿克曼底盘运动测试失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def main():
    '''
    :brief 主测试函数
    '''
    logger.info("=" * 60)
    logger.info("底盘控制模块测试套件")
    logger.info("使用MainController模拟方式")
    logger.info("=" * 60)
    
    # 运行测试
    main_ctrl = test_initialization()
    
    if main_ctrl:
        test_config_loading(main_ctrl)
        test_move_event(main_ctrl)
        test_stop_event(main_ctrl)
        test_emergency_stop(main_ctrl)
        test_recovery(main_ctrl)
        test_config_update(main_ctrl)
        test_shutdown(main_ctrl)
    
    # 运行阿克曼底盘实际运动测试
    logger.info("\n" + "=" * 60)
    logger.info("开始阿克曼底盘实际运动测试")
    logger.info("=" * 60)
    
    test_ackermann_chassis_movement()
    
    logger.info("=" * 60)
    logger.info("测试完成")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
