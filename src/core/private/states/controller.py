"""
:brief 主控控制器状态键
:desc 主控控制流程相关状态

:author k1d
:date 2026/01/07
:version 1.0.0
:history
    1.0.0 - 2026/01/07
        :brief 初始版本
"""

"""
主控关闭请求状态
:type bool
:values True - 已请求关闭 | False - 正常运行
"""
KEY_MAIN_SHUTDOWN_REQUESTED = "main.shutdown_requested"

"""
主控重启请求状态
:type bool
:values True - 已请求重启 | False - 正常运行
"""
KEY_MAIN_RESTART_REQUESTED = "main.restart_requested"

"""
致命错误计数
:type int
:values 累计致命错误次数
"""
KEY_MAIN_FATAL_ERROR_COUNT = "main.fatal_error_count"

"""
最后错误时间
:type float
:values Unix 时间戳，0 表示无错误
"""
KEY_MAIN_LAST_ERROR_TIME = "main.last_error_time"
