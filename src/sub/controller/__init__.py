'''
:brief 阿克曼底盘控制模块
:desc 
    提供阿克曼转向底盘的控制功能，仅依赖 HAL MotorDriver。
    采用事件驱动架构，支持速度控制、转向控制和紧急停止。

:author yy, k1d
:date 2026/02/05
:version 1.0.0
:history
    1.0.0 - 2026/02/05
        :brief 重构简化，移除工厂模式，统一使用 ConfigManager 和 HAL
    0.3.0 - 2026/01/05
        :brief 重构为支持多底盘类型的架构
    0.1.0 - 2026/01/05
        :brief First Commit
'''
from __future__ import annotations

import math
import logging
from dataclasses import dataclass
from typing import Optional, Dict, Any, TYPE_CHECKING

from core.init.submod import SubModule

# 导入事件
from .events import (
    ChassisMoveEvent,
    ChassisStopEvent,
    ChassisStatusEvent,
    ChassisConfigEvent,
    ChassisEmergencyStopEvent,
    ChassisRecoveryEvent,
    ChassisTeleopEvent,
    ChassisStateChangeEvent,
    ChassisErrorEvent,
)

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
    STATE_CHASSIS_IDLE,
    STATE_CHASSIS_MOVING,
    STATE_CHASSIS_TURNING,
    STATE_CHASSIS_EMERGENCY_STOP,
    DEFAULT_WHEELBASE,
    DEFAULT_TRACK_WIDTH,
    DEFAULT_WHEEL_DIAMETER,
    DEFAULT_MAX_LINEAR_SPEED,
    DEFAULT_MAX_ANGULAR_SPEED,
)

if TYPE_CHECKING:
    from core.hal import MotorDriver

logger = logging.getLogger(__name__)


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
    :brief 阿克曼底盘控制器
    :desc 
        控制阿克曼转向底盘（前轮转向，后轮驱动）。
        通过 HAL MotorDriver 与硬件通信。
    
    :attention
        - 仅依赖 HAL MotorDriver，不直接操作串口
        - 配置通过 ConfigManager 或 kwargs 传入
    '''
    
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "ChassisController"
        
        # HAL 设备
        self._motor_driver: Optional[MotorDriver] = None
        
        # 配置
        self._config: Optional[AckermannConfig] = None
        
        # 运动状态
        self._current_linear_speed: float = 0.0
        self._current_steering_angle: float = 0.0
        self._emergency_stopped: bool = False
    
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
            
            # 4. 订阅事件
            self.subscribe_events()
            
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
            self.handle_error(e, fatal=True)
            raise
    
    def shutdown(self) -> None:
        '''
        :brief 关闭底盘控制器
        '''
        if not self._initialized:
            return
        
        try:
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
            self.handle_error(e, fatal=False)
    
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
        
        # 尝试从 ConfigManager 加载
        config_mgr = self.get_config_manager()
        if config_mgr:
            try:
                chassis_cfg = config_mgr.load("chassis")
                
                # 解析嵌套结构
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
                logger.debug("从 ConfigManager 加载底盘配置")
                
            except FileNotFoundError:
                logger.debug("chassis.json 不存在，使用默认配置")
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
        self._emergency_stopped = False
    
    # ============ 事件订阅 ============
    
    def subscribe_events(self) -> None:
        self.eventBus.subscribe(ChassisMoveEvent, self._on_move)
        self.eventBus.subscribe(ChassisStopEvent, self._on_stop)
        self.eventBus.subscribe(ChassisEmergencyStopEvent, self._on_emergency_stop)
        self.eventBus.subscribe(ChassisRecoveryEvent, self._on_recovery)
        self.eventBus.subscribe(ChassisTeleopEvent, self._on_teleop)
        self.eventBus.subscribe(ChassisConfigEvent, self._on_config_update)
    
    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(ChassisMoveEvent, self._on_move)
        self.eventBus.unsubscribe(ChassisStopEvent, self._on_stop)
        self.eventBus.unsubscribe(ChassisEmergencyStopEvent, self._on_emergency_stop)
        self.eventBus.unsubscribe(ChassisRecoveryEvent, self._on_recovery)
        self.eventBus.unsubscribe(ChassisTeleopEvent, self._on_teleop)
        self.eventBus.unsubscribe(ChassisConfigEvent, self._on_config_update)
    
    # ============ 核心控制方法 ============
    
    def move(self, linear_speed: float, angular_speed: float) -> bool:
        '''
        :brief 控制底盘移动
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return: 成功返回 True
        '''
        if not self._initialized or self._emergency_stopped or self._config is None:
            return False
        
        if self._motor_driver is None:
            logger.warning("MotorDriver 不可用")
            return False
        
        config = self._config  # 类型断言
        
        try:
            # 限制速度
            linear = max(-config.max_linear_speed,
                        min(config.max_linear_speed, linear_speed))
            
            # 计算转向角（阿克曼几何）
            steering_angle = self._calc_steering_angle(linear, angular_speed)
            
            # 计算电机值
            motor_value = linear * config.motor_speed_factor
            
            # 发送电机命令
            speeds = [
                [config.left_rear_motor_id, motor_value],
                [config.right_rear_motor_id, motor_value],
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
            
        except Exception as e:
            logger.error(f"移动失败: {e}")
            self.handle_error(e, fatal=False)
            return False
    
    def stop(self) -> bool:
        '''
        :brief 停止底盘
        :return: 成功返回 True
        '''
        if self._motor_driver is None or self._config is None:
            return False
        
        config = self._config
        
        try:
            # 停止电机
            speeds = [
                [config.left_rear_motor_id, 0],
                [config.right_rear_motor_id, 0],
            ]
            self._motor_driver.set_motor_speed(speeds)
            
            # 更新状态
            self._current_linear_speed = 0.0
            self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
            
            return True
            
        except Exception as e:
            logger.error(f"停止失败: {e}")
            return False
    
    def emergency_stop(self) -> bool:
        '''
        :brief 紧急停止
        :return: 成功返回 True
        '''
        self._emergency_stopped = True
        self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, True)
        self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_EMERGENCY_STOP)
        
        return self.stop()
    
    def resume(self) -> bool:
        '''
        :brief 从紧急停止恢复
        :return: 成功返回 True
        '''
        self._emergency_stopped = False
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
    
    def _on_config_update(self, event: ChassisConfigEvent) -> None:
        '''处理配置更新事件'''
        if event.config:
            # 重新创建配置
            current = self._load_chassis_config(event.config)
            self._config = self._create_config(current)
            self._current_config = current
            logger.info(f"底盘配置已更新: {list(event.config.keys())}")
    
    # ============ 状态查询 ============
    
    def get_status(self) -> Dict[str, Any]:
        '''
        :brief 获取底盘状态
        :return: 状态字典
        '''
        return {
            'initialized': self._initialized,
            'state': self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE),
            'current_linear_speed': self._current_linear_speed,
            'current_steering_angle': self._current_steering_angle,
            'emergency_stopped': self._emergency_stopped,
            'communication_ok': self.stateStore.get(KEY_CHASSIS_COMMUNICATION_OK, False),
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
    # 状态
    'KEY_CHASSIS_STATE',
    'KEY_CHASSIS_IS_RUNNING',
    'KEY_CHASSIS_CURRENT_LINEAR_SPEED',
    'KEY_CHASSIS_CURRENT_ANGULAR_SPEED',
    'KEY_CHASSIS_EMERGENCY_STOP_FLAG',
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