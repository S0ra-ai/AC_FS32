'''
:brief 公共事件导出
:desc 统一导出所有公共事件类

:author k1d
:date 2026/01/04
:version 1.1.0
:history
    1.1.0 - 2026/03/18
        :brief 添加视觉、导航、AI 事件
    1.0.0 - 2026/01/04
        :brief 初始版本
'''
from .hardware import (
    HardwareControlEvent,
    VideoStreamControlEvent,
    AudioInputStreamControlEvent,
    AudioOutputStreamControlEvent,
    LidarStreamControlEvent
)
from .errors import (
    BaseErrorEvent,
    SubsystemErrorEvent,
    FatalSubsystemErrorEvent,
    ControllerErrorEvent,
    ExternalErrorEvent,
)
from .lifecycle import (
    SystemLifecycleEvent,
    SystemStartingEvent,
    SystemStartedEvent,
    SystemModeChangeEvent,
    ConnectivityHeartbeatEvent,
    ConnectivityStatusEvent,
    OfflineBufferFlushEvent,
    SystemStoppingEvent,
    SystemStoppedEvent,
    SystemRestartingEvent,
    SystemRestartedEvent,
    SystemShutdownRequestEvent,
    # 子模块生命周期事件
    SubmoduleLifecycleEvent,
    SubmoduleReloadRequestEvent,
    SubmoduleReloadingEvent,
    SubmoduleReloadedEvent,
    SubmoduleStartedEvent,
    SubmoduleStoppedEvent,
    SubmoduleErrorEvent,
)
from .vision import (
    TrackingStartEvent,
    TrackingResultEvent,
    TrackingLostEvent,
    TrackingStopEvent,
    DetectionResultEvent,
    GestureDetectedEvent,
)
from .navigation import (
    LidarScanEvent,
    ObstacleDetectedEvent,
    ObstacleClearedEvent,
    GoalPoseEvent,
    NavigationStatusEvent,
    MapUpdateEvent,
)
from .localization import (
    LocalizationPoseEvent,
    LocalizationQualityEvent,
)
from .ai import (
    AgentRequestEvent,
    AgentResponseEvent,
    AgentActionEvent,
)
from .behavior import (
    FollowStartEvent,
    FollowStopEvent,
    FollowStatusEvent,
)
from .workflow import (
    WorkflowEvent,
    WorkflowStartedEvent,
    WorkflowStepEvent,
    WorkflowCompletedEvent,
    WorkflowErrorEvent,
    WorkflowAbortedEvent,
    WorkflowExecuteRequestEvent,
    WorkflowAbortRequestEvent,
)
from .runtime import (
    STATUS_ACCEPTED,
    STATUS_RUNNING,
    STATUS_SUCCEEDED,
    STATUS_FAILED,
    STATUS_REJECTED,
    STATUS_TIMEOUT,
    STATUS_ABORTED,
    STATUS_SUPERSEDED,
    RuntimeMetadataEvent,
    RuntimeCommandEvent,
    RuntimeActionResultEvent,
    RuntimeObservationEvent,
    RuntimeTraceEvent,
    RuntimeHandlerSlowEvent,
    RuntimeQueueStatusEvent,
)
from .semantic import (
    PLAN_STATUS_PREVIEW,
    PLAN_STATUS_ACCEPTED,
    PLAN_STATUS_REJECTED,
    PLAN_STATUS_RUNNING,
    PLAN_STATUS_SUCCEEDED,
    PLAN_STATUS_FAILED,
    PLAN_STATUS_ABORTED,
    SemanticRequestEvent,
    PlanCandidateEvent,
    PlanAcceptedEvent,
    PlanRejectedEvent,
    PlanStepStartedEvent,
    PlanStepFinishedEvent,
    PlanFinishedEvent,
    PlanAbortEvent,
    PlanTraceEvent,
)
<<<<<<< HEAD
from .remote_rescue import (
    RemoteRescueCommandEvent,
    RemoteRescueResultEvent,
=======
from .resource import (
    ResourceSnapshotEvent,
    ResourceWarningEvent,
    ResourceActionEvent,
    ResourceReturnHomeRequestEvent,
>>>>>>> origin/feature/zhixun-res-07-resource-guard
)
from .telemetry import (
    RobotPoseTelemetryEvent,
    RobotBatteryTelemetryEvent,
    RobotImuTelemetryEvent,
    RobotHealthTelemetryEvent,
    CameraStreamTelemetryEvent,
    LidarSummaryTelemetryEvent,
    MapSummaryTelemetryEvent,
    ActionSummaryTelemetryEvent,
    ControlInputTelemetryEvent,
)

__all__ = [
    'HardwareControlEvent',
    'VideoStreamControlEvent',
    'AudioInputStreamControlEvent',
    'AudioOutputStreamControlEvent',
    'LidarStreamControlEvent',
    'BaseErrorEvent',
    'SubsystemErrorEvent',
    'FatalSubsystemErrorEvent',
    'ControllerErrorEvent',
    'ExternalErrorEvent',
    'SystemLifecycleEvent',
    'SystemStartingEvent',
    'SystemStartedEvent',
    'SystemModeChangeEvent',
    'ConnectivityHeartbeatEvent',
    'ConnectivityStatusEvent',
    'OfflineBufferFlushEvent',
    'SystemStoppingEvent',
    'SystemStoppedEvent',
    'SystemRestartingEvent',
    'SystemRestartedEvent',
    'SystemShutdownRequestEvent',
    # 子模块生命周期事件
    'SubmoduleLifecycleEvent',
    'SubmoduleReloadRequestEvent',
    'SubmoduleReloadingEvent',
    'SubmoduleReloadedEvent',
    'SubmoduleStartedEvent',
    'SubmoduleStoppedEvent',
    'SubmoduleErrorEvent',
    # 视觉事件
    'TrackingStartEvent',
    'TrackingResultEvent',
    'TrackingLostEvent',
    'TrackingStopEvent',
    'DetectionResultEvent',
    'GestureDetectedEvent',
    # 导航事件
    'LidarScanEvent',
    'ObstacleDetectedEvent',
    'ObstacleClearedEvent',
    'GoalPoseEvent',
    'NavigationStatusEvent',
    'MapUpdateEvent',
    'LocalizationPoseEvent',
    'LocalizationQualityEvent',
    # AI 事件
    'AgentRequestEvent',
    'AgentResponseEvent',
    'AgentActionEvent',
    # 行为事件
    'FollowStartEvent',
    'FollowStopEvent',
    'FollowStatusEvent',
    # 工作流事件
    'WorkflowEvent',
    'WorkflowStartedEvent',
    'WorkflowStepEvent',
    'WorkflowCompletedEvent',
    'WorkflowErrorEvent',
    'WorkflowAbortedEvent',
    'WorkflowExecuteRequestEvent',
    'WorkflowAbortRequestEvent',
    'STATUS_ACCEPTED',
    'STATUS_RUNNING',
    'STATUS_SUCCEEDED',
    'STATUS_FAILED',
    'STATUS_REJECTED',
    'STATUS_TIMEOUT',
    'STATUS_ABORTED',
    'STATUS_SUPERSEDED',
    'RuntimeMetadataEvent',
    'RuntimeCommandEvent',
    'RuntimeActionResultEvent',
    'RuntimeObservationEvent',
    'RuntimeTraceEvent',
    'RuntimeHandlerSlowEvent',
    'RuntimeQueueStatusEvent',
    'ResourceSnapshotEvent',
    'ResourceWarningEvent',
    'ResourceActionEvent',
    'ResourceReturnHomeRequestEvent',
    'PLAN_STATUS_PREVIEW',
    'PLAN_STATUS_ACCEPTED',
    'PLAN_STATUS_REJECTED',
    'PLAN_STATUS_RUNNING',
    'PLAN_STATUS_SUCCEEDED',
    'PLAN_STATUS_FAILED',
    'PLAN_STATUS_ABORTED',
    'SemanticRequestEvent',
    'PlanCandidateEvent',
    'PlanAcceptedEvent',
    'PlanRejectedEvent',
    'PlanStepStartedEvent',
    'PlanStepFinishedEvent',
    'PlanFinishedEvent',
    'PlanAbortEvent',
    'PlanTraceEvent',
    'RobotPoseTelemetryEvent',
    'RobotBatteryTelemetryEvent',
    'RobotImuTelemetryEvent',
    'RobotHealthTelemetryEvent',
    'CameraStreamTelemetryEvent',
    'LidarSummaryTelemetryEvent',
    'MapSummaryTelemetryEvent',
    'ActionSummaryTelemetryEvent',
    'ControlInputTelemetryEvent',
    'RemoteRescueCommandEvent',
    'RemoteRescueResultEvent',
]
