'''
:brief 底盘控制模块
:desc 
    提供底盘控制功能，支持阿克曼转向（小车）和四足（小狗）两种平台。
    采用事件驱动架构，通过运动学策略模式自动适配硬件差异。
    支持速度控制、转向控制、预制动作、紧急停止和里程计。

:author yy, k1d, AI
:date 2026/02/05
:version 1.5.0
:history
    1.5.0 - 2026/03/23
        :brief 平台感知配置加载: 根据 platform_type 强制选择运动学策略
    1.4.0 - 2026/03/22
        :brief 修复阿克曼差速转向（左右轮速差异化）
    1.3.1 - 2026/03/21
        :brief 统一日志为 Logger.get_logger
    1.3.0 - 2026/03/21
        :brief 平台感知 move()/stop()，新增预制动作系统
    1.2.0 - 2026/03/18
        :brief 集成四足平台支持（PuppyMotionEngine、ActionGroupPlayer、四足事件处理）
    1.1.0 - 2026/03/18
        :brief 集成运动学策略模式和里程计功能
    1.0.0 - 2026/02/05
        :brief 重构简化，移除工厂模式，统一使用 ConfigManager 和 HAL
    0.3.0 - 2026/01/05
        :brief 重构为支持多底盘类型的架构
    0.1.0 - 2026/01/05
        :brief First Commit
'''
from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass
from typing import Optional, Dict, Any, TYPE_CHECKING

from core.init.submod import SubModule
from core.pub.states.system import PLATFORM_DOG, PLATFORM_CAR, PLATFORM_TEST
from sub.logger import Logger

# 导入事件
from .events import (
    ChassisMoveEvent,
    ChassisStopEvent,
    ChassisBrakeEvent,
    ChassisStatusEvent,
    ChassisConfigEvent,
    ChassisEmergencyStopEvent,
    ChassisRecoveryEvent,
    ChassisTeleopEvent,
    ChassisStateChangeEvent,
    ChassisErrorEvent,
    MotionEvent,
    MotionCompleteEvent,
    MotionErrorEvent,
    BuzzerEvent,
    LEDEvent,
    RGBEvent,
    OLEDEvent,
    SensorRequestEvent,
    SensorDataEvent,
    OdometryUpdateEvent,
    OdometryResetEvent,
    PuppyStanceEvent,
    PuppyGaitEvent,
    PuppyActionEvent,
    PuppyGoHomeEvent,
    PuppyArmEvent,
    PuppySelfBalanceEvent,
    ChassisPresetActionEvent,
    ChassisPresetActionCompleteEvent,
    ALL_PRESET_ACTIONS,
    ACTION_FORWARD,
    ACTION_BACKWARD,
    ACTION_TURN_LEFT,
    ACTION_TURN_RIGHT,
    ACTION_ROTATE_LEFT,
    ACTION_ROTATE_RIGHT,
    ACTION_STOP,
    ACTION_ARC_LEFT,
    ACTION_ARC_RIGHT,
    ACTION_SPEED_UP,
    ACTION_SLOW_DOWN,
)

# 运动学策略
from .kinematics import AckermannKinematics, QuadrupedKinematics, KinematicsBase

# 导入状态键
from .states import (
    KEY_CHASSIS_STATE,
    KEY_CHASSIS_IS_RUNNING,
    KEY_CHASSIS_CURRENT_LINEAR_SPEED,
    KEY_CHASSIS_CURRENT_ANGULAR_SPEED,
    KEY_CHASSIS_TARGET_LINEAR_SPEED,
    KEY_CHASSIS_TARGET_ANGULAR_SPEED,
    KEY_CHASSIS_CURRENT_STEERING_ANGLE,
    KEY_CHASSIS_TARGET_STEERING_ANGLE,
    KEY_CHASSIS_EMERGENCY_STOP_FLAG,
    KEY_CHASSIS_COMMUNICATION_OK,
    KEY_CHASSIS_MOTION_STATUS,
    KEY_CHASSIS_TARGET_DURATION,
    KEY_CHASSIS_IMU_DATA,
    KEY_CHASSIS_BATTERY_MV,
    KEY_CHASSIS_SENSOR_LOOP_RUNNING,
    KEY_CHASSIS_ODOM_X,
    KEY_CHASSIS_ODOM_Y,
    KEY_CHASSIS_ODOM_YAW,
    KEY_CHASSIS_ODOM_LINEAR_SPEED,
    KEY_CHASSIS_ODOM_ANGULAR_SPEED,
    KEY_CHASSIS_LINEAR_CORRECTION,
    KEY_CHASSIS_ANGULAR_CORRECTION,
    KEY_CHASSIS_KINEMATICS_TYPE,
    KEY_CHASSIS_PRESET_ACTION,
    STATE_CHASSIS_IDLE,
    STATE_CHASSIS_MOVING,
    STATE_CHASSIS_TURNING,
    STATE_CHASSIS_BRAKING,
    STATE_CHASSIS_EMERGENCY_STOP,
    STATE_CHASSIS_MOTION_IDLE,
    STATE_CHASSIS_MOTION_MOVING,
    STATE_CHASSIS_MOTION_COMPLETED,
    STATE_CHASSIS_MOTION_ERROR,
    DEFAULT_WHEELBASE,
    DEFAULT_TRACK_WIDTH,
    DEFAULT_WHEEL_DIAMETER,
    DEFAULT_MAX_LINEAR_SPEED,
    DEFAULT_MAX_ANGULAR_SPEED,
)

if TYPE_CHECKING:
    from core.hal import MotorDriver

logger = Logger.get_logger("ChassisController")


@dataclass
class AckermannConfig:
    '''
    :brief 阿克曼底盘配置
    :desc 包含底盘几何参数、速度限制和硬件配置
    '''
    # 几何参数
    wheelbase: float = 0.145           # 轴距 (m)
    track_width: float = 0.133         # 轮距 (m)
    wheel_diameter: float = 0.067      # 车轮直径 (m)
    
    # 速度限制
    max_linear_speed: float = 0.6      # 最大线速度 (m/s)
    max_angular_speed: float = 1.0     # 最大角速度 (rad/s)
    max_steering_angle: float = 29.0   # 最大转向角度 (度)
    
    # 电机配置
    left_rear_motor_id: int = 3        # 左后电机 ID
    right_rear_motor_id: int = 4       # 右后电机 ID
    motor_speed_factor: float = 1.0    # 速度到电机值的转换系数
    
    # 舵机配置
    steering_servo_id: int = 1         # 转向舵机 ID
    servo_neutral: int = 1500          # 舵机中位值 (μs)
    servo_range: int = 500             # 舵机范围 (μs，半边)
    steering_direction: int = 1        # 转向方向系数 (1 或 -1)


class ChassisController(SubModule):
    '''
    :brief 底盘控制器
    :desc 
        支持阿克曼转向（小车）和四足（小狗）两种平台。
        通过运动学策略模式自动适配硬件差异。
        提供预制动作系统、速度控制、里程计和传感器读取。
    
    :attention
        - 仅依赖 HAL MotorDriver，不直接操作串口
        - 配置通过 ConfigManager 或 kwargs 传入
        - move()/stop() 自动根据 kinematics_type 选择执行路径
    '''
    
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "ChassisController"
        
        # HAL 设备
        self._motor_driver: Optional[MotorDriver] = None
        
        # 配置
        self._config: Optional[AckermannConfig] = None
        
        # 运动学策略
        self._kinematics: Optional[KinematicsBase] = None
        
        # 运动状态
        self._current_linear_speed: float = 0.0
        self._current_angular_speed: float = 0.0
        self._current_steering_angle: float = 0.0
        self._emergency_stop_event: threading.Event = threading.Event()
        
        # 里程计
        self._odom_x: float = 0.0
        self._odom_y: float = 0.0
        self._odom_yaw: float = 0.0
        self._odom_enabled: bool = False
        self._odom_update_rate: float = 20.0
        self._odom_linear_correction: float = 1.0
        self._odom_angular_correction: float = 1.0
        self._odom_thread: Optional[threading.Thread] = None
        self._odom_stop: threading.Event = threading.Event()
        self._odom_lock: threading.Lock = threading.Lock()
        
        # 定时运动线程
        self._motion_thread: Optional[threading.Thread] = None
        self._motion_cancel: threading.Event = threading.Event()
        
        # 传感器轮询线程
        self._sensor_thread: Optional[threading.Thread] = None
        self._sensor_stop: threading.Event = threading.Event()
    
    def initialize(self, **kwargs) -> None:
        '''
        :brief 初始化底盘控制器
        :param kwargs: 配置参数（可覆盖配置文件）
        '''
        try:
            # 1. 加载配置
            config_dict = self._load_chassis_config(kwargs)
            self._config = self._create_config(config_dict)
            self._current_config = config_dict  # 保存用于热重载
            
            # 2. 获取 HAL MotorDriver
            self._motor_driver = self.get_hal_device("motor")
            if self._motor_driver is None:
                logger.warning("HAL MotorDriver 不可用，底盘控制将受限")
                self.stateStore.set(KEY_CHASSIS_COMMUNICATION_OK, False)
            else:
                # 确保 MotorDriver 已打开
                if not self._motor_driver.is_open:
                    if not self._motor_driver.open():
                        logger.error("无法打开 MotorDriver")
                        self.stateStore.set(KEY_CHASSIS_COMMUNICATION_OK, False)
                    else:
                        self._motor_driver.enable_reception(True)
                        self.stateStore.set(KEY_CHASSIS_COMMUNICATION_OK, True)
                        logger.info("MotorDriver 已连接")
                else:
                    self.stateStore.set(KEY_CHASSIS_COMMUNICATION_OK, True)
            
            # 3. 初始化状态
            self._init_states()
            
            # 4. 初始化运动学策略
            self._init_kinematics(config_dict)
            
            # 5. 订阅事件
            self.subscribe_events()
            
            # 6. 启动里程计
            self._init_odometry(config_dict)
            
            self._initialized = True
            self.stateStore.set(KEY_CHASSIS_IS_RUNNING, True)
            
            logger.info(f"底盘控制器初始化完成 (wheelbase={self._config.wheelbase}m)")
            
            # 发布状态事件
            self.eventBus.publish(ChassisStatusEvent(
                state=STATE_CHASSIS_IDLE,
                linear_speed=0.0,
                angular_speed=0.0
            ))
            
        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")
            raise
    
    def shutdown(self) -> None:
        '''
        :brief 关闭底盘控制器
        '''
        if not self._initialized:
            return
        
        try:
            # 取消定时运动
            self._motion_cancel.set()
            if self._motion_thread and self._motion_thread.is_alive():
                self._motion_thread.join(timeout=2.0)
            
            # 停止里程计
            self._stop_odometry()
            
            # 停止传感器轮询
            self.stop_sensor_loop()
            
            # 关闭四足引擎（如果是四足平台）
            kin = self._get_quadruped_kin()
            if kin is not None:
                kin.shutdown()
            
            # 停止底盘
            self.stop()
            
            # 取消订阅
            self.unsubscribe_events()
            
            # 更新状态
            self.stateStore.set(KEY_CHASSIS_IS_RUNNING, False)
            self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
            
            self._initialized = False
            logger.info("底盘控制器已关闭")
            
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
    
    def restart(self, **kwargs) -> None:
        '''
        :brief 重启底盘控制器
        '''
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)
    
    # ============ 配置加载 ============
    
    def _load_chassis_config(self, overrides: Dict[str, Any]) -> Dict[str, Any]:
        '''
        :brief 加载底盘配置
        :desc 根据平台类型加载对应配置文件（controller 或 controller_quadruped）
              PLATFORM_DOG(2) → controller_quadruped.json（强制四足）
              PLATFORM_CAR(1) → controller.json（阿克曼）
              PLATFORM_TEST(0) → 自动检测
        :param overrides: 覆盖配置
        :return: 配置字典
        '''
        defaults = {
            'wheelbase': DEFAULT_WHEELBASE,
            'track_width': DEFAULT_TRACK_WIDTH,
            'wheel_diameter': DEFAULT_WHEEL_DIAMETER,
            'max_linear_speed': DEFAULT_MAX_LINEAR_SPEED,
            'max_angular_speed': DEFAULT_MAX_ANGULAR_SPEED,
            'max_steering_angle': 29.0,
            'left_rear_motor_id': 3,
            'right_rear_motor_id': 4,
            'motor_speed_factor': 1.0,
            'steering_servo_id': 1,
            'servo_neutral': 1500,
            'servo_range': 500,
            'steering_direction': 1,
        }
        
        # 获取平台类型
        try:
            platform = self.get_effective_platform()
        except Exception:
            platform = PLATFORM_TEST
        
        config_mgr = self.get_config_manager()
        if config_mgr:
            if platform == PLATFORM_DOG:
                # 四足平台：强制加载 controller_quadruped.json
                try:
                    quad_cfg = config_mgr.load("controller_quadruped")
                    defaults = quad_cfg
                    if defaults.get('kinematics_type') != 'quadruped':
                        defaults['kinematics_type'] = 'quadruped'
                    logger.info("四足平台: 从 controller_quadruped.json 加载配置")
                except FileNotFoundError:
                    logger.warning("四足平台但 controller_quadruped.json 不存在，使用默认四足配置")
                    defaults['kinematics_type'] = 'quadruped'
                except Exception as e:
                    logger.warning(f"加载四足配置失败: {e}，使用默认四足配置")
                    defaults['kinematics_type'] = 'quadruped'
            elif platform == PLATFORM_CAR:
                # 小车平台：加载 controller.json
                try:
                    chassis_cfg = config_mgr.load("controller")
                    geometry = chassis_cfg.get('geometry', {})
                    limits = chassis_cfg.get('limits', {})
                    motor = chassis_cfg.get('motor', {})
                    servo = chassis_cfg.get('servo', {})
                    
                    defaults.update({
                        'kinematics_type': 'ackermann',
                        'wheelbase': geometry.get('wheelbase', defaults['wheelbase']),
                        'track_width': geometry.get('track_width', defaults['track_width']),
                        'wheel_diameter': geometry.get('wheel_diameter', defaults['wheel_diameter']),
                        'max_linear_speed': limits.get('max_linear_speed', defaults['max_linear_speed']),
                        'max_angular_speed': limits.get('max_angular_speed', defaults['max_angular_speed']),
                        'max_steering_angle': limits.get('max_steering_angle', defaults['max_steering_angle']),
                        'left_rear_motor_id': motor.get('left_rear_id', defaults['left_rear_motor_id']),
                        'right_rear_motor_id': motor.get('right_rear_id', defaults['right_rear_motor_id']),
                        'motor_speed_factor': motor.get('speed_factor', defaults['motor_speed_factor']),
                        'steering_servo_id': servo.get('steering_id', defaults['steering_servo_id']),
                        'servo_neutral': servo.get('steering_center', defaults['servo_neutral']),
                        'servo_range': servo.get('steering_range', defaults['servo_range']),
                        'steering_direction': servo.get('steering_direction', defaults['steering_direction']),
                    })
                    logger.info("小车平台: 从 controller.json 加载配置")
                except FileNotFoundError:
                    logger.debug("controller.json 不存在，使用默认阿克曼配置")
                    defaults['kinematics_type'] = 'ackermann'
                except Exception as e:
                    logger.warning(f"加载配置失败: {e}")
                    defaults['kinematics_type'] = 'ackermann'
            else:
                # 测试平台：自动检测（先四足后阿克曼）
                quadruped_loaded = False
                try:
                    quad_cfg = config_mgr.load("controller_quadruped")
                    if quad_cfg.get('kinematics_type') == 'quadruped':
                        defaults = quad_cfg
                        quadruped_loaded = True
                        logger.debug("测试平台: 从 controller_quadruped.json 加载四足配置")
                except (FileNotFoundError, Exception):
                    pass
                
                if not quadruped_loaded:
                    try:
                        chassis_cfg = config_mgr.load("controller")
                        if chassis_cfg.get('kinematics_type') == 'quadruped':
                            defaults = chassis_cfg
                        else:
                            geometry = chassis_cfg.get('geometry', {})
                            limits = chassis_cfg.get('limits', {})
                            motor = chassis_cfg.get('motor', {})
                            servo = chassis_cfg.get('servo', {})
                            
                            defaults.update({
                                'wheelbase': geometry.get('wheelbase', defaults['wheelbase']),
                                'track_width': geometry.get('track_width', defaults['track_width']),
                                'wheel_diameter': geometry.get('wheel_diameter', defaults['wheel_diameter']),
                                'max_linear_speed': limits.get('max_linear_speed', defaults['max_linear_speed']),
                                'max_angular_speed': limits.get('max_angular_speed', defaults['max_angular_speed']),
                                'max_steering_angle': limits.get('max_steering_angle', defaults['max_steering_angle']),
                                'left_rear_motor_id': motor.get('left_rear_id', defaults['left_rear_motor_id']),
                                'right_rear_motor_id': motor.get('right_rear_id', defaults['right_rear_motor_id']),
                                'motor_speed_factor': motor.get('speed_factor', defaults['motor_speed_factor']),
                                'steering_servo_id': servo.get('steering_id', defaults['steering_servo_id']),
                                'servo_neutral': servo.get('steering_center', defaults['servo_neutral']),
                                'servo_range': servo.get('steering_range', defaults['servo_range']),
                                'steering_direction': servo.get('steering_direction', defaults['steering_direction']),
                            })
                        logger.debug("测试平台: 从 controller.json 加载配置")
                    except FileNotFoundError:
                        logger.debug("controller.json 不存在，使用默认配置")
                    except Exception as e:
                        logger.warning(f"加载配置失败: {e}")
        
        # 应用覆盖
        defaults.update(overrides)
        
        return defaults
    
    def _create_config(self, config_dict: Dict[str, Any]) -> AckermannConfig:
        '''
        :brief 创建配置对象
        '''
        return AckermannConfig(
            wheelbase=config_dict.get('wheelbase', DEFAULT_WHEELBASE),
            track_width=config_dict.get('track_width', DEFAULT_TRACK_WIDTH),
            wheel_diameter=config_dict.get('wheel_diameter', DEFAULT_WHEEL_DIAMETER),
            max_linear_speed=config_dict.get('max_linear_speed', DEFAULT_MAX_LINEAR_SPEED),
            max_angular_speed=config_dict.get('max_angular_speed', DEFAULT_MAX_ANGULAR_SPEED),
            max_steering_angle=config_dict.get('max_steering_angle', 29.0),
            left_rear_motor_id=config_dict.get('left_rear_motor_id', 3),
            right_rear_motor_id=config_dict.get('right_rear_motor_id', 4),
            motor_speed_factor=config_dict.get('motor_speed_factor', 1.0),
            steering_servo_id=config_dict.get('steering_servo_id', 1),
            servo_neutral=config_dict.get('servo_neutral', 1500),
            servo_range=config_dict.get('servo_range', 500),
            steering_direction=config_dict.get('steering_direction', 1),
        )
    
    def _init_states(self) -> None:
        '''
        :brief 初始化状态存储
        '''
        self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
        self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_CURRENT_STEERING_ANGLE, 0.0)
        self.stateStore.set(KEY_CHASSIS_TARGET_STEERING_ANGLE, 0.0)
        self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, False)
        
        self._current_linear_speed = 0.0
        self._current_steering_angle = 0.0
        self._emergency_stop_event.clear()
    
    # ============ 事件订阅 ============
    
    def subscribe_events(self) -> None:
        self.eventBus.subscribe(ChassisMoveEvent, self._on_move)
        self.eventBus.subscribe(ChassisStopEvent, self._on_stop)
        self.eventBus.subscribe(ChassisBrakeEvent, self._on_brake)
        self.eventBus.subscribe(ChassisEmergencyStopEvent, self._on_emergency_stop)
        self.eventBus.subscribe(ChassisRecoveryEvent, self._on_recovery)
        self.eventBus.subscribe(ChassisTeleopEvent, self._on_teleop)
        self.eventBus.subscribe(ChassisConfigEvent, self._on_config_update)
        self.eventBus.subscribe(MotionEvent, self._on_motion)
        self.eventBus.subscribe(BuzzerEvent, self._on_buzzer)
        self.eventBus.subscribe(LEDEvent, self._on_led)
        self.eventBus.subscribe(RGBEvent, self._on_rgb)
        self.eventBus.subscribe(OLEDEvent, self._on_oled)
        self.eventBus.subscribe(SensorRequestEvent, self._on_sensor_request)
        self.eventBus.subscribe(OdometryResetEvent, self._on_odometry_reset)
        # 四足平台事件
        self.eventBus.subscribe(PuppyStanceEvent, self._on_puppy_stance)
        self.eventBus.subscribe(PuppyGaitEvent, self._on_puppy_gait)
        self.eventBus.subscribe(PuppyActionEvent, self._on_puppy_action)
        self.eventBus.subscribe(PuppyGoHomeEvent, self._on_puppy_go_home)
        self.eventBus.subscribe(PuppyArmEvent, self._on_puppy_arm)
        self.eventBus.subscribe(PuppySelfBalanceEvent, self._on_puppy_self_balance)
        # 预制动作
        self.eventBus.subscribe(ChassisPresetActionEvent, self._on_preset_action)
    
    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(ChassisMoveEvent, self._on_move)
        self.eventBus.unsubscribe(ChassisStopEvent, self._on_stop)
        self.eventBus.unsubscribe(ChassisBrakeEvent, self._on_brake)
        self.eventBus.unsubscribe(ChassisEmergencyStopEvent, self._on_emergency_stop)
        self.eventBus.unsubscribe(ChassisRecoveryEvent, self._on_recovery)
        self.eventBus.unsubscribe(ChassisTeleopEvent, self._on_teleop)
        self.eventBus.unsubscribe(ChassisConfigEvent, self._on_config_update)
        self.eventBus.unsubscribe(MotionEvent, self._on_motion)
        self.eventBus.unsubscribe(BuzzerEvent, self._on_buzzer)
        self.eventBus.unsubscribe(LEDEvent, self._on_led)
        self.eventBus.unsubscribe(RGBEvent, self._on_rgb)
        self.eventBus.unsubscribe(OLEDEvent, self._on_oled)
        self.eventBus.unsubscribe(SensorRequestEvent, self._on_sensor_request)
        self.eventBus.unsubscribe(OdometryResetEvent, self._on_odometry_reset)
        # 四足平台事件
        self.eventBus.unsubscribe(PuppyStanceEvent, self._on_puppy_stance)
        self.eventBus.unsubscribe(PuppyGaitEvent, self._on_puppy_gait)
        self.eventBus.unsubscribe(PuppyActionEvent, self._on_puppy_action)
        self.eventBus.unsubscribe(PuppyGoHomeEvent, self._on_puppy_go_home)
        self.eventBus.unsubscribe(PuppyArmEvent, self._on_puppy_arm)
        self.eventBus.unsubscribe(PuppySelfBalanceEvent, self._on_puppy_self_balance)
        # 预制动作
        self.eventBus.unsubscribe(ChassisPresetActionEvent, self._on_preset_action)
    
    # ============ 核心控制方法 ============

    def _simulation_active(self) -> bool:
        return bool(self.stateStore.get("system.simulation_mode", False))

    def _simulate_move(self, linear_speed: float, angular_speed: float) -> bool:
        self._current_linear_speed = linear_speed
        self._current_angular_speed = angular_speed
        self._current_steering_angle = 0.0

        self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, linear_speed)
        self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, angular_speed)
        self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, linear_speed)
        self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, angular_speed)
        self.stateStore.set(KEY_CHASSIS_CURRENT_STEERING_ANGLE, 0.0)
        self.stateStore.set(KEY_CHASSIS_TARGET_STEERING_ANGLE, 0.0)

        new_state = STATE_CHASSIS_IDLE
        if abs(linear_speed) > 0.01 or abs(angular_speed) > 0.01:
            new_state = STATE_CHASSIS_TURNING if abs(angular_speed) > 0.01 else STATE_CHASSIS_MOVING
        self.stateStore.set(KEY_CHASSIS_STATE, new_state)
        return True

    def _simulate_stop(self, emergency: bool = False) -> bool:
        self._current_linear_speed = 0.0
        self._current_angular_speed = 0.0
        self._current_steering_angle = 0.0

        self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_CURRENT_STEERING_ANGLE, 0.0)
        self.stateStore.set(KEY_CHASSIS_TARGET_STEERING_ANGLE, 0.0)
        self.stateStore.set(
            KEY_CHASSIS_STATE,
            STATE_CHASSIS_EMERGENCY_STOP if emergency else STATE_CHASSIS_IDLE,
        )
        return True
    
    def move(self, linear_speed: float, angular_speed: float) -> bool:
        '''
        :brief 控制底盘移动（自动适配平台）
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return: 成功返回 True
        '''
        if not self._initialized or self._emergency_stop_event.is_set():
            return False

        if self._simulation_active():
            return self._simulate_move(linear_speed, angular_speed)
        
        try:
            if isinstance(self._kinematics, QuadrupedKinematics):
                return self._move_quadruped(linear_speed, angular_speed)
            else:
                return self._move_ackermann(linear_speed, angular_speed)
        except Exception as e:
            logger.error(f"移动失败: {e}")
            self.handle_error(e, fatal=False, error_code="E6002")
            return False
    
    def _move_ackermann(self, linear_speed: float, angular_speed: float) -> bool:
        '''
        :brief 阿克曼平台移动
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return: 成功返回 True
        '''
        if self._motor_driver is None or self._config is None:
            logger.warning("MotorDriver 不可用")
            return False
        
        config = self._config
        
        # 限制速度
        linear = max(-config.max_linear_speed,
                    min(config.max_linear_speed, linear_speed))
        
        # 计算转向角（阿克曼几何）
        steering_angle = self._calc_steering_angle(linear, angular_speed)
        
        # 差速计算：转弯时内外轮速不同（阿克曼几何）
        left_speed = (linear - angular_speed * config.track_width / 2.0) * config.motor_speed_factor
        right_speed = (linear + angular_speed * config.track_width / 2.0) * config.motor_speed_factor
        
        # 发送电机命令
        speeds = [
            [config.left_rear_motor_id, left_speed],
            [config.right_rear_motor_id, right_speed],
        ]
        self._motor_driver.set_motor_speed(speeds)
        
        # 发送舵机命令
        servo_value = self._calc_servo_value(steering_angle)
        self._motor_driver.pwm_servo_set_position(
            duration=100,
            positions=[[config.steering_servo_id, servo_value]]
        )
        
        # 更新状态
        self._current_linear_speed = linear
        self._current_angular_speed = angular_speed
        self._current_steering_angle = steering_angle
        
        self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, linear)
        self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, angular_speed)
        self.stateStore.set(KEY_CHASSIS_CURRENT_STEERING_ANGLE, steering_angle)
        
        # 更新底盘状态
        new_state = STATE_CHASSIS_TURNING if abs(steering_angle) > 1.0 else STATE_CHASSIS_MOVING
        if abs(linear) < 0.01:
            new_state = STATE_CHASSIS_IDLE
        self.stateStore.set(KEY_CHASSIS_STATE, new_state)
        
        return True
    
    def _move_quadruped(self, linear_speed: float, angular_speed: float) -> bool:
        '''
        :brief 四足平台移动（委托 PuppyMotionEngine）
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return: 成功返回 True
        '''
        if self._kinematics is None:
            logger.warning("运动学策略未初始化")
            return False
        
        limits = self._current_config.get('limits', {})
        max_linear = limits.get('max_linear_speed', 0.3)
        max_angular = limits.get('max_angular_speed', 1.0)
        
        linear = max(-max_linear, min(max_linear, linear_speed))
        angular = max(-max_angular, min(max_angular, angular_speed))
        
        self._kinematics.compute(linear, angular)
        
        # 更新状态
        self._current_linear_speed = linear
        self._current_angular_speed = angular
        
        self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, linear)
        self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, angular)
        
        new_state = STATE_CHASSIS_MOVING if (abs(linear) > 0.01 or abs(angular) > 0.01) else STATE_CHASSIS_IDLE
        self.stateStore.set(KEY_CHASSIS_STATE, new_state)
        
        return True
    
    def stop(self) -> bool:
        '''
        :brief 停止底盘（自动适配平台）
        :return: 成功返回 True
        '''
        if self._simulation_active():
            return self._simulate_stop()
        try:
            if isinstance(self._kinematics, QuadrupedKinematics):
                return self._stop_quadruped()
            else:
                return self._stop_ackermann()
        except Exception as e:
            logger.error(f"停止失败: {e}")
            return False
    
    def _stop_ackermann(self) -> bool:
        '''阿克曼平台停止'''
        if self._motor_driver is None or self._config is None:
            return False
        
        config = self._config
        speeds = [
            [config.left_rear_motor_id, 0],
            [config.right_rear_motor_id, 0],
        ]
        self._motor_driver.set_motor_speed(speeds)
        
        self._current_linear_speed = 0.0
        self._current_angular_speed = 0.0
        self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
        
        return True
    
    def _stop_quadruped(self) -> bool:
        '''四足平台停止'''
        if self._kinematics is not None:
            self._kinematics.compute(0.0, 0.0)
        
        self._current_linear_speed = 0.0
        self._current_angular_speed = 0.0
        self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
        
        return True
    
    def emergency_stop(self) -> bool:
        '''
        :brief 紧急停止
        :return: 成功返回 True
        '''
        self._emergency_stop_event.set()
        self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, True)
        self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_EMERGENCY_STOP)

        if self._simulation_active():
            return self._simulate_stop(emergency=True)
        return self.stop()
    
    def resume(self) -> bool:
        '''
        :brief 从紧急停止恢复
        :return: 成功返回 True
        '''
        self._emergency_stop_event.clear()
        self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, False)
        self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
        
        logger.info("底盘已从紧急停止恢复")
        return True
    
    # ============ 阿克曼几何计算 ============
    
    def _calc_steering_angle(self, linear_speed: float, angular_speed: float) -> float:
        '''
        :brief 计算转向角
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return: 转向角 (度)
        '''
        if abs(linear_speed) < 0.01:
            return 0.0
        if self._config is None:
            return 0.0
        
        config = self._config
        
        try:
            # 阿克曼几何: tan(δ) = L * ω / v
            ratio = (config.wheelbase * angular_speed) / linear_speed
            steering_rad = math.atan(ratio)
            steering_deg = math.degrees(steering_rad)
            
            # 限制范围
            steering_deg = max(-config.max_steering_angle,
                             min(config.max_steering_angle, steering_deg))
            
            return steering_deg * config.steering_direction
            
        except (ValueError, ZeroDivisionError):
            return 0.0
    
    def _calc_servo_value(self, steering_angle: float) -> int:
        '''
        :brief 计算舵机 PWM 值
        :param steering_angle: 转向角 (度)
        :return: 舵机 PWM 值
        '''
        if self._config is None:
            return 1500  # 默认中位值
        
        config = self._config
        
        # 归一化到 [-1, 1]
        normalized = steering_angle / config.max_steering_angle
        normalized = max(-1.0, min(1.0, normalized))
        
        # 转换为舵机值
        servo_value = config.servo_neutral + int(normalized * config.servo_range)
        
        return servo_value
    
    # ============ 事件处理 ============
    
    def _on_move(self, event: ChassisMoveEvent) -> None:
        '''处理移动事件'''
        if not self._initialized:
            return

        result = self.move(event.linear_speed, event.angular_speed)
        if result:
            self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, event.linear_speed)
            self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, event.angular_speed)
            
            self.eventBus.publish(ChassisStatusEvent(
                state=self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE),
                linear_speed=self._current_linear_speed,
                angular_speed=event.angular_speed
            ))
    
    def _on_stop(self, event: ChassisStopEvent) -> None:
        '''处理停止事件'''
        if self._simulation_active():
            self._simulate_stop(emergency=bool(event.emergency))
            self.eventBus.publish(ChassisStatusEvent(
                state=self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE),
                linear_speed=0.0,
                angular_speed=0.0
            ))
            return
        if event.emergency:
            self.emergency_stop()
        else:
            self.stop()
        
        self.eventBus.publish(ChassisStatusEvent(
            state=self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE),
            linear_speed=0.0,
            angular_speed=0.0
        ))
    
    def _on_emergency_stop(self, event: ChassisEmergencyStopEvent) -> None:
        '''处理紧急停止事件'''
        if self._simulation_active():
            old_state = self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
            self._simulate_stop(emergency=True)
            self.eventBus.publish(ChassisStateChangeEvent(
                old_state=old_state,
                new_state=STATE_CHASSIS_EMERGENCY_STOP
            ))
            return
        logger.warning(f"紧急停止: {event.reason}")
        old_state = self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
        self.emergency_stop()
        
        self.eventBus.publish(ChassisStateChangeEvent(
            old_state=old_state,
            new_state=STATE_CHASSIS_EMERGENCY_STOP
        ))
    
    def _on_recovery(self, event: ChassisRecoveryEvent) -> None:
        '''处理恢复事件'''
        if self.resume():
            self.eventBus.publish(ChassisStatusEvent(
                state=STATE_CHASSIS_IDLE,
                linear_speed=0.0,
                angular_speed=0.0
            ))
    
    def _on_teleop(self, event: ChassisTeleopEvent) -> None:
        '''处理遥控事件'''
        if self._config is None:
            return
        
        # 将归一化值转换为实际速度
        linear = event.linear_x * self._config.max_linear_speed
        angular = event.angular_z * self._config.max_angular_speed
        
        self.move(linear, angular)
    
    def _on_brake(self, event: ChassisBrakeEvent) -> None:
        '''处理制动事件'''
        # 取消正在进行的定时运动
        self._motion_cancel.set()
        
        self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_BRAKING)
        self.stop()
        logger.info(f"制动 (strength={event.strength})")
    
    def _on_motion(self, event: MotionEvent) -> None:
        '''
        :brief 处理定时运动事件
        :desc 在独立线程中执行定时运动，运动完成后自动停止并发布 MotionCompleteEvent
        '''
        if not self._initialized or self._config is None:
            return
        if self._simulation_active():
            return
        
        # 取消之前的定时运动
        self._motion_cancel.set()
        if self._motion_thread and self._motion_thread.is_alive():
            self._motion_thread.join(timeout=2.0)
        
        self._motion_cancel.clear()
        self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_MOVING)
        self.stateStore.set(KEY_CHASSIS_TARGET_DURATION, event.duration)
        
        self._motion_thread = threading.Thread(
            target=self._motion_worker,
            args=(event.steering_angle, event.speed, event.duration),
            daemon=True
        )
        self._motion_thread.start()
    
    def _motion_worker(self, steering_angle: float, speed: float, duration: float) -> None:
        '''
        :brief 定时运动线程
        '''
        start_time = time.time()
        try:
            # 计算角速度（从转向角反推）
            if self._config and abs(speed) > 0.01 and abs(steering_angle) > 0.1:
                steering_rad = math.radians(steering_angle)
                angular = speed * math.tan(steering_rad) / self._config.wheelbase
            else:
                angular = 0.0
            
            result = self.move(speed, angular)
            if not result:
                self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_ERROR)
                self.eventBus.publish(MotionErrorEvent(
                    error_type="MOVE_FAILED",
                    error_message="move() 返回 False"
                ))
                return
            
            # 等待持续时间或被取消
            self._motion_cancel.wait(timeout=duration)
            
            actual_duration = time.time() - start_time
            
            # 停止
            self.stop()
            
            if self._motion_cancel.is_set():
                self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_IDLE)
                logger.info("定时运动被取消")
            else:
                self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_COMPLETED)
                self.eventBus.publish(MotionCompleteEvent(
                    success=True,
                    actual_angle=steering_angle,
                    actual_duration=actual_duration
                ))
                logger.info(f"定时运动完成 (duration={actual_duration:.2f}s)")
        
        except Exception as e:
            self.stop()
            self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_ERROR)
            self.eventBus.publish(MotionErrorEvent(
                error_type="MOTION_EXCEPTION",
                error_message=str(e)
            ))
            logger.error(f"定时运动异常: {e}")
    
    # ============ 外设控制 ============
    
    def _on_buzzer(self, event: BuzzerEvent) -> None:
        '''处理蜂鸣器事件'''
        if self._simulation_active():
            return
        if self._motor_driver is None:
            return
        try:
            self._motor_driver.set_buzzer(event.frequency, event.duration)
            logger.debug(f"[Buzzer] freq={event.frequency}Hz, dur={event.duration}s")
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
    
    def _on_led(self, event: LEDEvent) -> None:
        '''处理 LED 事件'''
        if self._simulation_active():
            return
        if self._motor_driver is None:
            return
        try:
            if event.blink:
                self._motor_driver.set_led_blink(
                    event.on_time, event.off_time, event.repeat, event.led_id
                )
                logger.debug(f"[LED] blink on={event.on_time}s off={event.off_time}s x{event.repeat}")
            else:
                self._motor_driver.set_led(event.on)
                logger.debug(f"[LED] {'ON' if event.on else 'OFF'}")
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
    
    def _on_rgb(self, event: RGBEvent) -> None:
        '''处理 RGB 灯事件'''
        if self._simulation_active():
            return
        if self._motor_driver is None or event.colors is None:
            return
        try:
            self._motor_driver.set_rgb(event.colors)
            logger.debug(f"[RGB] {len(event.colors)} lights set")
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
    
    def _on_oled(self, event: OLEDEvent) -> None:
        '''处理 OLED 显示事件'''
        if self._simulation_active():
            return
        if self._motor_driver is None:
            return
        try:
            self._motor_driver.set_oled_text(event.line, event.text)
            logger.debug(f"[OLED] line={event.line} text='{event.text}'")
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
    
    # ============ 传感器读取 ============
    
    def _on_sensor_request(self, event: SensorRequestEvent) -> None:
        '''处理传感器数据请求事件'''
        if self._simulation_active():
            return
        if self._motor_driver is None:
            return
        try:
            imu_data = None
            battery_data = None
            
            if event.sensor_type in ("imu", "all"):
                imu_data = self._motor_driver.get_imu()
                self.stateStore.set(KEY_CHASSIS_IMU_DATA, imu_data)
            
            if event.sensor_type in ("battery", "all"):
                battery_data = self._motor_driver.get_battery()
                self.stateStore.set(KEY_CHASSIS_BATTERY_MV, battery_data)
            
            self.eventBus.publish(SensorDataEvent(
                imu=imu_data,
                battery_mv=battery_data
            ))
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
    
    def start_sensor_loop(self, interval: float = 1.0) -> None:
        '''
        :brief 启动传感器周期轮询
        :param interval: 轮询间隔 (秒)
        '''
        if self._sensor_thread and self._sensor_thread.is_alive():
            return
        
        self._sensor_stop.clear()
        self._sensor_thread = threading.Thread(
            target=self._sensor_loop_worker,
            args=(interval,),
            daemon=True
        )
        self._sensor_thread.start()
        self.stateStore.set(KEY_CHASSIS_SENSOR_LOOP_RUNNING, True)
        logger.info(f"传感器轮询已启动 (interval={interval}s)")
    
    def stop_sensor_loop(self) -> None:
        '''
        :brief 停止传感器周期轮询
        '''
        self._sensor_stop.set()
        if self._sensor_thread and self._sensor_thread.is_alive():
            self._sensor_thread.join(timeout=3.0)
        self.stateStore.set(KEY_CHASSIS_SENSOR_LOOP_RUNNING, False)
        logger.info("传感器轮询已停止")
    
    def _sensor_loop_worker(self, interval: float) -> None:
        '''传感器轮询线程'''
        while not self._sensor_stop.is_set():
            if self._simulation_active():
                self._sensor_stop.wait(timeout=interval)
                continue
            if self._motor_driver:
                try:
                    imu = self._motor_driver.get_imu()
                    battery = self._motor_driver.get_battery()
                    self.stateStore.set(KEY_CHASSIS_IMU_DATA, imu)
                    self.stateStore.set(KEY_CHASSIS_BATTERY_MV, battery)
                except Exception as e:
                    logger.debug(f"传感器读取异常: {e}")
            self._sensor_stop.wait(timeout=interval)
    
    def _on_config_update(self, event: ChassisConfigEvent) -> None:
        '''处理配置更新事件'''
        if event.config:
            # 重新创建配置
            current = self._load_chassis_config(event.config)
            self._config = self._create_config(current)
            self._current_config = current
            logger.info(f"底盘配置已更新: {list(event.config.keys())}")
    
    # ============ 四足平台事件处理 ============
    
    def _get_quadruped_kin(self) -> Optional[QuadrupedKinematics]:
        '''获取四足运动学实例（类型检查）'''
        if isinstance(self._kinematics, QuadrupedKinematics):
            return self._kinematics
        return None
    
    def _on_puppy_stance(self, event: PuppyStanceEvent) -> None:
        '''处理四足姿态控制事件'''
        if self._simulation_active():
            return
        kin = self._get_quadruped_kin()
        if kin is None:
            logger.debug("非四足平台，忽略 PuppyStanceEvent")
            return
        kin.set_stance(event.height, event.pitch, event.roll, event.x_shift, event.run_time)
    
    def _on_puppy_gait(self, event: PuppyGaitEvent) -> None:
        '''处理四足步态切换事件'''
        if self._simulation_active():
            return
        kin = self._get_quadruped_kin()
        if kin is None:
            return
        kin.set_gait(event.gait_name)
    
    def _on_puppy_action(self, event: PuppyActionEvent) -> None:
        '''处理四足动作组执行事件'''
        if self._simulation_active():
            return
        kin = self._get_quadruped_kin()
        if kin is None:
            return
        kin.execute_action(event.action_name, wait=event.wait)
    
    def _on_puppy_go_home(self, event: PuppyGoHomeEvent) -> None:
        '''处理四足回归站姿事件'''
        if self._simulation_active():
            return
        kin = self._get_quadruped_kin()
        if kin is None:
            return
        kin.go_home(event.run_time)
    
    def _on_puppy_arm(self, event: PuppyArmEvent) -> None:
        '''处理四足机械臂控制事件'''
        if self._simulation_active():
            return
        kin = self._get_quadruped_kin()
        if kin is None:
            return
        # 机械臂 IK 通过引擎实现（预留接口）
        logger.info(f"[Puppy] 机械臂移动: ({event.x}, {event.y}, {event.z}), {event.duration}ms")
    
    def _on_puppy_self_balance(self, event: PuppySelfBalanceEvent) -> None:
        '''处理 IMU 自平衡开关事件'''
        if self._simulation_active():
            return
        kin = self._get_quadruped_kin()
        if kin is None:
            return
        kin.set_self_balancing(event.enabled)
    
    # ============ 预制动作系统 ============
    
    def _on_preset_action(self, event: ChassisPresetActionEvent) -> None:
        '''
        :brief 处理预制动作事件
        :desc 将高层命名动作翻译为平台特定的 move/stop 调用
        '''
        if not self._initialized:
            return
        if self._simulation_active():
            return
        
        action = event.action
        if action not in ALL_PRESET_ACTIONS:
            logger.warning(f"[Preset] 未知动作: {action}")
            return
        
        # 读取预制参数
        presets = self._current_config.get('presets', {})
        default_linear = presets.get('default_linear_speed', 0.3)
        turn_angular = presets.get('turn_angular_speed', 0.7)
        arc_angular = presets.get('arc_angular_speed', 0.3)
        speed_step = presets.get('speed_step', 0.1)
        min_rotate_linear = presets.get('min_linear_for_rotate', 0.05)
        
        speed = event.speed if event.speed > 0 else default_linear
        is_quadruped = isinstance(self._kinematics, QuadrupedKinematics)
        
        # 解析动作 → (linear, angular)
        linear, angular = 0.0, 0.0
        
        if action == ACTION_FORWARD:
            linear, angular = speed, 0.0
        elif action == ACTION_BACKWARD:
            linear, angular = -speed, 0.0
        elif action == ACTION_TURN_LEFT:
            linear, angular = speed * 0.5, -turn_angular
        elif action == ACTION_TURN_RIGHT:
            linear, angular = speed * 0.5, turn_angular
        elif action == ACTION_ROTATE_LEFT:
            # 阿克曼无法原地旋转，使用极低速前进+最大转向
            linear = 0.0 if is_quadruped else min_rotate_linear
            angular = -turn_angular
        elif action == ACTION_ROTATE_RIGHT:
            linear = 0.0 if is_quadruped else min_rotate_linear
            angular = turn_angular
        elif action == ACTION_STOP:
            self._motion_cancel.set()
            self.stop()
            self.stateStore.set(KEY_CHASSIS_PRESET_ACTION, "")
            self.eventBus.publish(ChassisStatusEvent(
                state=STATE_CHASSIS_IDLE,
                linear_speed=0.0,
                angular_speed=0.0,
            ))
            return
        elif action == ACTION_ARC_LEFT:
            linear, angular = speed, -arc_angular
        elif action == ACTION_ARC_RIGHT:
            linear, angular = speed, arc_angular
        elif action == ACTION_SPEED_UP:
            current = abs(self._current_linear_speed)
            direction = 1.0 if self._current_linear_speed >= 0 else -1.0
            max_speed = self._current_config.get('limits', {}).get(
                'max_linear_speed', 0.6)
            linear = direction * min(current + speed_step, max_speed)
            angular = self._current_angular_speed
        elif action == ACTION_SLOW_DOWN:
            current = abs(self._current_linear_speed)
            direction = 1.0 if self._current_linear_speed >= 0 else -1.0
            linear = direction * max(current - speed_step, 0.0)
            angular = self._current_angular_speed
        
        self.stateStore.set(KEY_CHASSIS_PRESET_ACTION, action)
        
        if event.duration > 0:
            self._start_preset_timed(action, linear, angular, event.duration)
        else:
            result = self.move(linear, angular)
            if result:
                self.eventBus.publish(ChassisStatusEvent(
                    state=self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE),
                    linear_speed=linear,
                    angular_speed=angular,
                ))
                logger.info(f"[Preset] {action} (linear={linear:.2f}, angular={angular:.2f})")
    
    def _start_preset_timed(self, action: str, linear: float,
                            angular: float, duration: float) -> None:
        '''
        :brief 启动定时预制动作
        :param action: 动作名称
        :param linear: 线速度
        :param angular: 角速度
        :param duration: 持续时间 (秒)
        '''
        # 取消之前的定时运动
        self._motion_cancel.set()
        if self._motion_thread and self._motion_thread.is_alive():
            self._motion_thread.join(timeout=2.0)
        
        self._motion_cancel.clear()
        self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_MOVING)
        
        self._motion_thread = threading.Thread(
            target=self._preset_worker,
            args=(action, linear, angular, duration),
            daemon=True,
        )
        self._motion_thread.start()
    
    def _preset_worker(self, action: str, linear: float,
                       angular: float, duration: float) -> None:
        '''
        :brief 预制定时动作线程
        '''
        start_time = time.time()
        try:
            result = self.move(linear, angular)
            if not result:
                self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_ERROR)
                return
            
            self._motion_cancel.wait(timeout=duration)
            actual = time.time() - start_time
            
            self.stop()
            self.stateStore.set(KEY_CHASSIS_PRESET_ACTION, "")
            
            if self._motion_cancel.is_set():
                self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_IDLE)
                logger.info(f"[Preset] {action} 被取消")
            else:
                self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_COMPLETED)
                self.eventBus.publish(ChassisPresetActionCompleteEvent(
                    action=action,
                    success=True,
                    actual_duration=actual,
                ))
                logger.info(f"[Preset] {action} 完成 ({actual:.2f}s)")
        
        except Exception as e:
            self.stop()
            self.stateStore.set(KEY_CHASSIS_MOTION_STATUS, STATE_CHASSIS_MOTION_ERROR)
            self.stateStore.set(KEY_CHASSIS_PRESET_ACTION, "")
            logger.error(f"[Preset] {action} 异常: {e}")
    
    # ============ 运动学策略 ============
    
    def _init_kinematics(self, config_dict: Dict[str, Any]) -> None:
        '''
        :brief 根据配置创建运动学策略实例
        :param config_dict: 底盘配置字典
        '''
        kinematics_type = config_dict.get('kinematics_type', 'ackermann')
        
        # 安全校验：平台类型与运动学策略是否匹配
        try:
            platform = self.get_effective_platform()
        except Exception:
            platform = PLATFORM_TEST
        
        if platform == PLATFORM_DOG and kinematics_type != 'quadruped':
            logger.warning(
                f"平台类型为四足(dog)但运动学策略为 {kinematics_type}，"
                "强制切换为 quadruped"
            )
            kinematics_type = 'quadruped'
            config_dict['kinematics_type'] = 'quadruped'
        elif platform == PLATFORM_CAR and kinematics_type == 'quadruped':
            logger.warning(
                "平台类型为小车(car)但运动学策略为 quadruped，"
                "强制切换为 ackermann"
            )
            kinematics_type = 'ackermann'
            config_dict['kinematics_type'] = 'ackermann'
        
        # 构建运动学配置
        kinematics_config = self._build_kinematics_config(config_dict)
        
        if kinematics_type == 'quadruped':
            self._kinematics = QuadrupedKinematics(kinematics_config)
            # 注入 motor_driver 和 eventBus 以初始化引擎
            if self._motor_driver is not None:
                self._kinematics.init_engine(
                    motor_driver=self._motor_driver,
                    event_bus=self.eventBus,
                )
                self._kinematics.start()
            logger.info("运动学策略: 四足 (quadruped)")
        else:
            self._kinematics = AckermannKinematics(kinematics_config)
            logger.info("运动学策略: 阿克曼 (ackermann)")
        
        self.stateStore.set(KEY_CHASSIS_KINEMATICS_TYPE, kinematics_type)
    
    def _build_kinematics_config(self, config_dict: Dict[str, Any]) -> Dict[str, Any]:
        '''
        :brief 将配置转换为运动学所需的结构
        :desc 根据 kinematics_type 返回对应格式的配置。
              四足平台直接使用 controller_quadruped.json 的完整结构。
        '''
        kinematics_type = config_dict.get('kinematics_type', 'ackermann')
        
        if kinematics_type == 'quadruped':
            # 四足配置直接透传（已是嵌套结构）
            return config_dict
        
        # 阿克曼配置：扁平 → 嵌套
        return {
            'geometry': {
                'wheelbase': config_dict.get('wheelbase', DEFAULT_WHEELBASE),
                'track_width': config_dict.get('track_width', DEFAULT_TRACK_WIDTH),
                'wheel_diameter': config_dict.get('wheel_diameter', DEFAULT_WHEEL_DIAMETER),
            },
            'limits': {
                'max_linear_speed': config_dict.get('max_linear_speed', DEFAULT_MAX_LINEAR_SPEED),
                'max_angular_speed': config_dict.get('max_angular_speed', DEFAULT_MAX_ANGULAR_SPEED),
                'max_steering_angle': config_dict.get('max_steering_angle', 29.0),
            },
            'motor': {
                'left_rear_id': config_dict.get('left_rear_motor_id', 3),
                'right_rear_id': config_dict.get('right_rear_motor_id', 4),
                'speed_factor': config_dict.get('motor_speed_factor', 1.0),
            },
            'servo': {
                'steering_id': config_dict.get('steering_servo_id', 1),
                'steering_center': config_dict.get('servo_neutral', 1500),
                'steering_range': config_dict.get('servo_range', 500),
                'steering_direction': config_dict.get('steering_direction', 1),
            },
        }
    
    # ============ 里程计 ============
    
    def _init_odometry(self, config_dict: Dict[str, Any]) -> None:
        '''
        :brief 初始化里程计系统
        :param config_dict: 底盘配置字典
        '''
        # 从 ConfigManager 加载 odometry 配置
        odom_config: Dict[str, Any] = {}
        config_mgr = self.get_config_manager()
        if config_mgr:
            try:
                chassis_cfg = config_mgr.load("controller")
                odom_config = chassis_cfg.get('odometry', {})
            except Exception as e:
                logger.debug(f"[Config] 加载里程计配置异常: {e}")
        
        self._odom_enabled = odom_config.get('enabled', True)
        self._odom_update_rate = odom_config.get('update_rate', 20)
        self._odom_linear_correction = odom_config.get('linear_correction_factor', 1.0)
        self._odom_angular_correction = odom_config.get('angular_correction_factor', 1.0)
        
        # 初始化里程计状态
        self._reset_odometry()
        
        # 存储校正因子
        self.stateStore.set(KEY_CHASSIS_LINEAR_CORRECTION, self._odom_linear_correction)
        self.stateStore.set(KEY_CHASSIS_ANGULAR_CORRECTION, self._odom_angular_correction)
        
        if not self._odom_enabled:
            logger.info("里程计已禁用")
            return
        
        if self._kinematics is None:
            logger.warning("运动学策略未初始化，无法启动里程计")
            return
        
        # 启动里程计线程
        self._odom_stop.clear()
        self._odom_thread = threading.Thread(
            target=self._odometry_worker,
            name="OdometryThread",
            daemon=True,
        )
        self._odom_thread.start()
        logger.info(
            f"里程计已启动 (rate={self._odom_update_rate}Hz, "
            f"linear_corr={self._odom_linear_correction}, "
            f"angular_corr={self._odom_angular_correction})"
        )
    
    def _stop_odometry(self) -> None:
        '''
        :brief 停止里程计线程
        '''
        self._odom_stop.set()
        if self._odom_thread and self._odom_thread.is_alive():
            self._odom_thread.join(timeout=2.0)
        self._odom_thread = None
    
    def _reset_odometry(self) -> None:
        '''
        :brief 重置里程计累积位姿
        '''
        with self._odom_lock:
            self._odom_x = 0.0
            self._odom_y = 0.0
            self._odom_yaw = 0.0
        
        self.stateStore.set(KEY_CHASSIS_ODOM_X, 0.0)
        self.stateStore.set(KEY_CHASSIS_ODOM_Y, 0.0)
        self.stateStore.set(KEY_CHASSIS_ODOM_YAW, 0.0)
        self.stateStore.set(KEY_CHASSIS_ODOM_LINEAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_ODOM_ANGULAR_SPEED, 0.0)
        
        logger.debug("里程计已重置")
    
    def _odometry_worker(self) -> None:
        '''
        :brief 里程计更新线程
        :desc
            以 odom_update_rate 频率周期运行，调用运动学策略的
            compute_odometry() 计算位姿增量，并累积到全局位姿中。
        '''
        interval = 1.0 / self._odom_update_rate if self._odom_update_rate > 0 else 0.05
        last_time = time.time()
        
        while not self._odom_stop.is_set():
            self._odom_stop.wait(timeout=interval)
            if self._odom_stop.is_set():
                break
            
            now = time.time()
            dt = now - last_time
            last_time = now
            
            if dt <= 0 or self._kinematics is None:
                continue
            
            try:
                self._update_odometry(dt)
            except Exception as e:
                logger.debug(f"里程计更新异常: {e}")
    
    def _update_odometry(self, dt: float) -> None:
        '''
        :brief 执行一次里程计更新
        :param dt: 时间步长 (秒)
        '''
        if self._simulation_active():
            return
        # 读取当前电机速度（使用命令速度近似，因为没有编码器反馈）
        linear = self._current_linear_speed
        angular = self._current_angular_speed
        
        if abs(linear) < 1e-6 and abs(angular) < 1e-6:
            return
        
        # 使用运动学策略计算里程计增量
        # motor_speeds 为 [左后轮速, 右后轮速]，此处用命令速度近似
        # 在有编码器反馈时应替换为实际反馈值
        motor_speed_value = linear
        if self._config:
            motor_speed_value = linear / (math.pi * self._config.wheel_diameter) \
                if self._config.wheel_diameter > 0 else linear
        
        motor_speeds = [motor_speed_value, motor_speed_value]
        
        dx, dy, dyaw = self._kinematics.compute_odometry(motor_speeds, dt)
        
        # 应用校正因子
        dx *= self._odom_linear_correction
        dy *= self._odom_linear_correction
        dyaw *= self._odom_angular_correction
        
        # 累积全局位姿（从机器人坐标系转换到世界坐标系）
        with self._odom_lock:
            cos_yaw = math.cos(self._odom_yaw)
            sin_yaw = math.sin(self._odom_yaw)
            
            self._odom_x += dx * cos_yaw - dy * sin_yaw
            self._odom_y += dx * sin_yaw + dy * cos_yaw
            self._odom_yaw += dyaw
            
            # 归一化航向角到 [-π, π]
            self._odom_yaw = math.atan2(
                math.sin(self._odom_yaw),
                math.cos(self._odom_yaw),
            )
            
            odom_x = self._odom_x
            odom_y = self._odom_y
            odom_yaw = self._odom_yaw
        
        # 更新状态存储
        self.stateStore.set(KEY_CHASSIS_ODOM_X, odom_x)
        self.stateStore.set(KEY_CHASSIS_ODOM_Y, odom_y)
        self.stateStore.set(KEY_CHASSIS_ODOM_YAW, odom_yaw)
        self.stateStore.set(KEY_CHASSIS_ODOM_LINEAR_SPEED, linear)
        self.stateStore.set(KEY_CHASSIS_ODOM_ANGULAR_SPEED, angular)
        
        # 发布里程计事件
        self.eventBus.publish(OdometryUpdateEvent(
            source=self.module_name,
            x=odom_x,
            y=odom_y,
            yaw=odom_yaw,
            linear_speed=linear,
            angular_speed=angular,
        ))
    
    def _on_odometry_reset(self, event: OdometryResetEvent) -> None:
        '''处理里程计重置事件'''
        self._reset_odometry()
    
    # ============ 状态查询 ============
    
    def get_status(self) -> Dict[str, Any]:
        '''
        :brief 获取底盘状态
        :return: 状态字典
        '''
        with self._odom_lock:
            odom = {
                'x': self._odom_x,
                'y': self._odom_y,
                'yaw': self._odom_yaw,
            }
        
        return {
            'initialized': self._initialized,
            'state': self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE),
            'current_linear_speed': self._current_linear_speed,
            'current_steering_angle': self._current_steering_angle,
            'emergency_stopped': self._emergency_stop_event.is_set(),
            'communication_ok': self.stateStore.get(KEY_CHASSIS_COMMUNICATION_OK, False),
            'odometry': odom,
            'kinematics_type': self.stateStore.get(KEY_CHASSIS_KINEMATICS_TYPE, 'ackermann'),
        }
    
    def get_config(self) -> Dict[str, Any]:
        '''
        :brief 获取当前配置
        :return: 配置字典
        '''
        if self._config is None:
            return {}
        
        return {
            'wheelbase': self._config.wheelbase,
            'track_width': self._config.track_width,
            'wheel_diameter': self._config.wheel_diameter,
            'max_linear_speed': self._config.max_linear_speed,
            'max_angular_speed': self._config.max_angular_speed,
            'max_steering_angle': self._config.max_steering_angle,
        }


# 导出
__all__ = [
    'ChassisController',
    'AckermannConfig',
    # 事件
    'ChassisMoveEvent',
    'ChassisStopEvent',
    'ChassisEmergencyStopEvent',
    'ChassisRecoveryEvent',
    'ChassisStatusEvent',
    'ChassisConfigEvent',
    'ChassisTeleopEvent',
    'ChassisStateChangeEvent',
    'ChassisErrorEvent',
    'OdometryUpdateEvent',
    'OdometryResetEvent',
    # 四足事件
    'PuppyStanceEvent',
    'PuppyGaitEvent',
    'PuppyActionEvent',
    'PuppyGoHomeEvent',
    'PuppyArmEvent',
    'PuppySelfBalanceEvent',
    # 预制动作
    'ChassisPresetActionEvent',
    'ChassisPresetActionCompleteEvent',
    'ALL_PRESET_ACTIONS',
    'ACTION_FORWARD',
    'ACTION_BACKWARD',
    'ACTION_TURN_LEFT',
    'ACTION_TURN_RIGHT',
    'ACTION_ROTATE_LEFT',
    'ACTION_ROTATE_RIGHT',
    'ACTION_STOP',
    'ACTION_ARC_LEFT',
    'ACTION_ARC_RIGHT',
    'ACTION_SPEED_UP',
    'ACTION_SLOW_DOWN',
    # 状态
    'KEY_CHASSIS_STATE',
    'KEY_CHASSIS_IS_RUNNING',
    'KEY_CHASSIS_CURRENT_LINEAR_SPEED',
    'KEY_CHASSIS_CURRENT_ANGULAR_SPEED',
    'KEY_CHASSIS_EMERGENCY_STOP_FLAG',
    'KEY_CHASSIS_ODOM_X',
    'KEY_CHASSIS_ODOM_Y',
    'KEY_CHASSIS_ODOM_YAW',
    'KEY_CHASSIS_PRESET_ACTION',
    'STATE_CHASSIS_IDLE',
    'STATE_CHASSIS_MOVING',
    'STATE_CHASSIS_TURNING',
    'STATE_CHASSIS_EMERGENCY_STOP',
    # 默认值
    'DEFAULT_WHEELBASE',
    'DEFAULT_TRACK_WIDTH',
    'DEFAULT_WHEEL_DIAMETER',
    'DEFAULT_MAX_LINEAR_SPEED',
    'DEFAULT_MAX_ANGULAR_SPEED',
]
