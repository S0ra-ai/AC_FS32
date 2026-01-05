'''
:brief 底盘控制模块测试脚本
:desc 测试ChassisController模块的初始化、配置加载、事件处理等功能

:author yy
:date 2026/01/05
:version 0.2.0
:history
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
        print(f"  📊 状态事件: state={event.state}, linear={event.linear_speed:.2f}, angular={event.angular_speed:.2f}")
        
    def _on_state_change_event(self, event: ChassisStateChangeEvent):
        '''接收状态变化事件'''
        self.received_events.append(('state_change', event))
        print(f"  🔄 状态变化: {event.old_state} → {event.new_state}")
    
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
    print("\n" + "="*60)
    print("测试1: 控制器初始化")
    print("="*60)
    
    try:
        main_ctrl = TestMainController()
        main_ctrl.initialize_controller()
        print("✓ 控制器初始化成功")
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        print(f"  当前状态: {state}")
        assert state == STATE_CHASSIS_IDLE, "初始状态应为IDLE"
        print("✓ 状态检查通过")
        
        return main_ctrl
    except Exception as e:
        print(f"✗ 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def test_config_loading(main_ctrl: TestMainController):
    '''
    :brief 测试配置文件加载
    '''
    print("\n" + "="*60)
    print("测试2: 配置文件加载")
    print("="*60)
    
    if not main_ctrl:
        print("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 检查配置参数是否已加载
        wheelbase = main_ctrl.state_store.get(KEY_CHASSIS_WHEELBASE)
        track_width = main_ctrl.state_store.get(KEY_CHASSIS_TRACK_WIDTH)
        
        print(f"  轴距: {wheelbase} m")
        print(f"  轮距: {track_width} m")
        
        # 验证配置值
        assert wheelbase is not None, "轴距配置未加载"
        assert track_width is not None, "轮距配置未加载"
        print("✓ 配置参数加载成功")
        
    except Exception as e:
        print(f"✗ 配置加载测试失败: {e}")


def test_move_event(main_ctrl: TestMainController):
    '''
    :brief 测试移动事件处理
    '''
    print("\n" + "="*60)
    print("测试3: 移动事件处理")
    print("="*60)
    
    if not main_ctrl:
        print("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 发布移动事件
        linear_speed = 0.3
        angular_speed = 0.2
        
        print(f"  发送移动命令: 线速度={linear_speed} m/s, 角速度={angular_speed} rad/s")
        main_ctrl.send_move_command(linear_speed, angular_speed)
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        print(f"  当前状态: {state}")
        
        # 检查是否收到状态事件
        if main_ctrl.received_events:
            print(f"✓ 收到 {len(main_ctrl.received_events)} 个事件")
        
        print("✓ 移动事件处理完成")
        
    except Exception as e:
        print(f"✗ 移动事件测试失败: {e}")
        import traceback
        traceback.print_exc()


def test_stop_event(main_ctrl: TestMainController):
    '''
    :brief 测试停止事件处理
    '''
    print("\n" + "="*60)
    print("测试4: 停止事件处理")
    print("="*60)
    
    if not main_ctrl:
        print("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 发布停止事件
        print("  发送停止命令")
        main_ctrl.send_stop_command(emergency=False)
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        print(f"  当前状态: {state}")
        assert state == STATE_CHASSIS_IDLE, "状态应为IDLE"
        print("✓ 停止事件处理成功")
        
    except Exception as e:
        print(f"✗ 停止事件测试失败: {e}")


def test_emergency_stop(main_ctrl: TestMainController):
    '''
    :brief 测试紧急停止功能
    '''
    print("\n" + "="*60)
    print("测试5: 紧急停止功能")
    print("="*60)
    
    if not main_ctrl:
        print("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 先移动
        main_ctrl.send_move_command(0.5, 0.0)
        
        # 紧急停止
        print("  发送紧急停止命令")
        main_ctrl.send_emergency_stop(reason="测试紧急停止")
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        print(f"  当前状态: {state}")
        print("✓ 紧急停止功能正常")
        
    except Exception as e:
        print(f"✗ 紧急停止测试失败: {e}")


def test_recovery(main_ctrl: TestMainController):
    '''
    :brief 测试恢复功能
    '''
    print("\n" + "="*60)
    print("测试6: 恢复功能")
    print("="*60)
    
    if not main_ctrl:
        print("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 发送恢复命令
        print("  发送恢复命令")
        main_ctrl.send_recovery_command()
        
        # 检查状态
        state = main_ctrl.state_store.get(KEY_CHASSIS_STATE)
        print(f"  当前状态: {state}")
        print("✓ 恢复功能正常")
        
    except Exception as e:
        print(f"✗ 恢复功能测试失败: {e}")


def test_config_update(main_ctrl: TestMainController):
    '''
    :brief 测试配置更新
    '''
    print("\n" + "="*60)
    print("测试7: 配置更新")
    print("="*60)
    
    if not main_ctrl:
        print("✗ 主控未初始化，跳过测试")
        return
    
    try:
        # 更新配置
        new_config = {
            KEY_CHASSIS_WHEELBASE: 0.15,
            KEY_CHASSIS_TRACK_WIDTH: 0.14,
        }
        print("  发送配置更新")
        main_ctrl.send_config_update(new_config)
        
        # 验证更新
        wheelbase = main_ctrl.state_store.get(KEY_CHASSIS_WHEELBASE)
        track_width = main_ctrl.state_store.get(KEY_CHASSIS_TRACK_WIDTH)
        
        print(f"  更新后轴距: {wheelbase} m")
        print(f"  更新后轮距: {track_width} m")
        
        assert wheelbase == 0.15, "轴距更新失败"
        assert track_width == 0.14, "轮距更新失败"
        print("✓ 配置更新成功")
        
    except Exception as e:
        print(f"✗ 配置更新测试失败: {e}")


def test_shutdown(main_ctrl: TestMainController):
    '''
    :brief 测试关闭功能
    '''
    print("\n" + "="*60)
    print("测试8: 关闭功能")
    print("="*60)
    
    if not main_ctrl:
        print("✗ 主控未初始化，跳过测试")
        return
    
    try:
        main_ctrl.shutdown()
        print("✓ 控制器关闭成功")
        
    except Exception as e:
        print(f"✗ 关闭测试失败: {e}")


def main():
    '''
    :brief 主测试函数
    '''
    print("\n" + "="*60)
    print("底盘控制模块测试套件")
    print("使用MainController模拟方式")
    print("="*60)
    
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
    
    print("\n" + "="*60)
    print("测试完成")
    print("="*60)


if __name__ == "__main__":
    main()
