'''底盘控制模块

该文件是底盘控制模块的主要入口，提供了底盘控制的核心功能和接口。
模块采用事件驱动架构，通过事件总线与系统其他模块进行通信。

:author yy
:date 2026/1/5
:version 0.1.1
:history
    0.1.1 - 2026/1/5
        :brief 增加通信状态监控和错误处理功能
    0.1.0 - 2026/1/5
        :brief First Commit
'''
from typing import *
import logging
import time

# 导入阿克曼控制器相关类
from .ackermann_controller import (
    AckermannController,     # 阿克曼控制器
    AckermannConfig,         # 阿克曼配置类
    AckermannKinematics,     # 阿克曼运动学计算类
    RobotController,         # 机器人控制器
    ServoController,         # 舵机控制器
    AckermannState as AckermannStateEnum  # 阿克曼状态枚举
)

# 导入底盘事件类
from .events import (
    ChassisMoveEvent,                # 底盘移动事件
    ChassisStopEvent,                # 底盘停止事件
    ChassisBrakeEvent,               # 底盘制动事件
    ChassisStatusEvent,              # 底盘状态事件
    ChassisConfigEvent,              # 底盘配置事件
    ChassisEmergencyStopEvent,       # 底盘紧急停止事件
    ChassisRecoveryEvent,            # 底盘恢复事件
    ChassisTeleopEvent,              # 底盘遥控事件
    ChassisStateChangeEvent,         # 底盘状态变化事件
    ChassisCommunicationEvent,       # 底盘通信状态事件
    ChassisErrorEvent,               # 底盘错误事件
    ChassisParameterValidationEvent  # 底盘参数验证事件
)
from .states import (
    KEY_CHASSIS_STATE,
    STATE_CHASSIS_IDLE,
    STATE_CHASSIS_MOVING,
    STATE_CHASSIS_TURNING,
    STATE_CHASSIS_BRAKING,
    STATE_CHASSIS_EMERGENCY_STOP,
    ALL_CHASSIS_STATES,
    KEY_CHASSIS_CURRENT_LINEAR_SPEED,
    KEY_CHASSIS_CURRENT_ANGULAR_SPEED,
    KEY_CHASSIS_TARGET_LINEAR_SPEED,
    KEY_CHASSIS_TARGET_ANGULAR_SPEED,
    KEY_CHASSIS_WHEELBASE,
    KEY_CHASSIS_TRACK_WIDTH,
    KEY_CHASSIS_WHEEL_DIAMETER,
    KEY_CHASSIS_MAX_LINEAR_SPEED,
    KEY_CHASSIS_MAX_ANGULAR_SPEED,
    KEY_CHASSIS_MAX_STEERING_ANGLE,
    KEY_CHASSIS_LEFT_REAR_MOTOR_ID,
    KEY_CHASSIS_RIGHT_REAR_MOTOR_ID,
    KEY_CHASSIS_STEERING_SERVO_ID,
    KEY_CHASSIS_SERVO_NEUTRAL,
    KEY_CHASSIS_SERVO_RANGE,
    KEY_CHASSIS_ACCELERATION,
    KEY_CHASSIS_DECELERATION,
    KEY_CHASSIS_STEERING_RATE,
    KEY_CHASSIS_EMERGENCY_STOP_FLAG,
    KEY_CHASSIS_IS_RUNNING,
    KEY_CHASSIS_COMMUNICATION_OK,
    KEY_CHASSIS_LAST_SUCCESS_TIME,
    KEY_CHASSIS_ERROR_COUNT,
    KEY_CHASSIS_MAX_ERROR_COUNT,
    KEY_CHASSIS_COMMUNICATION_TIMEOUT
)

logger = logging.getLogger(__name__)


class ChassisModule:
    '''底盘控制模块
    '''
    
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        self.eventBus = eventBus
        self.stateStore = stateStore
        self.dataBuffer = dataBuffer
        self.streamChannel = streamChannel
        
        self.controller = None
        self.is_initialized = False
        
        # 订阅事件
        self._subscribe_events()
        
    def _subscribe_events(self):
        '''订阅事件
        
        订阅系统中与底盘控制相关的所有事件，并注册相应的事件处理方法。
        '''
        self.eventBus.subscribe(ChassisMoveEvent, self._on_move_event)         # 订阅移动事件
        self.eventBus.subscribe(ChassisStopEvent, self._on_stop_event)         # 订阅停止事件
        self.eventBus.subscribe(ChassisEmergencyStopEvent, self._on_emergency_stop_event)  # 订阅紧急停止事件
        self.eventBus.subscribe(ChassisRecoveryEvent, self._on_recovery_event)  # 订阅恢复事件
        self.eventBus.subscribe(ChassisConfigEvent, self._on_config_event)     # 订阅配置事件
        self.eventBus.subscribe(ChassisTeleopEvent, self._on_teleop_event)     # 订阅遥控事件
    
    def initialize(self, config: dict = None):
        '''初始化底盘控制模块
        
        初始化底盘控制模块的配置和状态，创建机器人控制器实例。
        
        Args:
            config: 可选的配置参数字典，将覆盖默认配置
        
        Raises:
            Exception: 如果初始化失败
        '''
        try:
            # 设置默认配置参数
            default_config = {
                KEY_CHASSIS_WHEELBASE: 0.145,          # 轴距 (m)
                KEY_CHASSIS_TRACK_WIDTH: 0.133,         # 轮距 (m)
                KEY_CHASSIS_WHEEL_DIAMETER: 0.067,      # 车轮直径 (m)
                KEY_CHASSIS_MAX_LINEAR_SPEED: 0.6,      # 最大线速度 (m/s)
                KEY_CHASSIS_MAX_ANGULAR_SPEED: 1.0,     # 最大角速度 (rad/s)
                KEY_CHASSIS_MAX_STEERING_ANGLE: 29.0,   # 最大转向角度 (deg)
                KEY_CHASSIS_LEFT_REAR_MOTOR_ID: 3,      # 左后电机ID
                KEY_CHASSIS_RIGHT_REAR_MOTOR_ID: 4,     # 右后电机ID
                KEY_CHASSIS_STEERING_SERVO_ID: 1,       # 转向舵机ID
                KEY_CHASSIS_SERVO_NEUTRAL: 1500,        # 舵机中立位置 (μs)
                KEY_CHASSIS_SERVO_RANGE: 1000,          # 舵机脉冲范围 (μs)
                KEY_CHASSIS_ACCELERATION: 0.5,          # 加速度 (m/s²)
                KEY_CHASSIS_DECELERATION: 0.8,          # 减速度 (m/s²)
                KEY_CHASSIS_STEERING_RATE: 30.0         # 转向速率 (deg/s)
            }
            
            # 如果提供了配置，合并到默认配置中
            if config:
                default_config.update(config)
            
            # 将配置参数保存到状态存储
            for key, value in default_config.items():
                self.stateStore.set(key, value)
            
            # 设置底盘初始状态
            self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)              # 初始状态为空闲
            self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)             # 当前线速度为0
            self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)            # 当前角速度为0
            self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, 0.0)              # 目标线速度为0
            self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, False)            # 紧急停止标志为False
            self.stateStore.set(KEY_CHASSIS_IS_RUNNING, False)                     # 运行标志为False
            
            # 初始化机器人控制器实例
            self.controller = RobotController()
            
            # 初始化完成，更新状态
            self.is_initialized = True
            self.stateStore.set(KEY_CHASSIS_IS_RUNNING, True)
            
            logger.info("✓ 底盘控制模块初始化完成")
            
            # 发布初始化完成状态事件
            self.eventBus.publish(ChassisStatusEvent(
                state=STATE_CHASSIS_IDLE,
                linear_speed=0.0,
                angular_speed=0.0
            ))
            
        except Exception as e:
            logger.error(f"✗ 底盘控制模块初始化失败: {e}")
            import traceback
            traceback.print_exc()
            raise
    
    def _on_move_event(self, event: ChassisMoveEvent):
        '''处理移动事件
        
        当收到移动事件时，控制底盘按照指定的线速度和角速度进行移动。
        
        Args:
            event: ChassisMoveEvent对象，包含目标线速度和角速度
        '''
        if not self.is_initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            # 限制速度在安全范围内
            max_linear = self.stateStore.get(KEY_CHASSIS_MAX_LINEAR_SPEED, 0.6)
            max_angular = self.stateStore.get(KEY_CHASSIS_MAX_ANGULAR_SPEED, 1.0)
            
            linear_speed = max(-max_linear, min(max_linear, event.linear_speed))
            angular_speed = max(-max_angular, min(max_angular, event.angular_speed))
            
            # 更新目标速度到状态存储
            self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, linear_speed)
            self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, angular_speed)
            
            # 执行移动命令
            result = self.controller.move(linear_speed, angular_speed)
            if result:
                logger.info(f"底盘移动命令执行成功: 线速度={linear_speed}, 角速度={angular_speed}")
                
                # 更新当前状态
                new_state = STATE_CHASSIS_TURNING if angular_speed != 0 else STATE_CHASSIS_MOVING
                self.stateStore.set(KEY_CHASSIS_STATE, new_state)
                self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, linear_speed)
                self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, angular_speed)
                
                # 发布状态事件
                self.eventBus.publish(ChassisStatusEvent(
                    state=new_state,
                    linear_speed=linear_speed,
                    angular_speed=angular_speed
                ))
        except Exception as e:
            logger.error(f"处理移动事件失败: {e}")
    
    def _on_stop_event(self, event: ChassisStopEvent):
        '''处理停止事件
        
        当收到停止事件时，控制底盘停止移动。
        
        Args:
            event: ChassisStopEvent对象，包含是否紧急停止的标志
        '''
        if not self.is_initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            # 执行停止命令
            self.controller.stop(event.emergency)
            logger.info(f"底盘停止命令执行成功: emergency={event.emergency}")
            
            # 更新状态存储
            self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)
            
            # 更新底盘状态
            old_state = self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
            new_state = STATE_CHASSIS_EMERGENCY_STOP if event.emergency else STATE_CHASSIS_IDLE
            self.stateStore.set(KEY_CHASSIS_STATE, new_state)
            
            # 发布状态事件
            self.eventBus.publish(ChassisStatusEvent(
                state=new_state,
                linear_speed=0.0,
                angular_speed=0.0
            ))
        except Exception as e:
            logger.error(f"处理停止事件失败: {e}")
    
    def _on_emergency_stop_event(self, event: ChassisEmergencyStopEvent):
        '''处理紧急停止事件
        '''
        if not self.is_initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            self.controller.emergency_stop()
            logger.warning(f"底盘紧急停止命令执行成功: {event.reason}")
            
            # 更新状态
            self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, True)
            old_state = self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
            self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_EMERGENCY_STOP)
            
            # 发布状态改变事件
            self.eventBus.publish(ChassisStateChangeEvent(
                old_state=old_state,
                new_state=STATE_CHASSIS_EMERGENCY_STOP
            ))
        except Exception as e:
            logger.error(f"处理紧急停止事件失败: {e}")
    
    def _on_recovery_event(self, event: ChassisRecoveryEvent):
        '''处理恢复事件
        
        当收到恢复事件时，尝试从紧急停止状态恢复正常运行。
        
        Args:
            event: ChassisRecoveryEvent对象，包含恢复命令的相关信息
        '''
        if not self.is_initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            result = self.controller.resume()
            if result:
                logger.info("底盘恢复命令执行成功")
                
                # 更新状态存储
                self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, False)
                old_state = self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_EMERGENCY_STOP)
                self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
                
                # 发布状态事件
                self.eventBus.publish(ChassisStatusEvent(
                    state=STATE_CHASSIS_IDLE,
                    linear_speed=0.0,
                    angular_speed=0.0
                ))
            else:
                logger.warning("底盘恢复命令执行失败")
        except Exception as e:
            logger.error(f"处理恢复事件失败: {e}")
    
    def _on_config_event(self, event: ChassisConfigEvent):
        '''处理配置事件
        
        当收到配置事件时，更新底盘的配置参数。
        
        Args:
            event: ChassisConfigEvent对象，包含配置参数字典
        '''
        if not self.is_initialized:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            # 更新配置参数到状态存储
            for key, value in event.config.items():
                self.stateStore.set(key, value)
            
            logger.info(f"底盘配置更新成功: {event.config}")
        except Exception as e:
            logger.error(f"处理配置事件失败: {e}")
    
    def _on_teleop_event(self, event: ChassisTeleopEvent):
        '''处理遥控事件
        
        当收到遥控事件时，根据遥控指令控制底盘移动。
        
        Args:
            event: ChassisTeleopEvent对象，包含遥控指令的线性速度和角速度
        '''
        if not self.is_initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            # 转换遥控指令为实际速度（遥控指令通常是-1.0到1.0的归一化值）
            max_linear = self.stateStore.get(KEY_CHASSIS_MAX_LINEAR_SPEED, 0.6)
            max_angular = self.stateStore.get(KEY_CHASSIS_MAX_ANGULAR_SPEED, 1.0)
            
            linear_speed = event.linear_x * max_linear
            angular_speed = event.angular_z * max_angular
            
            # 执行移动命令
            self._on_move_event(ChassisMoveEvent(linear_speed, angular_speed))
        except Exception as e:
            logger.error(f"处理遥控事件失败: {e}")
    
    def shutdown(self):
        '''关闭底盘控制模块
        '''
        if not self.is_initialized:
            return
        
        try:
            if self.controller:
                self.controller.shutdown()
            
            # 更新状态
            self.stateStore.set(KEY_CHASSIS_IS_RUNNING, False)
            self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, False)
            
            logger.info("✓ 底盘控制模块已关闭")
            
        except Exception as e:
            logger.error(f"✗ 关闭底盘控制模块失败: {e}")
            import traceback
            traceback.print_exc()
    
    def get_status(self):
        '''获取当前状态
        '''
        if not self.is_initialized or not self.controller:
            return None
        
        try:
            return self.controller.get_chassis_status()
        except Exception as e:
            logger.error(f"获取底盘状态失败: {e}")
            return None
    
    def move(self, linear_speed: float, angular_speed: float = 0.0):
        '''直接控制底盘移动
        '''
        if not self.is_initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return False
        
        try:
            return self.controller.move(linear_speed, angular_speed)
        except Exception as e:
            logger.error(f"直接控制底盘移动失败: {e}")
            return False
    
    def stop(self, braking: bool = True):
        '''直接控制底盘停止
        '''
        if not self.is_initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            self.controller.stop(braking)
        except Exception as e:
            logger.error(f"直接控制底盘停止失败: {e}")
    
    def emergency_stop(self):
        '''直接控制底盘紧急停止
        '''
        if not self.is_initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            self.controller.emergency_stop()
        except Exception as e:
            logger.error(f"直接控制底盘紧急停止失败: {e}")
    
    def resume(self):
        '''直接控制底盘恢复
        '''
        if not self.is_initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return False
        
        try:
            return self.controller.resume()
        except Exception as e:
            logger.error(f"直接控制底盘恢复失败: {e}")
            return False


# 导出主要类和常量
__all__ = [
    # 控制器类
    'AckermannController',      # 阿克曼控制器
    'AckermannConfig',          # 阿克曼配置类
    'AckermannKinematics',      # 阿克曼运动学计算类
    'RobotController',          # 机器人控制器
    'ServoController',          # 舵机控制器
    'ChassisModule',            # 底盘控制模块主类
    
    # 事件类
    'ChassisMoveEvent',         # 底盘移动事件
    'ChassisStopEvent',         # 底盘停止事件
    'ChassisBrakeEvent',        # 底盘制动事件
    'ChassisStatusEvent',       # 底盘状态事件
    'ChassisConfigEvent',       # 底盘配置事件
    'ChassisEmergencyStopEvent',# 底盘紧急停止事件
    'ChassisRecoveryEvent',     # 底盘恢复事件
    'ChassisTeleopEvent',       # 底盘遥控事件
    'ChassisStateChangeEvent',  # 底盘状态变化事件
    'ChassisCommunicationEvent',# 底盘通信状态事件
    'ChassisErrorEvent',        # 底盘错误事件
    'ChassisParameterValidationEvent' # 底盘参数验证事件
    
    # 状态键和常量
    'KEY_CHASSIS_STATE',                # 底盘状态键
    'STATE_CHASSIS_IDLE',               # 空闲状态
    'STATE_CHASSIS_MOVING',             # 移动状态
    'STATE_CHASSIS_TURNING',            # 转向状态
    'STATE_CHASSIS_BRAKING',            # 制动状态
    'STATE_CHASSIS_EMERGENCY_STOP',     # 紧急停止状态
    'ALL_CHASSIS_STATES',               # 所有状态列表
    'KEY_CHASSIS_CURRENT_LINEAR_SPEED', # 当前线速度键
    'KEY_CHASSIS_CURRENT_ANGULAR_SPEED',# 当前角速度键
    'KEY_CHASSIS_TARGET_LINEAR_SPEED',  # 目标线速度键
    'KEY_CHASSIS_TARGET_ANGULAR_SPEED', # 目标角速度键
    'KEY_CHASSIS_WHEELBASE',            # 轴距键
    'KEY_CHASSIS_TRACK_WIDTH',          # 轮距键
    'KEY_CHASSIS_WHEEL_DIAMETER',       # 车轮直径键
    'KEY_CHASSIS_MAX_LINEAR_SPEED',     # 最大线速度键
    'KEY_CHASSIS_MAX_ANGULAR_SPEED',    # 最大角速度键
    'KEY_CHASSIS_MAX_STEERING_ANGLE',   # 最大转向角度键
    'KEY_CHASSIS_LEFT_REAR_MOTOR_ID',   # 左后电机ID键
    'KEY_CHASSIS_RIGHT_REAR_MOTOR_ID',  # 右后电机ID键
    'KEY_CHASSIS_STEERING_SERVO_ID',    # 转向舵机ID键
    'KEY_CHASSIS_SERVO_NEUTRAL',        # 舵机中立位置键
    'KEY_CHASSIS_SERVO_RANGE',          # 舵机脉冲范围键
    'KEY_CHASSIS_ACCELERATION',         # 加速度键
    'KEY_CHASSIS_DECELERATION',         # 减速度键
    'KEY_CHASSIS_STEERING_RATE',        # 转向速率键
    'KEY_CHASSIS_EMERGENCY_STOP_FLAG',  # 紧急停止标志键
    'KEY_CHASSIS_IS_RUNNING',           # 运行标志键
    'KEY_CHASSIS_COMMUNICATION_OK',     # 通信状态标志键
    'KEY_CHASSIS_LAST_SUCCESS_TIME',    # 最后一次成功通信时间键
    'KEY_CHASSIS_ERROR_COUNT',          # 错误计数键
    'KEY_CHASSIS_MAX_ERROR_COUNT',      # 最大错误计数键
    'KEY_CHASSIS_COMMUNICATION_TIMEOUT' # 通信超时时间键
]