#!/usr/bin/env python3
# coding=utf-8

'''
:brief 底盘事件处理器
:desc 处理底盘相关事件，包括命令验证、运动控制、状态监测

:author yy
:date 2026/01/9
:version 1.0.0
'''

import time
import logging
import threading
import math
from typing import Dict, Any, Optional
from dataclasses import dataclass

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer

from ..events import (
    MotionEvent,
    MotionCompleteEvent,
    MotionErrorEvent,
    ChassisStopEvent,
    ChassisEmergencyStopEvent,
    ChassisTeleopEvent,
    ChassisMovementStatusEvent,
    ChassisSafetyCheckEvent,
    ChassisStatusEvent,
    ChassisCommunicationEvent,
    ChassisErrorEvent
)
from .controller import AckermannChassisController
from .status_monitor import ChassisStatusMonitor
from .config import AckermannConfig

logger = logging.getLogger(__name__)


class ChassisEventHandler:
    """
    底盘事件处理器
    
    负责：
    1. 接收运动命令事件
    2. 验证命令安全性
    3. 执行运动控制
    4. 实时监测状态
    5. 发布状态更新
    """
    
    def __init__(
        self,
        event_bus: EventBus,
        state_store: StateStore,
        data_buffer: DataBuffer,
        controller: AckermannChassisController
    ):
        """
        初始化事件处理器
        
        :param event_bus: 事件总线
        :param state_store: 状态存储
        :param data_buffer: 数据缓冲
        :param controller: 底盘控制器
        """
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.controller = controller
        
        # 状态监测器
        self.monitor = ChassisStatusMonitor(
            board=controller.board,
            controller_ref=controller
        )
        
        # 运动控制相关
        self.is_moving = False
        self.current_command = None
        self.movement_thread = None
        self.stop_event = threading.Event()
        
        # 配置参数
        self.max_safe_speed = 2.0  # m/s
        self.max_safe_angular_speed = 1.0  # rad/s
        self.min_battery_voltage = 10.0  # V
        self.max_continuous_time = 60.0  # 最大连续运行时间
        
        # 订阅事件
        self._subscribe_events()
        
        logger.info("底盘事件处理器初始化完成")
    
    def _subscribe_events(self):
        """订阅相关事件"""
        # 运动命令事件
        self.event_bus.subscribe(MotionEvent, self._handle_motion_event)
        
        # 遥控事件
        self.event_bus.subscribe(ChassisTeleopEvent, self._handle_teleop_command)
        
        # 停止事件
        self.event_bus.subscribe(ChassisStopEvent, self._handle_stop_command)
        
        # 紧急停止事件
        self.event_bus.subscribe(ChassisEmergencyStopEvent, self._handle_emergency_stop)
        
        logger.debug("已订阅底盘相关事件")
    
    def _handle_motion_event(self, event: MotionEvent):
        """
        处理运动事件
        
        流程：
        1. 安全检查
        2. 发布安全检查结果
        3. 如果安全，执行运动
        4. 实时监测状态
        """
        try:
            logger.info(f"收到运动事件: 转向角度={event.steering_angle}°, 速度={event.speed}m/s, 持续时间={event.duration}s")
            
            # 安全检查
            safety_check = self._check_motion_safety(event)
            
            # 发布安全检查结果
            self.event_bus.publish(safety_check)
            
            if not safety_check.is_safe:
                logger.warning(f"运动命令不安全: {safety_check.safety_reason}")
                
                # 发布运动错误事件
                error_event = MotionErrorEvent(
                    error_type="OUT_OF_RANGE",
                    error_message=safety_check.safety_reason,
                    fatal=True
                )
                self.event_bus.publish(error_event)
                return
            
            # 如果正在运动中，先停止
            if self.is_moving:
                logger.info("已有运动在进行中，先停止")
                self._stop_movement()
                time.sleep(0.2)  # 短暂等待
            
            # 执行运动
            self._execute_motion(event)
            
        except Exception as e:
            logger.error(f"处理运动事件失败: {e}")
            self.event_bus.publish(ChassisErrorEvent(
                error_type="COMMAND_EXECUTION_FAILED",
                error_message=str(e),
                error_details={"command": event.__dict__}
            ))
    
    def _check_motion_safety(self, event: MotionEvent) -> ChassisSafetyCheckEvent:
        """
        检查运动命令的安全性
        
        :param event: 运动事件
        :return: 安全检查结果事件
        """
        # 将转向角度转换为角速度
        steering_angle_rad = math.radians(event.steering_angle)
        angular_speed = (event.speed * math.tan(steering_angle_rad)) / self.controller.config.wheelbase
        
        safety_check = ChassisSafetyCheckEvent(
            command_id=f"cmd_{int(time.time())}",
            linear_speed=event.speed,
            angular_speed=angular_speed,
            is_safe=True,
            safety_reason="命令安全",
            max_safe_speed=self.max_safe_speed
        )
        
        # 检查1: 速度范围
        if abs(event.speed) > self.max_safe_speed:
            safety_check.is_safe = False
            safety_check.safety_reason = f"线速度超出安全范围: {event.speed} > {self.max_safe_speed}"
            safety_check.recommendations["speed"] = min(
                event.speed,
                self.max_safe_speed if event.speed > 0 else -self.max_safe_speed
            )
        
        # 检查2: 角速度范围
        if abs(angular_speed) > self.max_safe_angular_speed:
            safety_check.is_safe = False
            safety_check.safety_reason = f"角速度超出安全范围: {angular_speed} > {self.max_safe_angular_speed}"
        
        # 检查3: 转向角度范围
        if abs(event.steering_angle) > self.controller.config.max_steering_angle:
            safety_check.is_safe = False
            safety_check.safety_reason = f"转向角度超出安全范围: {event.steering_angle}° > {self.controller.config.max_steering_angle}°"
        
        # 检查4: 持续时间
        if event.duration > self.max_continuous_time:
            safety_check.is_safe = False
            safety_check.safety_reason = f"持续时间过长: {event.duration}s > {self.max_continuous_time}s"
            safety_check.recommendations["duration"] = self.max_continuous_time
        
        # 检查5: 持续时间必须大于0
        if event.duration <= 0:
            safety_check.is_safe = False
            safety_check.safety_reason = f"持续时间必须大于0: {event.duration}s"
        
        # 检查6: 电池电压
        try:
            battery_voltage = self.monitor.read_once().get("voltage", 0) / 1000.0  # mV转V
            if battery_voltage > 0 and battery_voltage < self.min_battery_voltage:
                safety_check.is_safe = False
                safety_check.safety_reason = f"电池电压过低: {battery_voltage:.1f}V < {self.min_battery_voltage}V"
        except Exception:
            logger.warning("无法获取电池电压，跳过电池检查")
        
        # 检查7: 当前是否在紧急停止状态
        emergency_stop = self.state_store.get("chassis.emergency_stop_flag", False)
        if emergency_stop:
            safety_check.is_safe = False
            safety_check.safety_reason = "底盘处于紧急停止状态"
        
        logger.debug(f"安全检查结果: {safety_check.is_safe} - {safety_check.safety_reason}")
        return safety_check
    
    def _execute_motion(self, event: MotionEvent):
        """
        执行运动事件
        
        :param event: 运动事件
        """
        # 更新状态
        self.is_moving = True
        self.current_command = event
        self.stop_event.clear()
        
        # 启动运动线程
        self.movement_thread = threading.Thread(
            target=self._motion_worker,
            args=(event,),
            name="ChassisMotionWorker",
            daemon=True
        )
        self.movement_thread.start()
        
        logger.info(f"开始执行运动: {event}")
    
    def _motion_worker(self, event: MotionEvent):
        """
        运动工作线程
        
        :param event: 运动事件
        """
        try:
            start_time = time.time()
            
            # 1. 发布运动开始状态
            self.event_bus.publish(ChassisStatusEvent(
                state="MOVING",
                linear_speed=event.speed,
                angular_speed=0.0,  # 角速度将由控制器计算
                communication_ok=True
            ))
            
            # 2. 计算角速度
            steering_angle_rad = math.radians(event.steering_angle)
            angular_speed = (event.speed * math.tan(steering_angle_rad)) / self.controller.config.wheelbase
            
            # 3. 发送运动指令给控制器
            success = self.controller.drive_with_monitor(event.speed, angular_speed, event.duration)
            
            # 4. 发布运动完成事件
            complete_event = MotionCompleteEvent(
                success=success,
                actual_angle=event.steering_angle,
                actual_duration=event.duration
            )
            self.event_bus.publish(complete_event)
            
            # 4. 发布运动结束状态
            elapsed = time.time() - start_time
            self.event_bus.publish(ChassisStatusEvent(
                state="IDLE",
                linear_speed=0.0,
                angular_speed=0.0,
                communication_ok=True
            ))
            
            logger.info(f"运动完成，持续时间: {elapsed:.2f}s")
            
        except Exception as e:
            logger.error(f"运动工作线程异常: {e}")
            
            # 发布运动错误事件
            error_event = MotionErrorEvent(
                error_type="COMMUNICATION_FAIL",
                error_message=str(e),
                fatal=True
            )
            self.event_bus.publish(error_event)
            
            self.event_bus.publish(ChassisErrorEvent(
                error_type="MOVEMENT_WORKER_FAILED",
                error_message=str(e)
            ))
        finally:
            self.is_moving = False
            self.current_command = None
    
    def _handle_teleop_command(self, event: ChassisTeleopEvent):
        """
        处理遥控命令事件
        
        :param event: 遥控事件
        """
        try:
            # 将遥控器的-1~1范围映射到实际速度
            linear_speed = event.linear_x * self.max_safe_speed
            angular_speed = event.angular_z * self.max_safe_angular_speed
            
            # 安全检查
            safety_check = ChassisSafetyCheckEvent(
                linear_speed=linear_speed,
                angular_speed=angular_speed,
                is_safe=True
            )
            
            if abs(linear_speed) > self.max_safe_speed:
                safety_check.is_safe = False
                safety_check.safety_reason = "遥控速度超出范围"
            
            if safety_check.is_safe:
                # 直接控制
                self.controller.move(linear_speed, angular_speed)
            else:
                logger.warning(f"遥控命令不安全: {safety_check.safety_reason}")
                
        except Exception as e:
            logger.error(f"处理遥控命令失败: {e}")
    
    def _handle_stop_command(self, event: ChassisStopEvent):
        """
        处理停止命令事件
        
        :param event: 停止事件
        """
        logger.info(f"收到停止命令，紧急模式: {event.emergency}")
        self._stop_movement()
    
    def _handle_emergency_stop(self, event: ChassisEmergencyStopEvent):
        """
        处理紧急停止事件
        
        :param event: 紧急停止事件
        """
        logger.warning(f"紧急停止: {event.reason}")
        
        # 立即停止
        self._stop_movement(emergency=True)
        
        # 更新状态
        self.state_store.set("chassis.emergency_stop_flag", True)
        
        # 发布状态
        self.event_bus.publish(ChassisStatusEvent(
            state="EMERGENCY_STOP",
            communication_ok=False,
            error_count=self.state_store.get("chassis.error_count", 0) + 1
        ))
    
    def _stop_movement(self, emergency: bool = False):
        """
        停止运动
        
        :param emergency: 是否紧急停止
        """
        # 发送停止信号
        self.stop_event.set()
        
        # 停止控制器
        self.controller.stop()
        
        # 等待运动线程结束
        if self.movement_thread and self.movement_thread.is_alive():
            self.movement_thread.join(timeout=1.0)
        
        self.is_moving = False
        self.current_command = None
        
        logger.info("运动已停止")
    
    def shutdown(self):
        """关闭事件处理器"""
        logger.info("关闭底盘事件处理器...")
        
        # 停止所有运动
        self._stop_movement()
        
        # 取消订阅事件
        self.event_bus.unsubscribe(MotionEvent, self._handle_motion_event)
        self.event_bus.unsubscribe(ChassisTeleopEvent, self._handle_teleop_command)
        self.event_bus.unsubscribe(ChassisStopEvent, self._handle_stop_command)
        self.event_bus.unsubscribe(ChassisEmergencyStopEvent, self._handle_emergency_stop)
        
        logger.info("底盘事件处理器已关闭")