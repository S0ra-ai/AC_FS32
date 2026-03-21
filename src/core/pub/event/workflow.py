'''
:brief 工作流引擎相关事件
:desc 定义工作流的生命周期事件, 用于工作流状态变更通知和步骤执行跟踪

:author k1d
:date 2026/03/21
:version 1.0.0
:history
    1.0.0 - 2026/03/21
        :brief 初始版本
'''
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from core.EventBus import Event


@dataclass
class WorkflowEvent(Event):
    '''工作流基础事件'''
    workflow_id: str = ""
    workflow_name: str = ""


@dataclass
class WorkflowStartedEvent(WorkflowEvent):
    '''工作流启动事件

    :param total_steps: 工作流总步骤数
    :param trigger: 触发方式 (manual/voice/api)
    '''
    total_steps: int = 0
    trigger: str = "manual"


@dataclass
class WorkflowStepEvent(WorkflowEvent):
    '''工作流步骤状态变更事件

    :param step_id: 步骤ID
    :param step_type: 步骤类型 (publish_event/wait_event/check_state/module_action/delay/tts_notify)
    :param step_index: 步骤序号 (从0开始)
    :param status: 步骤状态 (running/completed/failed/skipped/timeout)
    :param detail: 状态详情
    :param elapsed_ms: 步骤耗时 (毫秒)
    '''
    step_id: str = ""
    step_type: str = ""
    step_index: int = 0
    status: str = "running"
    detail: str = ""
    elapsed_ms: float = 0.0


@dataclass
class WorkflowCompletedEvent(WorkflowEvent):
    '''工作流完成事件

    :param total_elapsed_ms: 工作流总耗时 (毫秒)
    :param steps_completed: 已完成步骤数
    :param steps_total: 总步骤数
    '''
    total_elapsed_ms: float = 0.0
    steps_completed: int = 0
    steps_total: int = 0


@dataclass
class WorkflowErrorEvent(WorkflowEvent):
    '''工作流错误事件

    :param step_id: 出错的步骤ID (空字符串表示全局错误)
    :param error_type: 错误类型 (step_failed/timeout/aborted/precondition_failed/invalid_definition)
    :param message: 错误消息
    '''
    step_id: str = ""
    error_type: str = ""
    message: str = ""


@dataclass
class WorkflowAbortedEvent(WorkflowEvent):
    '''工作流被中止事件

    :param reason: 中止原因 (user/timeout/error/conflict)
    :param aborted_at_step: 中止时正在执行的步骤ID
    '''
    reason: str = "user"
    aborted_at_step: str = ""


@dataclass
class WorkflowExecuteRequestEvent(Event):
    '''请求执行工作流事件 (外部触发)

    :param workflow_id: 要执行的工作流ID
    :param trigger: 触发方式 (manual/voice/api)
    :param params_override: 参数覆盖 (可选)
    '''
    workflow_id: str = ""
    trigger: str = "manual"
    params_override: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowAbortRequestEvent(Event):
    '''请求中止工作流事件 (外部触发)

    :param reason: 中止原因
    '''
    reason: str = "user"
