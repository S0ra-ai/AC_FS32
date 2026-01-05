'''
:brief 底盘控制器基类
:desc 定义所有底盘控制器必须实现的接口，支持多种底盘类型

:author yy
:date 2026/01/05
:version 0.1.0
:history
    0.1.0 - 2026/01/05
        :brief First Commit
'''
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class ChassisConfig:
    '''
    :brief 底盘配置基类
    :desc 所有底盘类型的通用配置参数
    '''
    wheelbase: float = 0.145           # 轴距 (m)
    track_width: float = 0.133         # 轮距 (m)
    wheel_diameter: float = 0.067      # 车轮直径 (m)
    max_linear_speed: float = 0.6      # 最大线速度 (m/s)
    max_angular_speed: float = 1.0     # 最大角速度 (rad/s)
    acceleration: float = 0.5          # 加速度 (m/s²)
    deceleration: float = 0.8          # 减速度 (m/s²)
    
    # 硬件配置
    left_rear_motor_id: int = 3
    right_rear_motor_id: int = 4
    
    @classmethod
    def from_dict(cls, config_dict: Dict[str, Any]) -> 'ChassisConfig':
        '''
        :brief 从字典创建配置对象
        '''
        return cls(**{k: v for k, v in config_dict.items() if k in cls.__annotations__})


class BaseChassisController(ABC):
    '''
    :brief 底盘控制器抽象基类
    :desc 定义所有底盘控制器必须实现的接口
    '''
    
    def __init__(self, config: ChassisConfig):
        '''
        :brief 初始化底盘控制器
        :param config: 底盘配置对象
        '''
        self.config = config
        self._initialized = False
    
    @abstractmethod
    def initialize(self) -> bool:
        '''
        :brief 初始化底盘控制器
        :return 初始化是否成功
        '''
        pass
    
    @abstractmethod
    def move(self, linear_speed: float, angular_speed: float) -> bool:
        '''
        :brief 控制底盘移动
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return 命令是否成功执行
        '''
        pass
    
    @abstractmethod
    def stop(self) -> bool:
        '''
        :brief 停止底盘
        :return 命令是否成功执行
        '''
        pass
    
    @abstractmethod
    def emergency_stop(self) -> bool:
        '''
        :brief 紧急停止
        :return 命令是否成功执行
        '''
        pass
    
    @abstractmethod
    def resume(self) -> bool:
        '''
        :brief 从紧急停止状态恢复
        :return 恢复是否成功
        '''
        pass
    
    @abstractmethod
    def get_chassis_status(self) -> Optional[Dict[str, Any]]:
        '''
        :brief 获取底盘状态
        :return 状态字典，包含速度、位置等信息
        '''
        pass
    
    @abstractmethod
    def shutdown(self) -> bool:
        '''
        :brief 关闭底盘控制器
        :return 关闭是否成功
        '''
        pass
    
    @abstractmethod
    def get_communication_status(self) -> Dict[str, Any]:
        '''
        :brief 获取通信状态
        :return 通信状态字典
        '''
        pass
    
    def validate_speed(self, linear: float, angular: float) -> Tuple[float, float]:
        '''
        :brief 验证并限制速度在安全范围内
        :param linear: 线速度
        :param angular: 角速度
        :return 限制后的(线速度, 角速度)
        '''
        limited_linear = max(-self.config.max_linear_speed, 
                           min(self.config.max_linear_speed, linear))
        limited_angular = max(-self.config.max_angular_speed, 
                            min(self.config.max_angular_speed, angular))
        return limited_linear, limited_angular
    
    @property
    def is_initialized(self) -> bool:
        '''底盘是否已初始化'''
        return self._initialized


class ChassisControllerFactory:
    '''
    :brief 底盘控制器工厂类
    :desc 根据配置创建对应类型的底盘控制器
    '''
    _controllers = {}
    
    @classmethod
    def register(cls, chassis_type: str, controller_class):
        '''
        :brief 注册底盘控制器类型
        :param chassis_type: 底盘类型名称
        :param controller_class: 控制器类
        '''
        cls._controllers[chassis_type.lower()] = controller_class
    
    @classmethod
    def create(cls, chassis_type: str, config: ChassisConfig) -> BaseChassisController:
        '''
        :brief 创建底盘控制器实例
        :param chassis_type: 底盘类型
        :param config: 配置对象
        :return 底盘控制器实例
        '''
        controller_class = cls._controllers.get(chassis_type.lower())
        if controller_class is None:
            raise ValueError(f"不支持的底盘类型: {chassis_type}。"
                           f"支持的类型: {list(cls._controllers.keys())}")
        return controller_class(config)
    
    @classmethod
    def get_supported_types(cls):
        '''获取支持的底盘类型列表'''
        return list(cls._controllers.keys())
