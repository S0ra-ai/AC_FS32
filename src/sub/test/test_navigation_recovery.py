'''
:brief 导航恢复行为测试
:desc 覆盖 no_progress、zero_velocity、oscillation_heading、后方障碍跳过后退等场景

:author AC_FS32
:date 2025/07/10
:version 1.0.0
:history
    1.0.0 - 2025/07/10
        :brief 初始创建
'''

import math
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.DataBuffer import DataBuffer
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.pub.states.navigation import KEY_NAV_STATUS
from sub.navigation import NavigationModule, STATUS_FAILED, STATUS_NAVIGATING
from sub.navigation.states import (
    KEY_NAV_LAST_FAILURE_REASON,
    KEY_NAV_RECOVERY_ATTEMPTS,
)


def _runtime():
    return EventBus(), StateStore(), DataBuffer(), StreamChannel(name="test")


def _make_nav_module(bus, store, db, stream, **overrides):
    '''
    :brief 创建一个已初始化但禁用控制循环的 NavigationModule
    '''
    nav = NavigationModule(bus, store, db, stream)
    config_overrides = {
        "recovery": {
            "enabled": True,
            "max_attempts": 3,
            "backup_distance": 0.2,
            "rotate_angle": 1.57,
            "oscillation_threshold": 0.1,
        },
        "localization_gate": {"enabled": False},
        "dynamic_obstacles": {
            "ttl_s": 1.5,
            "progress_timeout_s": 100.0,
            "min_progress_delta": 0.03,
        },
    }
    config_overrides.update(overrides)
    nav.initialize(**config_overrides)
    # 停止控制循环线程，手动驱动 _navigation_step
    nav._running = False
    if nav._control_thread is not None:
        nav._control_thread.join(timeout=2.0)
    nav._running = True
    return nav


# ---------- no_progress ----------

def test_recovery_no_progress_attempts_increment_and_fail_after_max():
    '''
    :brief 验证 no_progress 原因下恢复次数递增，超过上限后导航失败并写入正确原因
    '''
    bus, store, db, stream = _runtime()
    nav = _make_nav_module(bus, store, db, stream)

    # 模拟 _execute_timed_motion 和 _plan_path 避免实际运动
    nav._execute_timed_motion = MagicMock()
    nav._plan_path = MagicMock(return_value=True)
    nav._check_backup_safety = MagicMock(return_value=True)
    nav._send_velocity = MagicMock()
    nav._send_stop = MagicMock()

    # 模拟有活跃导航
    nav._nav_active = True
    nav._goal = (1.0, 0.0, 0.0)
    nav._global_path = [(0.0, 0.0), (1.0, 0.0)]

    # 触发 no_progress 4 次（超过 max_attempts=3）
    for i in range(4):
        nav._handle_stuck("no_progress")

    assert store.get(KEY_NAV_RECOVERY_ATTEMPTS) == 4
    assert store.get(KEY_NAV_STATUS) == STATUS_FAILED
    failure_reason = store.get(KEY_NAV_LAST_FAILURE_REASON)
    assert "recovery_exhausted" in failure_reason
    assert "no_progress" in failure_reason


# ---------- local_planner_zero_velocity ----------

def test_recovery_zero_velocity_performs_backup_and_rotate():
    '''
    :brief 验证 zero_velocity 原因下执行后退+旋转恢复
    '''
    bus, store, db, stream = _runtime()
    nav = _make_nav_module(bus, store, db, stream)

    nav._execute_timed_motion = MagicMock()
    nav._plan_path = MagicMock(return_value=True)
    nav._check_backup_safety = MagicMock(return_value=True)
    nav._send_velocity = MagicMock()
    nav._send_stop = MagicMock()
    nav._nav_active = True
    nav._goal = (1.0, 0.0, 0.0)
    nav._global_path = [(0.0, 0.0), (1.0, 0.0)]

    nav._handle_stuck("local_planner_zero_velocity")

    assert store.get(KEY_NAV_RECOVERY_ATTEMPTS) == 1
    # 应该有后退和旋转两次调用
    assert nav._execute_timed_motion.call_count == 2
    nav._plan_path.assert_called_once()


# ---------- oscillation_heading ----------

def test_recovery_oscillation_skips_backup():
    '''
    :brief 验证 oscillation_heading 分类下跳过后退，直接旋转
    '''
    bus, store, db, stream = _runtime()
    nav = _make_nav_module(bus, store, db, stream)

    nav._execute_timed_motion = MagicMock()
    nav._plan_path = MagicMock(return_value=True)
    nav._check_backup_safety = MagicMock(return_value=True)
    nav._send_velocity = MagicMock()
    nav._send_stop = MagicMock()
    nav._nav_active = True
    nav._goal = (1.0, 0.0, 0.0)
    nav._global_path = [(0.0, 0.0), (1.0, 0.0)]

    # 预填充 heading history 使振荡检测生效
    # 前两次恢复时 heading 几乎不变（< 0.1 rad）
    nav._recovery_heading_history = [0.0, 0.02, 0.03]
    nav._pose_yaw = 0.04

    # 先触发两次让 _recovery_attempts >= 3
    nav._handle_stuck("no_progress")  # attempt 1
    nav._handle_stuck("no_progress")  # attempt 2

    nav._execute_timed_motion.reset_mock()
    nav._handle_stuck("no_progress")  # attempt 3, 应检测到振荡

    # oscillation_heading 应跳过后退，只有一次旋转调用
    assert nav._execute_timed_motion.call_count == 1
    # 调用参数应为旋转（angular != 0）
    args = nav._execute_timed_motion.call_args_list[0][0]
    assert args[1] != 0.0  # angular != 0 → 旋转


# ---------- 后方障碍跳过后退 ----------

def test_recovery_backup_skipped_when_obstacle_behind():
    '''
    :brief 验证后方有障碍物时跳过后退，仅旋转
    '''
    bus, store, db, stream = _runtime()
    nav = _make_nav_module(bus, store, db, stream)

    nav._execute_timed_motion = MagicMock()
    nav._plan_path = MagicMock(return_value=True)
    nav._send_velocity = MagicMock()
    nav._send_stop = MagicMock()
    nav._nav_active = True
    nav._goal = (1.0, 0.0, 0.0)
    nav._global_path = [(0.0, 0.0), (1.0, 0.0)]
    nav._pose_x = 0.0
    nav._pose_y = 0.0
    nav._pose_yaw = 0.0

    # 模拟后方有障碍物
    nav._get_nearby_obstacles = MagicMock(return_value=[(-0.3, 0.0)])

    nav._handle_stuck("no_progress")

    # 只有旋转，没有后退
    assert nav._execute_timed_motion.call_count == 1
    args = nav._execute_timed_motion.call_args_list[0][0]
    assert args[1] != 0.0  # 旋转参数


def test_recovery_backup_executed_when_no_obstacle_behind():
    '''
    :brief 验证后方无障碍物时正常执行后退+旋转
    '''
    bus, store, db, stream = _runtime()
    nav = _make_nav_module(bus, store, db, stream)

    nav._execute_timed_motion = MagicMock()
    nav._plan_path = MagicMock(return_value=True)
    nav._send_velocity = MagicMock()
    nav._send_stop = MagicMock()
    nav._nav_active = True
    nav._goal = (1.0, 0.0, 0.0)
    nav._global_path = [(0.0, 0.0), (1.0, 0.0)]
    nav._pose_x = 0.0
    nav._pose_y = 0.0
    nav._pose_yaw = 0.0

    # 后方无障碍物
    nav._get_nearby_obstacles = MagicMock(return_value=[])

    nav._handle_stuck("no_progress")

    # 后退 + 旋转两次调用
    assert nav._execute_timed_motion.call_count == 2
    first_args = nav._execute_timed_motion.call_args_list[0][0]
    assert first_args[0] < 0  # 后退（负线速度）


# ---------- recovery_disabled ----------

def test_recovery_disabled_fails_immediately():
    '''
    :brief 验证恢复禁用时直接失败
    '''
    bus, store, db, stream = _runtime()
    nav = _make_nav_module(bus, store, db, stream, recovery={"enabled": False, "max_attempts": 3})

    nav._send_stop = MagicMock()
    nav._nav_active = True

    nav._handle_stuck("no_progress")

    assert store.get(KEY_NAV_STATUS) == STATUS_FAILED
    assert store.get(KEY_NAV_LAST_FAILURE_REASON) == "no_progress"
    assert nav._nav_active is False


# ---------- plan_path 失败导致终止 ----------

def test_recovery_replan_failure_terminates_navigation():
    '''
    :brief 验证重新规划失败后导航终止
    '''
    bus, store, db, stream = _runtime()
    nav = _make_nav_module(bus, store, db, stream)

    nav._execute_timed_motion = MagicMock()
    nav._plan_path = MagicMock(return_value=False)
    nav._check_backup_safety = MagicMock(return_value=True)
    nav._send_velocity = MagicMock()
    nav._send_stop = MagicMock()
    nav._nav_active = True
    nav._goal = (1.0, 0.0, 0.0)
    nav._global_path = [(0.0, 0.0), (1.0, 0.0)]

    nav._handle_stuck("no_progress")

    assert nav._nav_active is False
    assert store.get(KEY_NAV_STATUS) == STATUS_FAILED
