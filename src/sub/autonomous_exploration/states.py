"""
:brief 自主探索状态键
:desc 定义自主探索模块写入 StateStore 的运行状态。

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief 新增自主探索状态键
"""

"""
自主探索状态
:type str
:values "idle" | "exploring" | "returning" | "completed" | "failed" | "stopped"
"""
KEY_EXPLORATION_STATUS = "exploration.status"

"""
当前探索半径
:type float
:values 浮点数，单位：米 (m)
"""
KEY_EXPLORATION_RADIUS = "exploration.radius"

"""
当前前沿候选数量
:type int
:values 非负整数
"""
KEY_EXPLORATION_FRONTIER_COUNT = "exploration.frontier_count"

"""
当前探索目标 X 坐标
:type float
:values 浮点数，单位：米 (m)
"""
KEY_EXPLORATION_TARGET_X = "exploration.target.x"

"""
当前探索目标 Y 坐标
:type float
:values 浮点数，单位：米 (m)
"""
KEY_EXPLORATION_TARGET_Y = "exploration.target.y"

"""
探索失败/停止原因
:type str
:values 简短机器可读原因
"""
KEY_EXPLORATION_REASON = "exploration.reason"
