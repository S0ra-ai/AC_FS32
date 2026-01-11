<<<<<<< HEAD
#!/usr/bin/env python3
# coding=utf-8

'''
:brief 阿克曼底盘控制器
:desc 实现阿克曼转向底盘的控制逻辑，集成sdk.py硬件控制功能，支持事件驱动的运动控制
:author yy
:date 2026/01/09
:version 0.3.0
:history
    0.3.0 - 2026/01/09
        :brief 增加事件驱动的运动控制支持
        :details 实现了MotionEvent事件处理，支持通过事件触发小车运动，
                集成状态监测和错误报告功能，优化参数验证逻辑
    0.3.0 - 2026/01/07
        :brief 优化硬件控制实现
        :details 使用所有四个电机（前后轮）控制，集成配置化电机ID管理，
                优化舵机控制参数，使用默认串口配置
    0.2.0 - 2026/01/06
        :brief 添加硬件控制实现，集成sdk.py功能
        :details 实现了初始化、移动、停止、紧急停止、恢复等硬件控制功能
    0.1.0 - 2026/01/05
        :brief First Commit
=======
'''
:brief 阿克曼底盘控制器
:desc 实现阿克曼转向底盘的控制逻辑

:author yy
:date 2026/01/05
:version 0.1.0
>>>>>>> develop
'''
import logging
<<<<<<< HEAD
import math
=======
>>>>>>> develop
from typing import Dict, Any, Optional
from core import EventBus
from ..base import BaseChassisController
from .config import AckermannConfig
from .kinematics import AckermannKinematics
<<<<<<< HEAD
from .status_monitor import ChassisStatusMonitor
from ..sdk import Board  
from ..events import MotionEvent, MotionCompleteEvent, MotionErrorEvent   

logger = logging.getLogger(__name__)

# ---------------- 错误类别约定 ----------------
FATAL_ERRORS = (
    "NO_RESPONSE",
    "OUT_OF_RANGE",
    "INVALID_VALUE",
    "COMMUNICATION_FAIL",
)

NORMAL_ERRORS = (
    "READ_VOLTAGE_FAIL",
    "READ_TEMPERATURE_FAIL",
    "READ_CURRENT_FAIL",
)


class AckermannChassisController(BaseChassisController):
    """  
    阿克曼底盘控制器
    """

    def __init__(self, config: AckermannConfig, event_bus: EventBus = None):
        super().__init__(config)
        self.config = config
=======

logger = logging.getLogger(__name__)


class AckermannChassisController(BaseChassisController):
    '''
    :brief 阿克曼底盘控制器
    :desc 继承基类，实现阿克曼转向底盘的控制接口
    '''
    
    def __init__(self, config: AckermannConfig):
        '''
        :brief 初始化控制器
        :param config: 阿克曼配置对象
        '''
        super().__init__(config)
        self.config: AckermannConfig = config
>>>>>>> develop
        self.kinematics = AckermannKinematics(config)
        self.current_linear_speed = 0.0
        self.current_angular_speed = 0.0
        self.steering_angle = 0.0
<<<<<<< HEAD
        self.board = None
        self.monitor = None
        self.event_bus = event_bus
        
        # 订阅运动事件
        if self.event_bus:
            self.event_bus.subscribe(MotionEvent, self._handle_motion_event)
=======
>>>>>>> develop
    
    def initialize(self) -> bool:
        '''
        :brief 初始化底盘控制器
        :return 初始化是否成功
        '''
        try:
<<<<<<< HEAD
            # 初始化硬件连接
            # 使用sdk.py的默认串口配置
            logger.info("正在初始化硬件，使用默认串口配置")
            self.board = Board()
            self.board.enable_reception()
            
            # 初始化状态监测器
            self.monitor = ChassisStatusMonitor(self.board, controller_ref=self)
            
            # 初始化成功
            self._initialized = True
            logger.info("阿克曼底盘控制器初始化成功")
            return True
            
        except ValueError as e:
            # 致命错误：参数值超出限制范围
            logger.error(f"阿克曼底盘控制器初始化失败（致命错误）: {e}")
            return False
        except TypeError as e:
            # 致命错误：参数类型错误，无法接受数据
            logger.error(f"阿克曼底盘控制器初始化失败（致命错误）: {e}")
            return False
        except Exception as e:
            # 普通错误：其他执行错误
            logger.error(f"阿克曼底盘控制器初始化失败: {e}")
            return False

    def _report_error(self, err_type: str, message: str, exc: Exception | None = None):
        """
        :brief 控制器错误统一处理
        """

        is_fatal = err_type in FATAL_ERRORS

        if is_fatal:
            logger.error(f"[FATAL] {err_type} - {message}")
        else:
            logger.warning(f"[ERROR] {err_type} - {message}")

        if exc:
            logger.exception(exc)

        # -------- 框架方法适配 --------
        try:
            self.handle_error(Exception(message), fatal=is_fatal)
        except Exception:
            pass

        # -------- 致命错误安全停车 --------
        if is_fatal:
            try:
                self.stop()
            except Exception:
                pass

    def stop(self) -> bool:
        """停车"""
        if not self._initialized or not self.board:
            logger.error("控制器未初始化或硬件未连接")
            return False
=======
            # TODO: 在此处添加实际硬件初始化代码
            # 例如: 连接串口、初始化电机驱动、舵机控制器等
>>>>>>> develop
            
        try:
            self.board.set_motor_speed([
                [self.config.left_front_motor_id,  0.0],
                [self.config.right_front_motor_id, 0.0],
                [self.config.left_rear_motor_id,   0.0],
                [self.config.right_rear_motor_id,  0.0],
            ])

            self.board.pwm_servo_set_position(
                0.2,
                [[self.config.steering_servo_id, self.config.servo_neutral]]
            )

            self.current_linear_speed = 0.0
            self.current_angular_speed = 0.0
            self.steering_angle = 0.0
            
            logger.info("车辆已停止")
            return True
            
        except Exception as e:
            logger.error(f"停止命令失败: {e}")
            return False

    def move(self, linear_speed: float, angular_speed: float) -> bool:
        '''
        :brief 控制底盘移动
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return 命令是否成功执行
        '''
        if not self._initialized:
            logger.error("控制器未初始化")
            return False
        
        if not self.board:
            logger.error("硬件未连接")
            return False
        
        try:
            # 验证并限制速度
            linear_speed, angular_speed = self.validate_speed(linear_speed, angular_speed)
            
            # 计算转向角和轮速
            steering_angle = self.kinematics.calculate_steering_angle(
                linear_speed, angular_speed
            )
            
            # 如果无法计算转向角，使用0度（直行）
            if steering_angle is None:
                steering_angle = 0.0
            
<<<<<<< HEAD
            # 计算轮速
=======
>>>>>>> develop
            wheel_speeds = self.kinematics.calculate_wheel_speeds(
                linear_speed, angular_speed
            )
            
            # 计算舵机脉冲宽度
            servo_pulse = self.kinematics.calculate_servo_pulse(steering_angle)
            if servo_pulse is None:
                self._report_error("NO_RESPONSE", "舵机脉宽计算失败")
                return False
            
            # 控制舵机位置
            self.board.pwm_servo_set_position(
                0.2,
                [[self.config.steering_servo_id, servo_pulse]],
            )

            # 控制电机速度
            # 对于阿克曼底盘，通常是后轮驱动，前轮转向
            # 所以前轮速度应该与对应侧的后轮速度相同
            left_rear_speed = wheel_speeds.get(self.config.left_rear_motor_id, 0.0)
            right_rear_speed = wheel_speeds.get(self.config.right_rear_motor_id, 0.0)
            
            motor_cmd = [
                [self.config.left_front_motor_id, left_rear_speed],
                [self.config.right_front_motor_id, right_rear_speed],
                [self.config.left_rear_motor_id, left_rear_speed],
                [self.config.right_rear_motor_id, right_rear_speed]
            ]
            self.board.set_motor_speed(motor_cmd)

            # 更新当前状态
            self.current_linear_speed = linear_speed
            self.current_angular_speed = angular_speed
            self.steering_angle = steering_angle
            
            logger.debug(f"移动: 线速度={linear_speed:.2f}, 角速度={angular_speed:.2f}, "
                        f"转向角={self.steering_angle:.2f}°")
            return True
            
        except Exception as e:
            logger.error(f"移动命令失败: {e}")
            return False
<<<<<<< HEAD

    def drive(self, linear_speed: float, angular_speed: float) -> bool:
        """
        :brief 单次运动指令（含致命错误判断）
        """
        return self.move(linear_speed, angular_speed)

    def drive_with_monitor(self, linear_speed: float, angular_speed: float,
                           duration: float, interval: float = 0.3):
        """
        :brief 前-中-后三阶段状态监测
        """
        if not self._initialized or not self.monitor:
            logger.error("控制器未初始化或监测器未就绪")
            return False

        logger.info("=== 运动前状态读取 ===")
        self.monitor.read_once()

        ok = self.drive(linear_speed, angular_speed)
        if not ok:
            return False

        logger.info("=== 运动中实时监测 ===")
        self.monitor.monitor_during_motion(duration=duration, interval=interval)

        logger.info("=== 运动后状态读取 ===")
        self.stop()
        self.monitor.read_once()

        return True

    def emergency_stop(self) -> bool:
        '''
        :brief 紧急停止
        :return 命令是否成功执行
        '''
        return self.stop()

=======
    
    def stop(self) -> bool:
        '''
        :brief 停止底盘
        :return 命令是否成功执行
        '''
        if not self._initialized:
            logger.error("控制器未初始化")
            return False
        
        try:
            # TODO: 在此处添加停止硬件的代码
            # 例如: 停止电机、舵机回中等
            
            self.current_linear_speed = 0.0
            self.current_angular_speed = 0.0
            self.steering_angle = 0.0
            
            logger.info("底盘已停止")
            return True
            
        except Exception as e:
            logger.error(f"停止命令失败: {e}")
            return False
    
    def emergency_stop(self) -> bool:
        '''
        :brief 紧急停止
        :return 命令是否成功执行
        '''
        if not self._initialized:
            logger.error("控制器未初始化")
            return False
        
        try:
            # TODO: 紧急停止硬件
            # 例如: 立即切断电机电源
            
            self.current_linear_speed = 0.0
            self.current_angular_speed = 0.0
            self.steering_angle = 0.0
            
            logger.warning("紧急停止！")
            return True
            
        except Exception as e:
            logger.error(f"紧急停止失败: {e}")
            return False
    
>>>>>>> develop
    def resume(self) -> bool:
        '''
        :brief 从紧急停止状态恢复
        :return 恢复是否成功
        '''
        if not self._initialized:
            logger.error("控制器未初始化")
            return False
        
        try:
            # 恢复硬件到正常状态
            # 确保电机和舵机处于安全状态
            if self.board:
                self.board.set_motor_speed([
                    [self.config.left_front_motor_id,  0.0],
                    [self.config.right_front_motor_id, 0.0],
                    [self.config.left_rear_motor_id,   0.0],
                    [self.config.right_rear_motor_id,  0.0],
                ])

                self.board.pwm_servo_set_position(
                    0.2,
                    [[self.config.steering_servo_id, self.config.servo_neutral]]
                )
            
            logger.info("底盘已恢复")
            return True
            
        except Exception as e:
            logger.error(f"恢复失败: {e}")
            return False

    def get_chassis_status(self) -> Optional[Dict[str, Any]]:
        '''
        :brief 获取底盘状态
        :return 状态字典
        '''
        if not self._initialized:
            return None
        
        return {
            'initialized': self._initialized,
            'linear_speed': self.current_linear_speed,
            'angular_speed': self.current_angular_speed,
            'steering_angle': self.steering_angle,
            'chassis_type': 'ackermann'
        }

    def _handle_motion_event(self, event: MotionEvent):
        '''
        :brief 处理运动事件
        :param event: 运动事件对象
        '''
        logger.info(f"接收到运动事件: 转向角度={event.steering_angle}°, 速度={event.speed}m/s, 持续时间={event.duration}s")
        
        try:
            # 验证运动参数
            if not self._validate_motion_params(event.steering_angle, event.speed, event.duration):
                return
            
            # 将转向角度转换为角速度
            # 角速度 = (速度 * tan(转向角度)) / 轴距
            steering_angle_rad = math.radians(event.steering_angle)
            angular_speed = (event.speed * math.tan(steering_angle_rad)) / self.config.wheelbase
            
            # 执行带监测的运动
            success = self.drive_with_monitor(event.speed, angular_speed, event.duration)
            
            # 发布运动完成事件
            if success:
                complete_event = MotionCompleteEvent(
                    success=True,
                    actual_angle=event.steering_angle,
                    actual_duration=event.duration
                )
            else:
                complete_event = MotionCompleteEvent(
                    success=False,
                    actual_angle=event.steering_angle,
                    actual_duration=event.duration
                )
            
            if self.event_bus:
                self.event_bus.publish(complete_event)
                logger.info(f"运动完成事件已发布: {complete_event}")
                
        except ValueError as e:
            # 致命错误：参数值超出限制范围
            self._report_error("OUT_OF_RANGE", f"运动参数错误: {str(e)}", e)
            
            # 发布运动错误事件
            error_event = MotionErrorEvent(
                error_type="OUT_OF_RANGE",
                error_message=f"运动参数错误: {str(e)}",
                fatal=True
            )
            
            if self.event_bus:
                self.event_bus.publish(error_event)
                logger.info(f"运动错误事件已发布: {error_event}")
                
        except TypeError as e:
            # 致命错误：参数类型错误
            self._report_error("INVALID_VALUE", f"运动参数类型错误: {str(e)}", e)
            
            # 发布运动错误事件
            error_event = MotionErrorEvent(
                error_type="INVALID_VALUE",
                error_message=f"运动参数类型错误: {str(e)}",
                fatal=True
            )
            
            if self.event_bus:
                self.event_bus.publish(error_event)
                logger.info(f"运动错误事件已发布: {error_event}")
                
        except Exception as e:
            # 普通错误：其他执行错误
            self._report_error("COMMUNICATION_FAIL", f"处理运动事件失败: {str(e)}", e)
            
            # 发布运动错误事件
            error_event = MotionErrorEvent(
                error_type="COMMUNICATION_FAIL",
                error_message=f"处理运动事件失败: {str(e)}",
                fatal=True
            )
            
            if self.event_bus:
                self.event_bus.publish(error_event)
                logger.info(f"运动错误事件已发布: {error_event}")
    
    def _validate_motion_params(self, steering_angle: float, speed: float, duration: float) -> bool:
        '''
        :brief 验证运动参数的合理性
        :param steering_angle: 转向角度（度）
        :param speed: 速度（m/s）
        :param duration: 持续时间（秒）
        :return: 参数是否有效
        '''
        # 验证转向角度范围
        if abs(steering_angle) > self.config.max_steering_angle:
            error_msg = f"转向角度超出范围: {steering_angle}°，最大允许角度: {self.config.max_steering_angle}°"
            self._report_error("OUT_OF_RANGE", error_msg)
            
            if self.event_bus:
                error_event = MotionErrorEvent(
                    error_type="OUT_OF_RANGE",
                    error_message=error_msg,
                    fatal=True
                )
                self.event_bus.publish(error_event)
            
            return False
        
        # 验证速度范围
        if abs(speed) > self.config.max_linear_speed:
            error_msg = f"速度超出范围: {speed}m/s，最大允许速度: {self.config.max_linear_speed}m/s"
            self._report_error("OUT_OF_RANGE", error_msg)
            
            if self.event_bus:
                error_event = MotionErrorEvent(
                    error_type="OUT_OF_RANGE",
                    error_message=error_msg,
                    fatal=True
                )
                self.event_bus.publish(error_event)
            
            return False
        
        # 验证持续时间
        if duration <= 0:
            error_msg = f"持续时间必须大于0: {duration}s"
            self._report_error("INVALID_VALUE", error_msg)
            
            if self.event_bus:
                error_event = MotionErrorEvent(
                    error_type="INVALID_VALUE",
                    error_message=error_msg,
                    fatal=True
                )
                self.event_bus.publish(error_event)
            
            return False
        
        return True
    
    def shutdown(self) -> bool:
        '''
        :brief 关闭底盘控制器
        :return 关闭是否成功
        '''
        try:
            # 停止电机和舵机
            if self._initialized and self.board:
                self.stop()
            
            # 这里可以添加关闭串口等资源的代码
            # 注意：Board类没有提供close方法，可能需要在sdk.py中添加
            
            self._initialized = False
            self.current_linear_speed = 0.0
            self.current_angular_speed = 0.0
            self.steering_angle = 0.0
            self.board = None
            self.monitor = None
            
            logger.info("阿克曼底盘控制器已关闭")
            return True
            
        except Exception as e:
            logger.error(f"关闭失败: {e}")
            return False

    def get_communication_status(self) -> Dict[str, Any]:
        '''
        :brief 获取通信状态
        :return 通信状态字典
        '''
        if not self._initialized:
            return {
                'connected': False,
                'error': '控制器未初始化'
            }
        
<<<<<<< HEAD
        try:
            # 检查硬件连接状态（致命错误检查）
            if not self.board:
                return {
                    'connected': False,
                    'error': '硬件未连接',
                    'fatal': True
                }
            
            # 尝试获取电池电压来验证通信（普通错误检查）
            battery_voltage = None
            try:
                battery_voltage = self.board.get_battery()
            except Exception as e:
                # 普通错误：无法读取电压
                logger.debug(f"获取电池电压失败（普通错误）: {e}")
            
            # 构建通信状态
            status = {
                'connected': self._initialized and self.board is not None,
                'chassis_type': 'ackermann',
                'battery_voltage': battery_voltage,
                'fatal': False
            }
            
            # 如果无法获取电池电压，可能是通信问题（普通错误）
            if battery_voltage is None:
                status['warning'] = '无法获取电池电压，可能通信异常'
            
            return status
            
        except ValueError as e:
            # 致命错误：参数值超出限制范围
            logger.error(f"获取通信状态失败（致命错误）: {e}")
            return {
                'connected': False,
                'error': str(e),
                'chassis_type': 'ackermann',
                'fatal': True
            }
        except TypeError as e:
            # 致命错误：参数类型错误，无法接受数据
            logger.error(f"获取通信状态失败（致命错误）: {e}")
            return {
                'connected': False,
                'error': str(e),
                'chassis_type': 'ackermann',
                'fatal': True
            }
        except Exception as e:
            # 普通错误：其他执行错误
            logger.error(f"获取通信状态失败: {e}")
            return {
                'connected': False,
                'error': str(e),
                'chassis_type': 'ackermann',
                'fatal': False
            }
=======
        # TODO: 在此处添加实际的通信状态检查
        # 例如: 检查串口连接状态
        
        return {
            'connected': self._initialized,
            'chassis_type': 'ackermann'
        }
>>>>>>> develop
