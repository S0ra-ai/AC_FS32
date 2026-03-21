'''
:brief 仰卧起坐计数事件定义

:author AI
:date 2026/03/19
:version 1.0.1
:history
    1.0.1 - 2026/03/21
        :brief dead events 添加扩展预留文档
    1.0.0 - 2026/03/19
        :brief 初始版本
'''
from dataclasses import dataclass, field
from typing import Dict, Any
from core.EventBus import Event


@dataclass
class SitupStartEvent(Event):
    '''开始仰卧起坐计数事件'''
    duration_sec: int = 60       # 倒计时秒数，0表示无限制
    target_count: int = 0        # 目标个数，0表示无限制


@dataclass
class SitupStopEvent(Event):
    '''停止仰卧起坐计数事件'''
    pass


@dataclass
class SitupCountUpdateEvent(Event):
    '''
    :brief 仰卧起坐计数更新事件（每次计数变化时发布）
    :desc 扩展预留: 当前仅由 situp_counter 发布, 尚无订阅者。
          可用于 UI 实时显示、MQTT 推送、日志记录等场景。
    '''
    count: int = 0               # 当前计数
    state: str = ""              # "up" / "down" / "init" / "stopped"
    direction: str = ""          # "left" / "right" / "unknown"
    initialized: bool = False    # 是否已完成初始化


@dataclass
class SitupSessionEndEvent(Event):
    '''
    :brief 仰卧起坐会话结束事件（含完整统计）
    :desc 扩展预留: 当前仅由 situp_counter 发布, 尚无订阅者。
          可用于数据持久化、成绩排行、MQTT 上报等场景。
    '''
    total_count: int = 0         # 总计数
    duration_sec: float = 0.0    # 实际持续时间（秒）
    direction: str = ""          # 检测到的方向
    avg_interval: float = 0.0    # 平均每个间隔（秒）
