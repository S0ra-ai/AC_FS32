'''
:brief 四足机器人运动引擎（HiwonderPuppy 封装）
:desc
    封装闭源 puppy_kinematics 库（HiwonderPuppy），为 AC_FS32 事件驱动
    架构提供统一的四足运动控制接口。支持步态切换、姿态控制、速度控制
    和基于 IMU 的自平衡功能。

    库文件位于 src/lib/puppy_kinematics.so，仅在 Linux/ARM 上可用。
    Windows 平台上自动降级为空操作，所有方法安全返回。

:author AI
:date 2026/03/18
:version 1.0.1
:history
    1.0.1 - 2026/03/23
        :brief 改进 puppy_kinematics 导入失败日志（显示实际异常和搜索路径）
    1.0.0 - 2026/03/18
        :brief 初始版本，封装 HiwonderPuppy 运动引擎
'''
from __future__ import annotations

import logging
import math
import os
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ── 动态加载 puppy_kinematics 库 ───────────────────────────────────────────
_PUPPY_AVAILABLE = False
HiwonderPuppy: Any = None
PWMServoParams: Any = None

try:
    _lib_path = os.path.normpath(
        os.path.join(os.path.dirname(__file__), '..', '..', '..', 'lib')
    )
    if _lib_path not in sys.path:
        sys.path.insert(0, _lib_path)
    from puppy_kinematics import HiwonderPuppy as _HiwonderPuppy
    from puppy_kinematics import PWMServoParams as _PWMServoParams

    HiwonderPuppy = _HiwonderPuppy
    PWMServoParams = _PWMServoParams
    _PUPPY_AVAILABLE = True
    logger.info("[Puppy] puppy_kinematics 库加载成功")
except ImportError as e:
    logger.warning(
        f"[Puppy] puppy_kinematics 库不可用: {e} "
        f"(搜索路径: {_lib_path})，"
        "PuppyMotionEngine 将以空操作模式运行"
    )

# ── 默认参数 ───────────────────────────────────────────────────────────────
DEFAULT_STANCE_HEIGHT = -10.0
DEFAULT_STANCE_X_SHIFT = -0.5
DEFAULT_STANCE_X = 0.0
DEFAULT_STANCE_Y = 0.0
DEFAULT_STANCE_PITCH = 0.0
DEFAULT_STANCE_ROLL = 0.0

DEFAULT_GAIT_NAME = 'fast'
DEFAULT_GAIT_OVERLAP_TIME = 0.1
DEFAULT_GAIT_SWING_TIME = 0.15
DEFAULT_GAIT_CLEARANCE_TIME = 0.0
DEFAULT_GAIT_Z_CLEARANCE = 5.0

DEFAULT_MOVE_STOP_TIME = 500

DEFAULT_BALANCE_UPDATE_RATE = 100       # Hz
DEFAULT_BALANCE_FILTER_K2 = 0.02

DEFAULT_DOF = '8'


class _SecondOrderFilter:
    '''
    :brief 二阶互补滤波器
    :desc
        用于 IMU 传感器融合，将加速度计角度测量和陀螺仪角速度
        通过互补滤波融合为稳定的姿态角估计。
    '''

    def __init__(self, k2: float = DEFAULT_BALANCE_FILTER_K2) -> None:
        '''
        :brief 初始化滤波器
        :param k2: 滤波系数，控制加速度计/陀螺仪融合比例
        '''
        self._k2: float = k2
        self._x1: float = 0.0
        self._y1: float = 0.0
        self._angle: float = 0.0

    def reset(self) -> None:
        ''':brief 重置滤波器状态'''
        self._x1 = 0.0
        self._y1 = 0.0
        self._angle = 0.0

    def update(self, angle_m: float, gyro_m: float, dt: float = 0.01) -> float:
        '''
        :brief 更新滤波器
        :param angle_m: 加速度计测量角度 (度)
        :param gyro_m: 陀螺仪角速度 (度/秒)
        :param dt: 时间步长 (秒)
        :return: 滤波后的角度 (度)
        '''
        k = 1.0 - self._k2
        self._x1 = (angle_m - self._angle) * k * k
        self._y1 = self._y1 + self._x1 * dt
        x2 = self._y1 + 2.0 * k * (angle_m - self._angle) + gyro_m
        self._angle = self._angle + x2 * dt
        return self._angle


class PuppyMotionEngine:
    '''
    :brief 四足运动引擎
    :desc
        封装 HiwonderPuppy 闭源库，提供：
        - 步态切换 (fast/slow/walk/trot/amble/crawl 等)
        - 身体姿态控制 (高度、俯仰、横滚)
        - 速度控制 (前后/左右/偏航)
        - IMU 自平衡 (二阶互补滤波)
        - 预设姿态切换 (stand/lie_down/look_down 等)

        当 puppy_kinematics 库不可用时（如 Windows 开发环境），
        所有方法安全降级为空操作。

    :attention
        - 仅在 Linux/ARM 平台上功能完整
        - 需要先调用 start() 启动引擎
        - IMU 自平衡需要 motor_driver 已启用接收 (enable_reception)
    '''

    def __init__(
        self,
        servo_callback: Callable[[int, int, int], None],
        motor_driver: Any,
        config: Dict[str, Any],
    ) -> None:
        '''
        :brief 初始化运动引擎
        :param servo_callback: 舵机控制回调 (servo_id, pulse, use_time) -> None，
                               通常由 motor_driver.pwm_servo_set_position 包装
        :param motor_driver: MotorDriverBase 实例，用于 IMU 数据读取
        :param config: 配置字典，来自 controller_quadruped.json
        '''
        self._servo_callback = servo_callback
        self._motor_driver = motor_driver
        self._config = config

        # 运行状态
        self._running: bool = False
        self._current_gait: str = ''

        # 当前姿态参数（缓存，用于自平衡叠加）
        self._current_height: float = DEFAULT_STANCE_HEIGHT
        self._current_pitch: float = DEFAULT_STANCE_PITCH
        self._current_roll: float = DEFAULT_STANCE_ROLL
        self._current_x_shift: float = DEFAULT_STANCE_X_SHIFT
        self._current_stance_x: float = DEFAULT_STANCE_X
        self._current_stance_y: float = DEFAULT_STANCE_Y

        # 自平衡相关
        self._balance_enabled: bool = False
        self._balance_thread: Optional[threading.Thread] = None
        self._balance_stop_event = threading.Event()
        self._balance_lock = threading.Lock()
        self._filter_pitch = _SecondOrderFilter()
        self._filter_roll = _SecondOrderFilter()

        # 从配置加载参数
        self._gaits: Dict[str, Dict[str, float]] = {}
        self._stances: Dict[str, Dict[str, float]] = {}
        self._default_gait: str = DEFAULT_GAIT_NAME
        self._default_stance: str = 'stand'
        self._balance_update_rate: int = DEFAULT_BALANCE_UPDATE_RATE
        self._balance_filter_k2: float = DEFAULT_BALANCE_FILTER_K2
        self._load_config(config)

        # 创建 HiwonderPuppy 实例
        self._puppy: Any = None
        if _PUPPY_AVAILABLE:
            try:
                self._puppy = HiwonderPuppy(
                    setServoPulse=self._servo_callback,
                    servoParams=PWMServoParams(),
                    dof=DEFAULT_DOF,
                )
                logger.info("[Puppy] HiwonderPuppy 实例创建成功")
            except Exception as e:
                logger.error(f"[Puppy] HiwonderPuppy 创建失败: {e}")
                self._puppy = None
        else:
            logger.info("[Puppy] 空操作模式（库不可用）")

    # ── 配置加载 ───────────────────────────────────────────────────────────

    def _load_config(self, config: Dict[str, Any]) -> None:
        '''
        :brief 从配置字典加载步态、姿态和自平衡参数
        :param config: 配置字典
        '''
        # 步态配置
        self._gaits = config.get('gaits', {})
        self._default_gait = config.get('default_gait', DEFAULT_GAIT_NAME)

        # 姿态预设
        self._stances = config.get('stances', {})
        self._default_stance = config.get('default_stance', 'stand')

        # 自平衡配置
        balance_cfg = config.get('self_balancing', {})
        self._balance_update_rate = balance_cfg.get(
            'update_rate', DEFAULT_BALANCE_UPDATE_RATE
        )
        self._balance_filter_k2 = balance_cfg.get(
            'filter_k2', DEFAULT_BALANCE_FILTER_K2
        )
        self._filter_pitch = _SecondOrderFilter(self._balance_filter_k2)
        self._filter_roll = _SecondOrderFilter(self._balance_filter_k2)

        # 默认姿态参数
        default_stance = self._stances.get(self._default_stance, {})
        self._current_height = default_stance.get('height', DEFAULT_STANCE_HEIGHT)
        self._current_x_shift = default_stance.get('x_shift', DEFAULT_STANCE_X_SHIFT)
        self._current_stance_x = default_stance.get('stance_x', DEFAULT_STANCE_X)
        self._current_stance_y = default_stance.get('stance_y', DEFAULT_STANCE_Y)
        self._current_pitch = math.radians(
            default_stance.get('pitch', DEFAULT_STANCE_PITCH)
        )
        self._current_roll = math.radians(
            default_stance.get('roll', DEFAULT_STANCE_ROLL)
        )

        logger.info(
            f"[Puppy] 配置加载完成: "
            f"gaits={list(self._gaits.keys())}, "
            f"stances={list(self._stances.keys())}, "
            f"default_gait={self._default_gait}"
        )

    def update_config(self, config: Dict[str, Any]) -> None:
        '''
        :brief 热更新配置
        :param config: 新的配置字典
        '''
        self._config = config
        self._load_config(config)
        logger.info("[Puppy] 配置已热更新")

    # ── 姿态数组构建 ───────────────────────────────────────────────────────

    @staticmethod
    def _build_stance_array(
        stance_x: float = 0.0,
        stance_y: float = 0.0,
        height: float = -10.0,
        x_shift: float = -0.5,
    ) -> Any:
        '''
        :brief 构建四足站立位置 3×4 numpy 数组
        :desc
            数组格式 (行=坐标轴, 列=四条腿: RF, LF, RR, LR):
            [[x+x_shift, x+x_shift, -x+x_shift, -x+x_shift],  # X
             [y, y, y, y],                                       # Y
             [z, z, z, z]]                                       # Z
        :param stance_x: 前后腿 X 方向偏移
        :param stance_y: Y 方向偏移
        :param height: 站立高度 (负值表示腿向下伸展)
        :param x_shift: 整体 X 方向平移
        :return: 3×4 numpy 数组
        '''
        import numpy as np

        return np.array([
            [
                stance_x + x_shift,
                stance_x + x_shift,
                -stance_x + x_shift,
                -stance_x + x_shift,
            ],
            [stance_y, stance_y, stance_y, stance_y],
            [height, height, height, height],
        ])

    # ── 生命周期 ───────────────────────────────────────────────────────────

    def start(self) -> bool:
        '''
        :brief 启动运动引擎
        :return: True 启动成功, False 库不可用
        '''
        if not self.is_available:
            logger.warning("[Puppy] 启动跳过：库不可用")
            return False

        if self._running:
            logger.debug("[Puppy] 引擎已在运行中")
            return True

        try:
            self._puppy.start()
            self._running = True

            # 应用默认姿态和步态
            self._apply_stance_to_puppy()
            self.set_gait(self._default_gait)

            logger.info("[Puppy] 运动引擎已启动")
            return True
        except Exception as e:
            logger.error(f"[Puppy] 启动失败: {e}")
            self._running = False
            return False

    def stop(self) -> None:
        '''
        :brief 停止运动引擎
        :desc 停止自平衡、停止运动、标记引擎为未运行
        '''
        if not self.is_available:
            return

        # 先停止自平衡
        if self._balance_enabled:
            self.set_self_balancing(False)

        if self._running:
            try:
                self._puppy.move_stop(servo_run_time=DEFAULT_MOVE_STOP_TIME)
            except Exception as e:
                logger.error(f"[Puppy] 停止运动失败: {e}")
            self._running = False
            logger.info("[Puppy] 运动引擎已停止")

    # ── 运动控制 ───────────────────────────────────────────────────────────

    def move(self, x: float, y: float, yaw_rate: float) -> None:
        '''
        :brief 设置运动速度
        :param x: 前后速度 (正=前进)
        :param y: 左右速度 (正=左移)
        :param yaw_rate: 偏航角速度 (rad/s，正=左转)
        '''
        if not self._check_running('move'):
            return

        try:
            self._puppy.move(x, y, yaw_rate)
            logger.debug(f"[Puppy] move(x={x:.2f}, y={y:.2f}, yaw={yaw_rate:.3f})")
        except Exception as e:
            logger.error(f"[Puppy] move 失败: {e}")

    def move_stop(self, run_time: int = DEFAULT_MOVE_STOP_TIME) -> None:
        '''
        :brief 停止运动
        :param run_time: 舵机过渡时间 (ms)
        '''
        if not self._check_running('move_stop'):
            return

        try:
            self._puppy.move_stop(servo_run_time=run_time)
            logger.debug(f"[Puppy] move_stop(run_time={run_time})")
        except Exception as e:
            logger.error(f"[Puppy] move_stop 失败: {e}")

    # ── 姿态控制 ───────────────────────────────────────────────────────────

    def set_stance(
        self,
        height: float,
        pitch: float,
        roll: float,
        x_shift: float,
        stance_x: float = 0.0,
        stance_y: float = 0.0,
    ) -> None:
        '''
        :brief 设置身体姿态
        :param height: 站立高度 (cm，负值)
        :param pitch: 俯仰角 (度，正=抬头)
        :param roll: 横滚角 (度，正=右倾)
        :param x_shift: X 方向平移
        :param stance_x: 前后腿 X 偏移
        :param stance_y: Y 方向偏移
        '''
        with self._balance_lock:
            self._current_height = height
            self._current_pitch = math.radians(pitch)
            self._current_roll = math.radians(roll)
            self._current_x_shift = x_shift
            self._current_stance_x = stance_x
            self._current_stance_y = stance_y

        if not self._balance_enabled:
            self._apply_stance_to_puppy()

    def set_preset_stance(self, preset_name: str) -> bool:
        '''
        :brief 应用预设姿态
        :param preset_name: 预设名称 (stand, lie_down, look_down 等)
        :return: True 成功, False 预设不存在
        '''
        preset = self._stances.get(preset_name)
        if preset is None:
            logger.warning(f"[Puppy] 未知姿态预设: {preset_name}")
            return False

        self.set_stance(
            height=preset.get('height', DEFAULT_STANCE_HEIGHT),
            pitch=preset.get('pitch', DEFAULT_STANCE_PITCH),
            roll=preset.get('roll', DEFAULT_STANCE_ROLL),
            x_shift=preset.get('x_shift', DEFAULT_STANCE_X_SHIFT),
            stance_x=preset.get('stance_x', DEFAULT_STANCE_X),
            stance_y=preset.get('stance_y', DEFAULT_STANCE_Y),
        )
        logger.info(f"[Puppy] 已应用预设姿态: {preset_name}")
        return True

    def go_home(self, run_time: int = DEFAULT_MOVE_STOP_TIME) -> None:
        '''
        :brief 回到默认站立姿态
        :param run_time: 舵机过渡时间 (ms)
        '''
        self.move_stop(run_time)
        self.set_preset_stance(self._default_stance)
        logger.info("[Puppy] 已回到默认姿态")

    def _apply_stance_to_puppy(self) -> None:
        '''
        :brief 将当前缓存的姿态参数应用到 HiwonderPuppy
        '''
        if not self._check_running('_apply_stance_to_puppy'):
            return

        try:
            stance_array = self._build_stance_array(
                stance_x=self._current_stance_x,
                stance_y=self._current_stance_y,
                height=self._current_height,
                x_shift=self._current_x_shift,
            )
            self._puppy.stance_config(
                stance_array,
                self._current_pitch,
                self._current_roll,
            )
        except Exception as e:
            logger.error(f"[Puppy] stance_config 失败: {e}")

    # ── 步态控制 ───────────────────────────────────────────────────────────

    def set_gait(self, gait_name: str) -> bool:
        '''
        :brief 切换步态
        :param gait_name: 步态名称 (fast, slow, walk, trot, amble, crawl 等)
        :return: True 成功, False 步态不存在
        '''
        gait_params = self._gaits.get(gait_name)
        if gait_params is None:
            logger.warning(f"[Gait] 未知步态: {gait_name}")
            return False

        if not self._check_running('set_gait'):
            # 即使引擎未运行也缓存步态名
            self._current_gait = gait_name
            return True

        try:
            self._puppy.gait_config(
                overlap_time=gait_params.get(
                    'overlap_time', DEFAULT_GAIT_OVERLAP_TIME
                ),
                swing_time=gait_params.get(
                    'swing_time', DEFAULT_GAIT_SWING_TIME
                ),
                clearance_time=gait_params.get(
                    'clearance_time', DEFAULT_GAIT_CLEARANCE_TIME
                ),
                z_clearance=gait_params.get(
                    'z_clearance', DEFAULT_GAIT_Z_CLEARANCE
                ),
            )
            self._current_gait = gait_name
            logger.info(f"[Gait] 步态已切换: {gait_name}")
            return True
        except Exception as e:
            logger.error(f"[Gait] gait_config 失败: {e}")
            return False

    def get_available_gaits(self) -> List[str]:
        '''
        :brief 获取所有可用步态名称
        :return: 步态名称列表
        '''
        return list(self._gaits.keys())

    def get_available_stances(self) -> List[str]:
        '''
        :brief 获取所有可用预设姿态名称
        :return: 预设姿态名称列表
        '''
        return list(self._stances.keys())

    # ── IMU 自平衡 ─────────────────────────────────────────────────────────

    def set_self_balancing(self, enabled: bool) -> None:
        '''
        :brief 开启/关闭 IMU 自平衡
        :param enabled: True 开启, False 关闭
        '''
        if enabled == self._balance_enabled:
            return

        if enabled:
            if not self.is_available:
                logger.warning("[IMU] 自平衡无法启用：库不可用")
                return
            if self._motor_driver is None:
                logger.warning("[IMU] 自平衡无法启用：motor_driver 不可用")
                return

            self._balance_stop_event.clear()
            self._filter_pitch.reset()
            self._filter_roll.reset()

            self._balance_thread = threading.Thread(
                target=self._balance_loop,
                name="PuppyBalanceThread",
                daemon=True,
            )
            self._balance_thread.start()
            self._balance_enabled = True
            logger.info("[IMU] 自平衡已启用")
        else:
            self._balance_stop_event.set()
            if self._balance_thread is not None:
                self._balance_thread.join(timeout=2.0)
                self._balance_thread = None
            self._balance_enabled = False

            # 恢复到无 IMU 补偿的姿态
            self._apply_stance_to_puppy()
            logger.info("[IMU] 自平衡已关闭")

    def _balance_loop(self) -> None:
        '''
        :brief 自平衡线程主循环
        :desc
            以 update_rate 频率读取 IMU 数据，通过互补滤波计算
            俯仰/横滚补偿量，动态调整 stance_config。
        '''
        dt = 1.0 / self._balance_update_rate
        logger.debug(f"[IMU] 自平衡线程启动 (rate={self._balance_update_rate}Hz)")

        while not self._balance_stop_event.is_set():
            loop_start = time.monotonic()

            try:
                imu_data = self._motor_driver.get_imu()
                if imu_data is not None:
                    ax, ay, az, gx, gy, gz = imu_data

                    # 避免除零
                    if abs(az) < 1e-6:
                        az = 1e-6

                    # 加速度计角度 (度)
                    accel_pitch = math.atan2(ax, az) * 180.0 / math.pi
                    accel_roll = math.atan2(ay, az) * 180.0 / math.pi

                    # 陀螺仪角速度 (度/秒)
                    gyro_pitch = gy
                    gyro_roll = gx

                    # 互补滤波
                    filtered_pitch = self._filter_pitch.update(
                        -accel_pitch, gyro_pitch, dt
                    )
                    filtered_roll = self._filter_roll.update(
                        accel_roll, gyro_roll, dt
                    )

                    # 应用补偿（将滤波角度叠加到当前姿态）
                    with self._balance_lock:
                        compensated_pitch = (
                            self._current_pitch - math.radians(filtered_pitch)
                        )
                        compensated_roll = (
                            self._current_roll - math.radians(filtered_roll)
                        )

                        stance_array = self._build_stance_array(
                            stance_x=self._current_stance_x,
                            stance_y=self._current_stance_y,
                            height=self._current_height,
                            x_shift=self._current_x_shift,
                        )

                    if self._running and self._puppy is not None:
                        self._puppy.stance_config(
                            stance_array,
                            compensated_pitch,
                            compensated_roll,
                        )

            except Exception as e:
                logger.error(f"[IMU] 自平衡更新失败: {e}")

            # 精确定时
            elapsed = time.monotonic() - loop_start
            sleep_time = dt - elapsed
            if sleep_time > 0:
                self._balance_stop_event.wait(sleep_time)

        logger.debug("[IMU] 自平衡线程已退出")

    # ── 属性 ───────────────────────────────────────────────────────────────

    @property
    def is_available(self) -> bool:
        '''
        :brief 库是否可用
        :return: True 如果 puppy_kinematics 已加载且实例创建成功
        '''
        return _PUPPY_AVAILABLE and self._puppy is not None

    @property
    def is_running(self) -> bool:
        '''
        :brief 引擎是否正在运行
        :return: True 如果已调用 start() 且未 stop()
        '''
        return self._running

    @property
    def current_gait(self) -> str:
        '''
        :brief 当前步态名称
        :return: 步态名称字符串，未设置时为空字符串
        '''
        return self._current_gait

    @property
    def is_balancing(self) -> bool:
        '''
        :brief 自平衡是否启用
        :return: True 如果 IMU 自平衡正在运行
        '''
        return self._balance_enabled

    # ── 内部辅助 ───────────────────────────────────────────────────────────

    def _check_running(self, caller: str) -> bool:
        '''
        :brief 检查引擎是否处于可操作状态
        :param caller: 调用方法名（用于日志）
        :return: True 可操作, False 不可用或未启动
        '''
        if not self.is_available:
            logger.debug(f"[Puppy] {caller} 跳过：库不可用")
            return False
        if not self._running:
            logger.debug(f"[Puppy] {caller} 跳过：引擎未启动")
            return False
        return True
