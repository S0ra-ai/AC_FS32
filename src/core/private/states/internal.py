'''
:brief 主控内部状态键
:desc 主控内部诊断和监控相关状态

:author k1d
:date 2026/01/07
:version 1.0.0
:history
    1.0.0 - 2026/01/07
        :brief 初始版本
'''
from typing import Dict, Any

'''
子模块状态字典
:type Dict[str, str]
:values 模块名 -> 状态 (running, stopped, error, restarting)
'''
KEY_INTERNAL_SUBMODULES_STATUS = "internal.submodules_status"

'''
子模块重启尝试次数
:type Dict[str, int]
:values 模块名 -> 重启尝试次数
'''
KEY_INTERNAL_RESTART_ATTEMPTS = "internal.restart_attempts"

'''
系统运行时间
:type float
:values 秒数
'''
KEY_INTERNAL_UPTIME = "internal.uptime"
