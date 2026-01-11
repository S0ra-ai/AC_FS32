'''
:brief 底盘控制模块
:desc 
    提供底盘控制的核心功能和接口，采用事件驱动架构
    支持多种底盘类型（阿克曼、差速、麦轮等）

:author yy
:date 2026/01/05
:version 0.3.0
:history
    0.3.0 - 2026/01/05
        :brief 重构为支持多底盘类型的架构
        :changed 使用工厂模式动态加载底盘控制器
    0.2.0 - 2026/01/05
        :brief 重构为符合SubModule规范的模块
        :changed 继承SubModule基类，统一错误处理
    0.1.1 - 2026/01/05
        :brief 增加通信状态监控和错误处理功能
    0.1.0 - 2026/01/05
        :brief First Commit
'''
from typing import Optional, Dict, Any
import logging
import configparser
from pathlib import Path

from core.init.submod import SubModule
from config import CONFIG_PATH

# 导入基类和工厂
from .base import BaseChassisController, ChassisConfig, ChassisControllerFactory

# 导入底盘事件类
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
    ChassisCommunicationEvent,
    ChassisErrorEvent,
    ChassisParameterValidationEvent,
    MotionEvent,
    MotionCompleteEvent,
    MotionErrorEvent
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
    KEY_CHASSIS_COMMUNICATION_TIMEOUT,
    KEY_CHASSIS_CURRENT_STEERING_ANGLE,
    KEY_CHASSIS_TARGET_STEERING_ANGLE,
    KEY_CHASSIS_TARGET_DURATION,
    KEY_CHASSIS_MOTION_STATUS,
    KEY_CHASSIS_MOTION_ERROR,
    STATE_CHASSIS_MOTION_IDLE,
    STATE_CHASSIS_MOTION_MOVING,
    STATE_CHASSIS_MOTION_COMPLETED,
    STATE_CHASSIS_MOTION_ERROR,
    ALL_CHASSIS_MOTION_STATES,
    DEFAULT_WHEELBASE,
    DEFAULT_TRACK_WIDTH,
    DEFAULT_WHEEL_DIAMETER,
    DEFAULT_MAX_LINEAR_SPEED,
    DEFAULT_MAX_ANGULAR_SPEED
)

# 从ackermann包导入新架构的类
from .ackermann import AckermannChassisController, AckermannConfig
ChassisControllerFactory.register('ackermann', AckermannChassisController)

logger = logging.getLogger(__name__)


class ChassisController(SubModule):
    '''
    :brief 底盘控制模块主类
    :desc 
        负责底盘的运动控制、状态管理和错误处理
        支持多种底盘类型，通过配置文件动态加载对应控制器
    '''
    
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        '''
        :brief 初始化底盘控制模块
        :param eventBus: 事件总线
        :param stateStore: 状态存储
        :param dataBuffer: 数据缓冲区
        :param streamChannel: 流通道
        '''
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "ChassisController"
        
        # 底盘控制器实例（动态加载）
        self.controller: Optional[BaseChassisController] = None
        self.chassis_type: str = "ackermann"  # 默认类型
        self.config_file = CONFIG_PATH / "controller_chassis.ini"
        
    def initialize(self, **kwargs) -> None:
        '''
        :brief 初始化模块
        :param kwargs: 可选配置参数
        '''
        try:
            # 加载配置
            config_dict = self._load_config()
            
            # 覆盖配置（如果提供）
            if kwargs:
                config_dict.update(kwargs)
            
            # 获取底盘类型
            self.chassis_type = config_dict.get('chassis_type', 'ackermann')
            logger.info(f"底盘类型: {self.chassis_type}")
            
            # 创建对应的配置对象
            if self.chassis_type == 'ackermann':
                chassis_config = AckermannConfig.from_dict(config_dict)
            else:
                # 其他底盘类型使用基础配置
                chassis_config = ChassisConfig.from_dict(config_dict)
            
            # 使用工厂创建底盘控制器
            try:
                self.controller = ChassisControllerFactory.create(self.chassis_type, chassis_config)
                self.controller.initialize()
            except ValueError as e:
                logger.error(f"创建底盘控制器失败: {e}")
                raise
            
            # 保存配置参数到状态存储（用于运行时查询）
            for key, value in config_dict.items():
                self.stateStore.set(key, value)
            
            # 设置初始状态
            self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
            self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, False)
            
            # 订阅事件
            self.subscribe_events()
            
            # 更新运行状态
            self._initialized = True
            self.stateStore.set(KEY_CHASSIS_IS_RUNNING, True)
            
            logger.info(f"✓ 底盘控制模块初始化完成 (类型: {self.chassis_type})")
            
            # 发布初始化完成事件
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
        :brief 关闭模块
        '''
        if not self._initialized:
            return
        
        try:
            # 取消订阅事件
            self.unsubscribe_events()
            
            # 关闭控制器
            if self.controller:
                self.controller.shutdown()
                self.controller = None
            
            # 更新状态
            self.stateStore.set(KEY_CHASSIS_IS_RUNNING, False)
            self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
            
            self._initialized = False
            logger.info("✓ 底盘控制模块已关闭")
            
        except Exception as e:
            self.handle_error(e, fatal=False)
    
    def restart(self, **kwargs) -> None:
        '''
        :brief 重启模块
        :param kwargs: 可选配置参数
        '''
        logger.info("正在重启底盘控制模块...")
        self.shutdown()
        self.initialize(**kwargs)
    
    def subscribe_events(self) -> None:
        '''
        :brief 订阅事件
        '''
        self.eventBus.subscribe(ChassisMoveEvent, self._on_move_event)
        self.eventBus.subscribe(ChassisStopEvent, self._on_stop_event)
        self.eventBus.subscribe(ChassisEmergencyStopEvent, self._on_emergency_stop_event)
        self.eventBus.subscribe(ChassisRecoveryEvent, self._on_recovery_event)
        self.eventBus.subscribe(ChassisConfigEvent, self._on_config_event)
        self.eventBus.subscribe(ChassisTeleopEvent, self._on_teleop_event)
    
    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件
        '''
        self.eventBus.unsubscribe(ChassisMoveEvent, self._on_move_event)
        self.eventBus.unsubscribe(ChassisStopEvent, self._on_stop_event)
        self.eventBus.unsubscribe(ChassisEmergencyStopEvent, self._on_emergency_stop_event)
        self.eventBus.unsubscribe(ChassisRecoveryEvent, self._on_recovery_event)
        self.eventBus.unsubscribe(ChassisConfigEvent, self._on_config_event)
        self.eventBus.unsubscribe(ChassisTeleopEvent, self._on_teleop_event)
    
    def _load_config(self) -> Dict[str, Any]:
        '''
        :brief 从配置文件加载配置
        :return 配置字典
        '''
        config = {}
        
        if self.config_file.exists():
            try:
                parser = configparser.ConfigParser()
                parser.read(self.config_file, encoding='utf-8')
                
                if 'chassis' in parser:
                    chassis_section = parser['chassis']
                    
                    # 加载底盘类型
                    config['chassis_type'] = chassis_section.get('chassis_type', 'ackermann')
                    
                    # 加载物理参数
                    config[KEY_CHASSIS_WHEELBASE] = chassis_section.getfloat('wheelbase', DEFAULT_WHEELBASE)
                    config[KEY_CHASSIS_TRACK_WIDTH] = chassis_section.getfloat('track_width', DEFAULT_TRACK_WIDTH)
                    config[KEY_CHASSIS_WHEEL_DIAMETER] = chassis_section.getfloat('wheel_diameter', DEFAULT_WHEEL_DIAMETER)
                    
                    # 加载速度限制
                    config[KEY_CHASSIS_MAX_LINEAR_SPEED] = chassis_section.getfloat('max_linear_speed', DEFAULT_MAX_LINEAR_SPEED)
                    config[KEY_CHASSIS_MAX_ANGULAR_SPEED] = chassis_section.getfloat('max_angular_speed', DEFAULT_MAX_ANGULAR_SPEED)
                    config[KEY_CHASSIS_MAX_STEERING_ANGLE] = chassis_section.getfloat('max_steering_angle', 29.0)
                    
                    # 加载硬件ID
                    config[KEY_CHASSIS_LEFT_REAR_MOTOR_ID] = chassis_section.getint('left_rear_motor_id', 3)
                    config[KEY_CHASSIS_RIGHT_REAR_MOTOR_ID] = chassis_section.getint('right_rear_motor_id', 4)
                    config[KEY_CHASSIS_STEERING_SERVO_ID] = chassis_section.getint('steering_servo_id', 1)
                    
                    # 加载舵机参数
                    config[KEY_CHASSIS_SERVO_NEUTRAL] = chassis_section.getint('servo_neutral', 1500)
                    config[KEY_CHASSIS_SERVO_RANGE] = chassis_section.getint('servo_range', 1000)
                    
                    # 加载运动参数
                    config[KEY_CHASSIS_ACCELERATION] = chassis_section.getfloat('acceleration', 0.5)
                    config[KEY_CHASSIS_DECELERATION] = chassis_section.getfloat('deceleration', 0.8)
                    config[KEY_CHASSIS_STEERING_RATE] = chassis_section.getfloat('steering_rate', 30.0)
                    
                logger.info(f"从配置文件加载底盘配置: {self.config_file}")
            except Exception as e:
                logger.warning(f"加载配置文件失败，使用默认配置: {e}")
        else:
            logger.info("配置文件不存在，使用默认配置")
            # 使用默认配置
            config = {
                KEY_CHASSIS_WHEELBASE: DEFAULT_WHEELBASE,
                KEY_CHASSIS_TRACK_WIDTH: DEFAULT_TRACK_WIDTH,
                KEY_CHASSIS_WHEEL_DIAMETER: DEFAULT_WHEEL_DIAMETER,
                KEY_CHASSIS_MAX_LINEAR_SPEED: DEFAULT_MAX_LINEAR_SPEED,
                KEY_CHASSIS_MAX_ANGULAR_SPEED: DEFAULT_MAX_ANGULAR_SPEED,
                KEY_CHASSIS_MAX_STEERING_ANGLE: 29.0,
                KEY_CHASSIS_LEFT_REAR_MOTOR_ID: 3,
                KEY_CHASSIS_RIGHT_REAR_MOTOR_ID: 4,
                KEY_CHASSIS_STEERING_SERVO_ID: 1,
                KEY_CHASSIS_SERVO_NEUTRAL: 1500,
                KEY_CHASSIS_SERVO_RANGE: 1000,
                KEY_CHASSIS_ACCELERATION: 0.5,
                KEY_CHASSIS_DECELERATION: 0.8,
                KEY_CHASSIS_STEERING_RATE: 30.0
            }
        
        return config
    
    def _init_states(self, config: Dict[str, Any]) -> None:
        '''
        :brief 初始化状态存储
        :param config: 配置字典
        '''
        # 保存配置参数
        for key, value in config.items():
            self.stateStore.set(key, value)
        
        # 设置初始运行状态
        self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
        self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, 0.0)
        self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, False)
        self.stateStore.set(KEY_CHASSIS_IS_RUNNING, False)
    
    def _on_move_event(self, event: ChassisMoveEvent):
        '''
        :brief 处理移动事件
        :param event: 移动事件
        '''
        if not self._initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            # 限制速度在安全范围内
            max_linear = self.stateStore.get(KEY_CHASSIS_MAX_LINEAR_SPEED, DEFAULT_MAX_LINEAR_SPEED)
            max_angular = self.stateStore.get(KEY_CHASSIS_MAX_ANGULAR_SPEED, DEFAULT_MAX_ANGULAR_SPEED)
            
            linear_speed = max(-max_linear, min(max_linear, event.linear_speed))
            angular_speed = max(-max_angular, min(max_angular, event.angular_speed))
            
            # 更新目标速度
            self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, linear_speed)
            self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, angular_speed)
            
            # 执行移动命令
            result = self.controller.move(linear_speed, angular_speed)
            if result:
                logger.info(f"底盘移动: 线速度={linear_speed:.2f}, 角速度={angular_speed:.2f}")
                
                # 更新状态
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
            self.handle_error(e, fatal=False)
    
    def _on_stop_event(self, event: ChassisStopEvent):
        '''
        :brief 处理停止事件
        :param event: 停止事件
        '''
        if not self._initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            # 执行停止命令（根据emergency标志选择方法）
            if event.emergency:
                self.controller.emergency_stop()
            else:
                self.controller.stop()
            logger.info(f"底盘停止: emergency={event.emergency}")
            
            # 更新状态
            self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)
            self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)
            
            new_state = STATE_CHASSIS_EMERGENCY_STOP if event.emergency else STATE_CHASSIS_IDLE
            self.stateStore.set(KEY_CHASSIS_STATE, new_state)
            
            # 发布状态事件
            self.eventBus.publish(ChassisStatusEvent(
                state=new_state,
                linear_speed=0.0,
                angular_speed=0.0
            ))
        except Exception as e:
            self.handle_error(e, fatal=False)
    
    def _on_emergency_stop_event(self, event: ChassisEmergencyStopEvent):
        '''
        :brief 处理紧急停止事件
        :param event: 紧急停止事件
        '''
        if not self._initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            self.controller.emergency_stop()
            logger.warning(f"底盘紧急停止: {event.reason}")
            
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
            self.handle_error(e, fatal=False)
    
    def _on_recovery_event(self, event: ChassisRecoveryEvent):
        '''
        :brief 处理恢复事件
        :param event: 恢复事件
        '''
        if not self._initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            result = self.controller.resume()
            if result:
                logger.info("底盘恢复成功")
                
                # 更新状态
                self.stateStore.set(KEY_CHASSIS_EMERGENCY_STOP_FLAG, False)
                self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
                
                # 发布状态事件
                self.eventBus.publish(ChassisStatusEvent(
                    state=STATE_CHASSIS_IDLE,
                    linear_speed=0.0,
                    angular_speed=0.0
                ))
            else:
                logger.warning("底盘恢复失败")
        except Exception as e:
            self.handle_error(e, fatal=False)
    
    def _on_config_event(self, event: ChassisConfigEvent):
        '''
        :brief 处理配置事件
        :param event: 配置事件
        '''
        if not self._initialized:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            # 更新配置参数
            if event.config:
                for key, value in event.config.items():
                    self.stateStore.set(key, value)
                
                logger.info(f"底盘配置已更新: {list(event.config.keys())}")
            else:
                logger.warning("配置事件中没有配置数据")
        except Exception as e:
            self.handle_error(e, fatal=False)
    
    def _on_teleop_event(self, event: ChassisTeleopEvent):
        '''
        :brief 处理遥控事件
        :param event: 遥控事件
        '''
        if not self._initialized or not self.controller:
            logger.error("底盘控制器未初始化")
            return
        
        try:
            # 转换归一化值为实际速度
            max_linear = self.stateStore.get(KEY_CHASSIS_MAX_LINEAR_SPEED, DEFAULT_MAX_LINEAR_SPEED)
            max_angular = self.stateStore.get(KEY_CHASSIS_MAX_ANGULAR_SPEED, DEFAULT_MAX_ANGULAR_SPEED)
            
            linear_speed = event.linear_x * max_linear
            angular_speed = event.angular_z * max_angular
            
            # 发布移动事件
            self.eventBus.publish(ChassisMoveEvent(linear_speed=linear_speed, angular_speed=angular_speed))
        except Exception as e:
            self.handle_error(e, fatal=False)
    
    def get_status(self) -> Optional[Dict[str, Any]]:
        '''
        :brief 获取当前状态
        :return 状态字典或None
        '''
        if not self._initialized or not self.controller:
            return None
        
        try:
            return self.controller.get_chassis_status()
        except Exception as e:
            self.handle_error(e, fatal=False)
            return None


# 导出主要类和常量
__all__ = [
    # 基类和工厂
    'BaseChassisController',
    'ChassisConfig',
    'ChassisControllerFactory',
    
    # Ackermann控制器
    'AckermannChassisController',
    'AckermannConfig',
    
    # 主控制器
    'ChassisController',
    
    # 事件类
    'ChassisMoveEvent',
    'ChassisStopEvent',
    'ChassisBrakeEvent',
    'ChassisStatusEvent',
    'ChassisConfigEvent',
    'ChassisEmergencyStopEvent',
    'ChassisRecoveryEvent',
    'ChassisTeleopEvent',
    'ChassisStateChangeEvent',
    'ChassisCommunicationEvent',
    'ChassisErrorEvent',
    'ChassisParameterValidationEvent',
    
    # 状态键和常量
    'KEY_CHASSIS_STATE',
    'STATE_CHASSIS_IDLE',
    'STATE_CHASSIS_MOVING',
    'STATE_CHASSIS_TURNING',
    'STATE_CHASSIS_EMERGENCY_STOP',
    'ALL_CHASSIS_STATES',
    
    # 默认值常量
    'DEFAULT_WHEELBASE',
    'DEFAULT_TRACK_WIDTH',
    'DEFAULT_WHEEL_DIAMETER',
    'DEFAULT_MAX_LINEAR_SPEED',
    'DEFAULT_MAX_ANGULAR_SPEED',
]