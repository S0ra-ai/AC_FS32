"""
:brief RES-07 资源状态键定义
:desc ResourceGuard 写入 CPU 温度、内存、磁盘、电池快照和最近保护动作。

:author AI
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本
"""

"""
CPU 温度快照
:type float | None
:values 摄氏度；None 表示平台不支持或未知
"""
KEY_RESOURCE_CPU_TEMP_C = "resource.cpu_temp_c"

"""
内存使用率快照
:type float | None
:values 0-100 百分比；None 表示未知
"""
KEY_RESOURCE_MEMORY_PERCENT = "resource.memory_percent"

"""
磁盘使用率快照
:type float | None
:values 0-100 百分比；None 表示未知
"""
KEY_RESOURCE_DISK_PERCENT = "resource.disk_percent"

"""
电池电量快照
:type float | None
:values 0-100 百分比；None 表示未知
"""
KEY_RESOURCE_BATTERY_PERCENT = "resource.battery_percent"

"""
最近资源告警条件
:type str
:values cpu_temp_degraded | cpu_temp_safe | memory_high | disk_high | battery_low | battery_safe | ""
"""
KEY_RESOURCE_LAST_WARNING = "resource.last_warning"

"""
最近资源保护动作
:type str
:values gc_collect | pause_log_heavy_tasks | return_home_request | ""
"""
KEY_RESOURCE_LAST_ACTION = "resource.last_action"

"""
是否暂停日志密集型任务
:type bool
:values True - 资源守护建议暂停录制/日志密集任务 | False - 正常
"""
KEY_RESOURCE_LOG_HEAVY_PAUSED = "resource.log_heavy_paused"
