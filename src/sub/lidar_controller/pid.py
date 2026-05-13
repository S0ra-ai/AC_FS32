"""
:brief PID 控制器（兼容重定向）
:desc
    本模块已迁移至 sub.common.pid_controller，
    此处保留重导出以兼容外部引用。

:author AI
:date 2026/03/18
:version 1.1.0
:history
    1.1.0 - 2025/01/20
        :brief 迁移至 sub.common.pid_controller，保留重导出
    1.0.0 - 2026/03/18
        :brief 初始版本，从 bak 参考重写
"""

from core.utils.pid_controller import PIDController

__all__ = ["PIDController"]
