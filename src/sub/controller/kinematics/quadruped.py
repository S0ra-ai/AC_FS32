'''
:brief 四足机器人运动学策略
:desc
    四足机器人（小狗平台，PLATFORM_DOG）的运动学实现。
    委托 PuppyMotionEngine（封装 puppy_kinematics 闭源库）执行
    实际的步态生成、逆运动学和姿态控制。

    本类作为 KinematicsBase 策略的四足实现，集成：
    - PuppyMotionEngine: 运动控制（步态、姿态、速度）
    - ActionGroupPlayer: 预录动作组回放
    - IMU 自平衡透传

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 完整实现，集成 PuppyMotionEngine 和 ActionGroupPlayer
    0.1.0 - 2026/03/18
        :brief 占位版本
'''
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from .base import KinematicsBase, KinematicsResult
from .puppy_engine import PuppyMotionEngine
from .action_player import ActionGroupPlayer

logger = logging.getLogger(__name__)

# 四足机器人默认参数
DEFAULT_LEG_COUNT = 4
DEFAULT_SERVOS_PER_LEG = 2
DEFAULT_BODY_LENGTH = 0.20       # 躯干长度 (m)
DEFAULT_BODY_WIDTH = 0.15        # 躯干宽度 (m)
DEFAULT_UPPER_LEG_LENGTH = 0.06  # 大腿长度 (m)
DEFAULT_LOWER_LEG_LENGTH = 0.06  # 小腿长度 (m)


class QuadrupedKinematics(KinematicsBase):
    '''
    :brief 四足机器人运动学
    :desc
        适用于四足机器人平台 (PLATFORM_DOG)。
        每条腿 2 个 PWM 舵机（髋关节 + 膝关节），共 8 个舵机。
        另有 2-3 个机械臂舵机（可选）。
        运动完全由 PuppyMotionEngine（封装 puppy_kinematics 库）控制。

    :attention
        - compute() 委托 engine.move()，返回空的 KinematicsResult（引擎直接驱动舵机）
        - 需要调用 init_engine() 注入 motor_driver 后才能使用运动功能
    '''

    def __init__(self, config: dict) -> None:
        # 四足参数
        self.leg_count: int = DEFAULT_LEG_COUNT
        self.servos_per_leg: int = DEFAULT_SERVOS_PER_LEG
        self.body_length: float = DEFAULT_BODY_LENGTH
        self.body_width: float = DEFAULT_BODY_WIDTH
        self.upper_leg_length: float = DEFAULT_UPPER_LEG_LENGTH
        self.lower_leg_length: float = DEFAULT_LOWER_LEG_LENGTH

        # 舵机 ID 映射
        self.servo_map: dict = {}

        # 引擎与动作播放器（延迟初始化，需要 motor_driver）
        self._engine: Optional[PuppyMotionEngine] = None
        self._action_player: Optional[ActionGroupPlayer] = None

        super().__init__(config)
        logger.info(
            f"四足运动学初始化完成 "
            f"(legs={self.leg_count}, servos={self.get_servo_count()})"
        )

    def _load_params(self, config: dict) -> None:
        '''
        :brief 从配置加载四足参数
        :param config: 底盘配置字典
        '''
        geometry = config.get('geometry', {})
        self.body_length = geometry.get('body_length', DEFAULT_BODY_LENGTH)
        self.body_width = geometry.get('body_width', DEFAULT_BODY_WIDTH)
        self.upper_leg_length = geometry.get('upper_leg_length', DEFAULT_UPPER_LEG_LENGTH)
        self.lower_leg_length = geometry.get('lower_leg_length', DEFAULT_LOWER_LEG_LENGTH)

        legs = config.get('legs', {})
        self.leg_count = legs.get('count', DEFAULT_LEG_COUNT)
        self.servos_per_leg = legs.get('servos_per_leg', DEFAULT_SERVOS_PER_LEG)

        self.servo_map = legs.get('servo_map', {
            'right_front': [1, 2],
            'left_front': [3, 4],
            'right_rear': [5, 6],
            'left_rear': [7, 8],
        })

    def init_engine(
        self,
        motor_driver: Any,
        event_bus: Any = None,
    ) -> None:
        '''
        :brief 初始化运动引擎和动作播放器
        :desc
            ChassisController 在获取到 motor_driver 后调用此方法，
            注入硬件依赖并创建 PuppyMotionEngine 和 ActionGroupPlayer。
        :param motor_driver: MotorDriverBase 实例
        :param event_bus: EventBus 实例（用于动作完成事件）
        '''
        def servo_callback(servo_id: int, pulse: int, use_time: int) -> None:
            '''封装 MotorDriver 为 HiwonderPuppy 所需的回调格式'''
            motor_driver.pwm_servo_set_position(
                duration=use_time,
                positions=[[servo_id, pulse]]
            )

        # 创建运动引擎
        self._engine = PuppyMotionEngine(
            servo_callback=servo_callback,
            motor_driver=motor_driver,
            config=self._config,
        )

        # 创建动作组播放器
        action_dir = self._config.get('action_groups_dir')
        self._action_player = ActionGroupPlayer(
            servo_callback=servo_callback,
            puppy_engine=self._engine,
            action_dir=action_dir,
            event_bus=event_bus,
        )

        logger.info("[Quadruped] 运动引擎和动作播放器已初始化")

    def start(self) -> bool:
        '''
        :brief 启动运动引擎
        :return: True 成功
        '''
        if self._engine is None:
            logger.warning("[Quadruped] 引擎未初始化，请先调用 init_engine()")
            return False
        return self._engine.start()

    def shutdown(self) -> None:
        '''
        :brief 关闭运动引擎和动作播放器
        '''
        if self._action_player is not None:
            self._action_player.stop()
        if self._engine is not None:
            self._engine.stop()
        logger.info("[Quadruped] 运动引擎已关闭")

    # ── KinematicsBase 接口实现 ──

    def compute(self, linear_speed: float, angular_speed: float) -> KinematicsResult:
        '''
        :brief 四足运动学：委托 PuppyMotionEngine.move()
        :desc
            puppy_kinematics 库内部完成步态生成和舵机驱动，
            因此返回空的 KinematicsResult（无需外部执行器指令）。
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return: 空的 KinematicsResult
        '''
        if self._engine is not None and self._engine.is_running:
            self._engine.move(linear_speed, 0.0, angular_speed)
        return KinematicsResult()

    def compute_odometry(
        self, motor_speeds: List[float], dt: float
    ) -> Tuple[float, float, float]:
        '''
        :brief 四足里程计（简化实现）
        :desc
            四足平台无编码器反馈，返回零值。
            后续可通过 IMU 融合改进。
        :param motor_speeds: 未使用
        :param dt: 时间步长
        :return: (0, 0, 0) 零增量
        '''
        return (0.0, 0.0, 0.0)

    def get_motor_count(self) -> int:
        '''四足平台无独立驱动电机'''
        return 0

    def get_servo_count(self) -> int:
        '''四足平台舵机数量（默认 8 腿部 + 3 机械臂）'''
        arm_count = len(self._config.get('arm', {}).get('servo_ids', []))
        return self.leg_count * self.servos_per_leg + arm_count

    # ── 四足专有方法 ──

    @property
    def engine(self) -> Optional[PuppyMotionEngine]:
        '''运动引擎实例'''
        return self._engine

    @property
    def action_player(self) -> Optional[ActionGroupPlayer]:
        '''动作组播放器实例'''
        return self._action_player

    def set_stance(self, height: float, pitch: float, roll: float,
                   x_shift: float, run_time: int = 500) -> None:
        '''
        :brief 设置身体姿态
        :param height: 高度 (cm)
        :param pitch: 俯仰角 (度)
        :param roll: 横滚角 (度)
        :param x_shift: 重心偏移
        :param run_time: 过渡时间 (ms)
        '''
        if self._engine is not None:
            self._engine.set_stance(height, pitch, roll, x_shift)

    def set_gait(self, gait_name: str) -> bool:
        '''
        :brief 切换步态
        :param gait_name: 步态名称
        :return: True 成功
        '''
        if self._engine is not None:
            return self._engine.set_gait(gait_name)
        return False

    def execute_action(self, action_name: str, wait: bool = False) -> bool:
        '''
        :brief 执行预录动作组
        :param action_name: 动作名称
        :param wait: 是否等待完成
        :return: True 已启动播放
        '''
        if self._action_player is not None:
            return self._action_player.play(action_name, wait=wait)
        return False

    def stop_action(self) -> None:
        '''停止当前动作组播放'''
        if self._action_player is not None:
            self._action_player.stop()

    def go_home(self, run_time: int = 500) -> None:
        '''回到默认站姿'''
        if self._engine is not None:
            self._engine.go_home(run_time)

    def set_self_balancing(self, enabled: bool) -> None:
        '''开关 IMU 自平衡'''
        if self._engine is not None:
            self._engine.set_self_balancing(enabled)
