'''
:brief 仿真平台相关事件
:desc
    定义仿真模式进入/退出、仿真数据注入、命令解析过程等事件。
    仿真模式下，底盘控制器不发送电机指令，SLAM/导航接收仿真数据。

:author AI
:date 2026/03/27
:version 1.0.0
:history
    1.0.0 - 2026/03/27
        :brief 初始版本: 仿真模式事件 + 命令解析事件
'''
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from core.EventBus import Event


# ================================================================
# 仿真模式控制
# ================================================================

@dataclass
class SimulationModeEnterEvent(Event):
    '''进入仿真模式 — 暂停实体底盘控制，所有操作在仿真环境中'''
    platform_type: str = "car"       # "car" | "dog" | "test"
    reason: str = ""


@dataclass
class SimulationModeExitEvent(Event):
    '''退出仿真模式 — 恢复实体控制'''
    reason: str = ""


# ================================================================
# 仿真数据注入
# ================================================================

@dataclass
class SimulationOdometryEvent(Event):
    '''仿真里程计更新（前端物理引擎 → 后端）'''
    x: float = 0.0          # 位置 X (m)
    y: float = 0.0          # 位置 Y (m)
    theta: float = 0.0      # 航向角 (rad)
    linear_speed: float = 0.0   # 线速度 (m/s)
    angular_speed: float = 0.0  # 角速度 (rad/s)
    timestamp: float = 0.0


@dataclass
class SimulationLidarEvent(Event):
    '''仿真 LiDAR 扫描数据（前端射线投射 → 后端 SLAM）'''
    ranges: List[float] = field(default_factory=list)  # 距离数组 (m)
    angle_min: float = 0.0       # 最小角度 (rad)
    angle_max: float = 6.283     # 最大角度 (rad)
    angle_increment: float = 0.0  # 角度步长 (rad)
    range_max: float = 5.0       # 最大量程 (m)


# ================================================================
# 命令解析过程事件（用于前端展示解析流水线）
# ================================================================

@dataclass
class CommandParsingStartEvent(Event):
    '''命令解析开始'''
    raw_text: str = ""           # 原始命令文本
    source: str = "manual"       # "manual" | "voice" | "ws"


@dataclass
class CommandParsingResultEvent(Event):
    '''命令解析结果'''
    raw_text: str = ""
    parsed_intent: str = ""      # 解析出的意图
    parsed_params: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    method: str = ""             # "keyword" | "llm" | "regex"


@dataclass
class CommandExecutionStepEvent(Event):
    '''命令执行步骤（拆解后的子步骤）'''
    step_index: int = 0
    total_steps: int = 0
    action: str = ""             # 执行的动作名
    params: Dict[str, Any] = field(default_factory=dict)
    status: str = "pending"      # "pending" | "running" | "done" | "failed"
    result: str = ""


@dataclass
class CommandExecutionDoneEvent(Event):
    '''命令执行完成'''
    raw_text: str = ""
    success: bool = True
    summary: str = ""            # 执行摘要
    total_steps: int = 0
    failed_steps: int = 0
