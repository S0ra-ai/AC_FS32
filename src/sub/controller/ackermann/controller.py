'''
:brief 阿克曼底盘控制器
:desc 实现阿克曼转向底盘的控制逻辑

:author yy
:date 2026/01/06
:version 0.2.0
:history
    0.2.0 - 2026/01/06
        :brief 添加硬件控制实现，集成sdk.py功能
        :details 实现了初始化、移动、停止、紧急停止、恢复等硬件控制功能
    0.1.0 - 2026/01/05
        :brief First Commit
'''
import logging
from typing import Dict, Any, Optional
from ..base import BaseChassisController
from ..sdk import Board
from .config import AckermannConfig
from .kinematics import AckermannKinematics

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
        self.kinematics = AckermannKinematics(config)
        self.current_linear_speed = 0.0
        self.current_angular_speed = 0.0
        self.steering_angle = 0.0
        self.board = None
    
    def initialize(self) -> bool:
        '''
        :brief 初始化底盘控制器
        :return 初始化是否成功
        '''
        try:
            # 初始化硬件连接
            # 使用配置中的串口参数或默认值
            serial_port = getattr(self.config, 'serial_port', 'COM3')
            baud_rate = getattr(self.config, 'baud_rate', 1000000)
            
            logger.info(f"正在初始化硬件，串口: {serial_port}, 波特率: {baud_rate}")
            self.board = Board(device=serial_port, baudrate=baud_rate)
            self.board.enable_reception()
            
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
        
        try:
            # 验证并限制速度
            linear_speed, angular_speed = self.validate_speed(linear_speed, angular_speed)
            
            # 检查参数有效性（致命错误检查）
            if linear_speed is None or angular_speed is None:
                logger.error("速度参数无效，无法执行移动命令")
                return False
            
            # 计算转向角和轮速
            steering_angle = self.kinematics.calculate_steering_angle(
                linear_speed, angular_speed
            )
            
            # 如果无法计算转向角，使用0度（直行）
            if steering_angle is None:
                steering_angle = 0.0
            
            # 计算轮速
            wheel_speeds = self.kinematics.calculate_wheel_speeds(
                linear_speed, angular_speed
            )
            
            # 如果无法计算轮速，使用默认值
            if wheel_speeds is None:
                left_speed = linear_speed
                right_speed = linear_speed
            else:
                left_speed = wheel_speeds.get(self.config.left_rear_motor_id, 0.0)
                right_speed = wheel_speeds.get(self.config.right_rear_motor_id, 0.0)
            
            # 检查轮速计算结果（致命错误检查）
            if left_speed is None or right_speed is None:
                logger.error("轮速计算结果无效，无法执行移动命令")
                return False
            
            # 转换为sdk.py期望的格式并控制硬件
            # 控制电机速度
            motor_speeds = [
                [self.config.left_rear_motor_id, left_speed],
                [self.config.right_rear_motor_id, right_speed]
            ]
            self.board.set_motor_speed(motor_speeds)
            
            # 计算舵机脉冲宽度并控制转向
            servo_pulse = self.kinematics.calculate_servo_pulse(steering_angle)
            if servo_pulse is not None:
                self.board.pwm_servo_set_position(0.1, [[self.config.steering_servo_id, servo_pulse]])
            
            # 更新当前状态
            self.current_linear_speed = linear_speed
            self.current_angular_speed = angular_speed
            self.steering_angle = steering_angle
            
            logger.debug(f"移动: 线速度={linear_speed:.2f}, 角速度={angular_speed:.2f}, "
                        f"转向角={self.steering_angle:.2f}°")
            return True
            
        except ValueError as e:
            # 致命错误：参数值超出限制范围
            logger.error(f"移动命令失败（致命错误）: {e}")
            return False
        except TypeError as e:
            # 致命错误：参数类型错误，无法接受数据
            logger.error(f"移动命令失败（致命错误）: {e}")
            return False
        except Exception as e:
            # 普通错误：其他执行错误
            logger.error(f"移动命令失败: {e}")
            return False
    
    def stop(self) -> bool:
        '''
        :brief 停止底盘
        :return 命令是否成功执行
        '''
        if not self._initialized:
            logger.error("控制器未初始化")
            return False
        
        try:
            # 检查硬件连接状态（致命错误检查）
            if not self.board:
                logger.error("硬件未连接，无法执行停止命令")
                return False
            
            # 停止电机
            motor_speeds = [
                [self.config.left_rear_motor_id, 0.0],
                [self.config.right_rear_motor_id, 0.0]
            ]
            self.board.set_motor_speed(motor_speeds)
            
            # 舵机回中
            neutral_pulse = self.config.servo_neutral
            self.board.pwm_servo_set_position(0.1, [[self.config.steering_servo_id, neutral_pulse]])
            
            self.current_linear_speed = 0.0
            self.current_angular_speed = 0.0
            self.steering_angle = 0.0
            
            logger.info("底盘已停止")
            return True
            
        except ValueError as e:
            # 致命错误：参数值超出限制范围
            logger.error(f"停止命令失败（致命错误）: {e}")
            return False
        except TypeError as e:
            # 致命错误：参数类型错误，无法接受数据
            logger.error(f"停止命令失败（致命错误）: {e}")
            return False
        except Exception as e:
            # 普通错误：其他执行错误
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
            # 检查硬件连接状态（致命错误检查）
            if not self.board:
                logger.error("硬件未连接，无法执行紧急停止命令")
                return False
            
            # 立即停止电机
            motor_speeds = [
                [self.config.left_rear_motor_id, 0.0],
                [self.config.right_rear_motor_id, 0.0]
            ]
            self.board.set_motor_speed(motor_speeds)
            
            # 舵机回中
            neutral_pulse = self.config.servo_neutral
            self.board.pwm_servo_set_position(0.1, [[self.config.steering_servo_id, neutral_pulse]])
            
            self.current_linear_speed = 0.0
            self.current_angular_speed = 0.0
            self.steering_angle = 0.0
            
            logger.warning("紧急停止！")
            return True
            
        except ValueError as e:
            # 致命错误：参数值超出限制范围
            logger.error(f"紧急停止失败（致命错误）: {e}")
            return False
        except TypeError as e:
            # 致命错误：参数类型错误，无法接受数据
            logger.error(f"紧急停止失败（致命错误）: {e}")
            return False
        except Exception as e:
            # 普通错误：其他执行错误
            logger.error(f"紧急停止失败: {e}")
            return False
    
    def resume(self) -> bool:
        '''
        :brief 从紧急停止状态恢复
        :return 恢复是否成功
        '''
        if not self._initialized:
            logger.error("控制器未初始化")
            return False
        
        try:
            # 检查硬件连接状态（致命错误检查）
            if not self.board:
                logger.error("硬件未连接，无法执行恢复命令")
                return False
            
            # 恢复硬件到正常状态
            # 这里可以添加必要的硬件恢复操作
            # 例如: 重新初始化电机驱动、舵机控制器等
            
            # 确保电机和舵机处于安全状态
            motor_speeds = [
                [self.config.left_rear_motor_id, 0.0],
                [self.config.right_rear_motor_id, 0.0]
            ]
            self.board.set_motor_speed(motor_speeds)
            
            # 舵机回中
            neutral_pulse = self.config.servo_neutral
            self.board.pwm_servo_set_position(0.1, [[self.config.steering_servo_id, neutral_pulse]])
            
            logger.info("底盘已恢复")
            return True
            
        except ValueError as e:
            # 致命错误：参数值超出限制范围
            logger.error(f"恢复失败（致命错误）: {e}")
            return False
        except TypeError as e:
            # 致命错误：参数类型错误，无法接受数据
            logger.error(f"恢复失败（致命错误）: {e}")
            return False
        except Exception as e:
            # 普通错误：其他执行错误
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
                'serial_port': getattr(self.config, 'serial_port', 'COM3'),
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
