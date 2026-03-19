'''
:brief 动作组播放器
:desc
    从 SQLite 数据库文件（.d6ac / .d6a）中读取预录的动作序列，
    在后台线程中逐帧回放。支持两种帧格式：
    - 舵机脉冲模式（act[2] 为 int）：直接设置各舵机脉冲宽度
    - 足端 IK 模式（act[2] 为 float）：通过逆运动学解算关节角度

    线程安全：使用 threading.Lock 保护状态，threading.Event 作为停止信号。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 从 bak/puppy 迁移，适配事件驱动框架
'''

import os
import time
import sqlite3 as sql
import threading
from pathlib import Path
from typing import Callable, Optional, List

import numpy as np

from sub.logger import Logger
from config import PROJECT_ROOT

logger = Logger.get_logger("ActionPlayer")

# 动作组文件默认目录
_DEFAULT_ACTION_DIR = PROJECT_ROOT / "src" / "data" / "action_groups"

# 支持的文件扩展名（按优先级排列）
_ACTION_EXTENSIONS = (".d6ac", ".d6a")


class ActionGroupPlayer:
    '''
    :brief 动作组播放器，从 SQLite 文件回放预录动作序列
    '''

    def __init__(
        self,
        servo_callback: Callable[[int, int, int], None],
        puppy_engine=None,
        action_dir=None,
        event_bus=None,
    ) -> None:
        '''
        :brief 初始化动作组播放器
        :param servo_callback: 舵机控制回调 (servo_id, pulse, use_time) → None
        :param puppy_engine: 可选的四足运动引擎（提供 IK 解算）
        :param action_dir: 动作组文件所在目录，默认 src/data/action_groups/
        :param event_bus: 可选的 EventBus 实例，用于发布动作完成事件
        '''
        self._servo_callback = servo_callback
        self._puppy_engine = puppy_engine
        self._event_bus = event_bus

        self._action_dir = Path(action_dir) if action_dir else _DEFAULT_ACTION_DIR

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._playing = False
        self._current_action = ""

        logger.info("[Action] 动作组播放器已初始化, 目录: %s", self._action_dir)

    # ------------------------------------------------------------------
    # 公共属性
    # ------------------------------------------------------------------

    @property
    def is_playing(self) -> bool:
        '''
        :brief 当前是否正在播放动作
        :return True 表示正在播放
        '''
        with self._lock:
            return self._playing

    # ------------------------------------------------------------------
    # 公共方法
    # ------------------------------------------------------------------

    def play(self, action_name: str, wait: bool = False) -> bool:
        '''
        :brief 播放指定名称的动作组
        :param action_name: 动作名称（不含扩展名）
        :param wait: 是否阻塞等待播放完成（超时 30 秒）
        :return True 表示成功启动播放，False 表示文件不存在或正在播放
        '''
        with self._lock:
            if self._playing:
                logger.warning("[Action] 已有动作正在播放: %s，忽略请求: %s",
                               self._current_action, action_name)
                return False

        file_path = self._resolve_file(action_name)
        if file_path is None:
            logger.error("[Action] 找不到动作文件: %s", action_name)
            return False

        # 重置停止信号
        self._stop_event.clear()

        with self._lock:
            self._playing = True
            self._current_action = action_name

        self._thread = threading.Thread(
            target=self._play_action,
            args=(file_path, action_name),
            name=f"ActionPlayer-{action_name}",
            daemon=True,
        )
        self._thread.start()

        logger.info("[Action] 开始播放: %s", action_name)

        if wait:
            self._thread.join(timeout=30.0)
            if self._thread.is_alive():
                logger.warning("[Action] 等待播放超时 (30s): %s", action_name)

        return True

    def stop(self) -> None:
        '''
        :brief 停止当前正在播放的动作
        '''
        with self._lock:
            if not self._playing:
                return
            action = self._current_action

        logger.info("[Action] 正在停止动作: %s", action)
        self._stop_event.set()

        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=5.0)
            if self._thread.is_alive():
                logger.warning("[Action] 停止动作超时: %s", action)

    def list_actions(self) -> List[str]:
        '''
        :brief 列出所有可用的动作名称（不含扩展名）
        :return 动作名称列表
        '''
        if not self._action_dir.is_dir():
            logger.warning("[Action] 动作目录不存在: %s", self._action_dir)
            return []

        names = set()
        for f in self._action_dir.iterdir():
            if f.is_file() and f.suffix in _ACTION_EXTENSIONS:
                names.add(f.stem)
        return sorted(names)

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    def _resolve_file(self, action_name: str) -> Optional[Path]:
        '''
        :brief 根据动作名称解析文件路径，按优先级尝试各扩展名
        :param action_name: 动作名称（不含扩展名）
        :return 文件路径，未找到时返回 None
        '''
        for ext in _ACTION_EXTENSIONS:
            path = self._action_dir / f"{action_name}{ext}"
            if path.is_file():
                return path
        return None

    def _play_action(self, file_path: Path, action_name: str) -> None:
        '''
        :brief 核心回放逻辑（在后台线程中运行）
        :param file_path: 动作组 SQLite 文件路径
        :param action_name: 动作名称（用于日志和事件）
        '''
        success = True
        conn = None
        try:
            conn = sql.connect(str(file_path))
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM ActionGroup")

            while not self._stop_event.is_set():
                row = cursor.fetchone()
                if row is None:
                    break

                # row: (id, use_time, data1, data2, ...)
                if len(row) < 3:
                    logger.warning("[Action] 帧数据字段不足，跳过: %s", row)
                    continue

                use_time = row[1]

                try:
                    if isinstance(row[2], int):
                        self._execute_servo_frame(row, use_time)
                    elif isinstance(row[2], float):
                        self._execute_ik_frame(row, use_time)
                    else:
                        logger.warning("[Action] 未知帧类型 (act[2]=%s)，跳过", type(row[2]))
                        continue
                except Exception as e:
                    logger.error("[Action] 帧执行异常: %s", e)
                    success = False
                    break

                # 帧间等待，期间检查停止信号
                sleep_sec = float(use_time) / 1000.0
                if sleep_sec > 0 and not self._stop_event.wait(sleep_sec):
                    pass  # 正常超时，继续下一帧
                elif self._stop_event.is_set():
                    success = False
                    break

            cursor.close()

        except sql.Error as e:
            logger.error("[Action] 数据库读取失败 (%s): %s", file_path.name, e)
            success = False
        except Exception as e:
            logger.error("[Action] 播放异常 (%s): %s", action_name, e)
            success = False
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception as e:
                    logger.debug(f"[Cleanup] 关闭数据库连接异常: {e}")

            with self._lock:
                self._playing = False
                self._current_action = ""

            if self._stop_event.is_set():
                logger.info("[Action] 动作已停止: %s", action_name)
            else:
                logger.info("[Action] 动作播放完成: %s (success=%s)", action_name, success)

            self._publish_complete(action_name, success)

    def _execute_servo_frame(self, row: tuple, use_time: int) -> None:
        '''
        :brief 执行舵机脉冲帧：逐个舵机设置脉冲宽度
        :param row: 数据库行 (id, use_time, servo1_pulse, servo2_pulse, ...)
        :param use_time: 执行时间 (ms)
        '''
        for i in range(len(row) - 2):
            servo_id = i + 1
            pulse = row[2 + i]
            self._servo_callback(servo_id, pulse, use_time)

    def _execute_ik_frame(self, row: tuple, use_time: int) -> None:
        '''
        :brief 执行足端 IK 帧：通过逆运动学解算关节角度
        :param row: 数据库行 (id, use_time, x1,y1,z1, x2,y2,z2, ...)
        :param use_time: 执行时间 (ms)
        '''
        if self._puppy_engine is None:
            logger.warning("[Action] IK 帧需要 puppy_engine，但未提供，跳过")
            return

        foot_count = 4
        coords_per_foot = 3
        total_coords = foot_count * coords_per_foot

        foot_locations = np.zeros(total_coords)
        data_len = min(len(row) - 2, total_coords)
        for i in range(data_len):
            foot_locations[i] = float(row[i + 2])

        # 重塑为 (4, 3) 再转置为 (3, 4)，单位从 mm 转为 m（除以 100）
        foot_locations = foot_locations.reshape(foot_count, coords_per_foot).T / 100.0

        joint_angles = self._puppy_engine.fourLegsRelativeCoordControl(foot_locations)
        self._puppy_engine.sendServoAngle(joint_angles, use_time)

    def _publish_complete(self, action_name: str, success: bool) -> None:
        '''
        :brief 发布动作完成事件
        :param action_name: 动作名称
        :param success: 是否成功完成
        '''
        if self._event_bus is None:
            return

        try:
            from sub.controller.events import PuppyActionCompleteEvent
            self._event_bus.publish(PuppyActionCompleteEvent(
                action_name=action_name,
                success=success,
                source="ActionGroupPlayer",
            ))
        except Exception as e:
            logger.error("[Action] 发布完成事件失败: %s", e)
