#!/usr/bin/env python3
# coding=utf-8

'''
:brief 阿克曼底盘主模块
:desc 集成底盘控制、事件处理、状态监测的完整模块

:author yy
:date 2026/01/9
:version 1.0.0
'''

import logging
from typing import Dict, Any
from core import EventBus, StateStore, DataBuffer, StreamChannel
from sub.logger import Logger

from .config import AckermannConfig
from .controller import AckermannChassisController
from .event_handler import ChassisEventHandler
from . import events
from . import states


class AckermannChassis:
    """
    阿克曼底盘主模块
    
    符合 SubModule 规范的完整实现
    """
    
    def __init__(
        self,
        event_bus: EventBus,
        state_store: StateStore,
        data_buffer: DataBuffer,
        channels: Dict[str, StreamChannel]
    ):
        """
        初始化底盘模块
        
        :param event_bus: 事件总线
        :param state_store: 状态存储
        :param data_buffer: 数据缓冲
        :param channels: 流通道字典
        """
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.channels = channels
        
        self.logger = Logger.get_logger("AckermannChassis")
        self.config = None
        self.controller = None
        self.event_handler = None
        
        self.logger.info("阿克曼底盘模块初始化")
    
    def initialize(self, config_dict: Dict[str, Any] = None) -> bool:
        """
        初始化底盘模块
        
        :param config_dict: 配置字典
        :return: 初始化是否成功
        """
        try:
            self.logger.info("正在初始化阿克曼底盘...")
            
            # 1. 加载配置
            if config_dict:
                self.config = AckermannConfig(**config_dict)
            else:
                # 使用默认配置
                self.config = AckermannConfig(
                    wheelbase=0.145,
                    track_width=0.133,
                    wheel_diameter=0.067,
                    max_linear_speed=2.0,
                    max_angular_speed=1.0,
                    max_steering_angle=29.0,
                    steering_servo_id=1,
                    left_front_motor_id=1,
                    right_front_motor_id=2,
                    left_rear_motor_id=3,
                    right_rear_motor_id=4,
                    servo_neutral=1500,
                    servo_range=1000,
                    steering_rate=30.0
                )
            
            # 2. 初始化控制器
            self.controller = AckermannChassisController(self.config, self.event_bus)
            if not self.controller.initialize():
                self.logger.error("底盘控制器初始化失败")
                return False
            
            # 3. 初始化事件处理器
            self.event_handler = ChassisEventHandler(
                event_bus=self.event_bus,
                state_store=self.state_store,
                data_buffer=self.data_buffer,
                controller=self.controller
            )
            
            # 4. 初始化状态
            self._initialize_state_store()
            
            # 5. 保存模块实例到数据缓冲
            self.data_buffer.put("ackermann_chassis.instance", self)
            
            self.logger.info("阿克曼底盘模块初始化成功")
            return True
            
        except Exception as e:
            self.logger.error(f"阿克曼底盘模块初始化失败: {e}")
            return False
    
    def _initialize_state_store(self):
        """初始化状态存储"""
        # 从配置文件加载默认值
        self.state_store.set(states.KEY_CHASSIS_STATE, states.STATE_CHASSIS_IDLE)
        self.state_store.set(states.KEY_CHASSIS_WHEELBASE, self.config.wheelbase)
        self.state_store.set(states.KEY_CHASSIS_TRACK_WIDTH, self.config.track_width)
        self.state_store.set(states.KEY_CHASSIS_WHEEL_DIAMETER, self.config.wheel_diameter)
        self.state_store.set(states.KEY_CHASSIS_MAX_LINEAR_SPEED, self.config.max_linear_speed)
        self.state_store.set(states.KEY_CHASSIS_MAX_ANGULAR_SPEED, self.config.max_angular_speed)
        self.state_store.set(states.KEY_CHASSIS_MAX_STEERING_ANGLE, self.config.max_steering_angle)
        self.state_store.set(states.KEY_CHASSIS_STEERING_SERVO_ID, self.config.steering_servo_id)
        self.state_store.set(states.KEY_CHASSIS_SERVO_NEUTRAL, self.config.servo_neutral)
        self.state_store.set(states.KEY_CHASSIS_SERVO_RANGE, self.config.servo_range)
        self.state_store.set(states.KEY_CHASSIS_STEERING_RATE, self.config.steering_rate)
        
        # 初始化运行状态
        self.state_store.set(states.KEY_CHASSIS_IS_RUNNING, False)
        self.state_store.set(states.KEY_CHASSIS_EMERGENCY_STOP_FLAG, False)
        self.state_store.set(states.KEY_CHASSIS_COMMUNICATION_OK, True)
        self.state_store.set(states.KEY_CHASSIS_ERROR_COUNT, 0)
    
    def execute_movement(self, steering_angle: float, speed: float, 
                         duration: float = 0.0) -> bool:
        """
        执行运动命令（API接口）
        
        :param steering_angle: 转向角度 (度)
        :param speed: 速度 (m/s)
        :param duration: 持续时间 (s)，0表示持续运行
        :return: 命令是否成功接收
        """
        try:
            # 创建运动命令事件
            from ..events import MotionEvent
            
            move_event = MotionEvent(
                steering_angle=steering_angle,
                speed=speed,
                duration=duration
            )
            
            # 发布事件
            self.event_bus.publish(move_event)
            
            self.logger.info(f"已发送运动命令: {steering_angle}°, {speed}m/s, {duration}s")
            return True
            
        except Exception as e:
            self.logger.error(f"发送运动命令失败: {e}")
            return False
    
    def emergency_stop(self, reason: str = "") -> bool:
        """
        紧急停止（API接口）
        
        :param reason: 停止原因
        :return: 是否成功
        """
        try:
            from .events import ChassisEmergencyStopEvent
            
            stop_event = ChassisEmergencyStopEvent(reason=reason)
            self.event_bus.publish(stop_event)
            
            self.logger.warning(f"已发送紧急停止命令: {reason}")
            return True
            
        except Exception as e:
            self.logger.error(f"发送紧急停止命令失败: {e}")
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取底盘状态（API接口）
        
        :return: 状态字典
        """
        status = {}
        
        try:
            # 获取控制器状态
            if self.controller:
                ctrl_status = self.controller.get_chassis_status()
                if ctrl_status:
                    status.update(ctrl_status)
            
            # 获取监测器状态
            if self.event_handler and self.event_handler.monitor:
                monitor_status = self.event_handler.monitor.read_once()
                status.update({
                    "battery_voltage": monitor_status.get("voltage"),
                    "imu_data": monitor_status.get("imu_data"),
                    "button_data": monitor_status.get("button_data")
                })
            
            # 获取状态存储中的状态
            status["state_store"] = {
                "is_running": self.state_store.get(states.KEY_CHASSIS_IS_RUNNING, False),
                "emergency_stop": self.state_store.get(states.KEY_CHASSIS_EMERGENCY_STOP_FLAG, False),
                "error_count": self.state_store.get(states.KEY_CHASSIS_ERROR_COUNT, 0)
            }
            
        except Exception as e:
            self.logger.error(f"获取状态失败: {e}")
            status["error"] = str(e)
        
        return status
    
    def shutdown(self):
        """关闭底盘模块"""
        self.logger.info("正在关闭阿克曼底盘模块...")
        
        try:
            # 关闭事件处理器
            if self.event_handler:
                self.event_handler.shutdown()
            
            # 关闭控制器
            if self.controller:
                self.controller.shutdown()
            
            # 清理数据缓冲
            self.data_buffer.remove("ackermann_chassis.instance")
            
            self.logger.info("阿克曼底盘模块已关闭")
            
        except Exception as e:
            self.logger.error(f"关闭底盘模块失败: {e}")