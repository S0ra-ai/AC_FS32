"""
:brief 工作流引擎状态键定义
:desc 定义工作流引擎运行时的状态键, 用于 StateStore 中的状态共享

:author k1d
:date 2026/03/21
:version 1.0.0
:history
    1.0.0 - 2026/03/21
        :brief 初始版本
"""


# ============ 工作流引擎状态键 ============

"""
工作流引擎是否已初始化
:type bool
:values True/False
"""
KEY_WORKFLOW_INITIALIZED = "workflow.initialized"

"""
当前是否有工作流在运行
:type bool
:values True/False
"""
KEY_WORKFLOW_RUNNING = "workflow.running"

"""
当前运行中的工作流ID
:type str
:values 工作流ID字符串, 空字符串表示无运行中工作流
"""
KEY_WORKFLOW_CURRENT_ID = "workflow.current_id"

"""
当前运行中的工作流名称
:type str
:values 工作流名称
"""
KEY_WORKFLOW_CURRENT_NAME = "workflow.current_name"

"""
当前正在执行的步骤ID
:type str
:values 步骤ID字符串
"""
KEY_WORKFLOW_CURRENT_STEP = "workflow.current_step"

"""
当前工作流已完成的步骤数
:type int
:values >= 0
"""
KEY_WORKFLOW_STEPS_COMPLETED = "workflow.steps_completed"

"""
当前工作流的总步骤数
:type int
:values >= 0
"""
KEY_WORKFLOW_STEPS_TOTAL = "workflow.steps_total"

"""
当前工作流的状态
:type str
:values idle / running / completed / failed / aborted
"""
KEY_WORKFLOW_STATUS = "workflow.status"

"""
已注册的工作流总数
:type int
:values >= 0
"""
KEY_WORKFLOW_REGISTERED_COUNT = "workflow.registered_count"

"""
工作流执行历史计数
:type int
:values >= 0
"""
KEY_WORKFLOW_EXECUTION_COUNT = "workflow.execution_count"
