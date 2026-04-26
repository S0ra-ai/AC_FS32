'''
:brief 工作流引擎 - 事件驱动的任务流编排
:desc
    WorkflowEngine 提供基于 JSON 定义的工作流编排能力。
    支持 DAG 依赖解析、多种步骤类型、超时处理和实时状态跟踪。
    通过 EventBus 与系统其他组件交互, 通过 StateStore 共享运行状态。

:author k1d
:date 2026/03/21
:version 1.0.0
:history
    1.0.0 - 2026/03/21
        :brief 初始版本 - 工作流定义/DAG/执行/状态机
'''
import json
import logging
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)


# ============ 数据结构 ============

@dataclass
class WorkflowStep:
    '''
    :brief 工作流步骤定义
    '''
    id: str = ""
    type: str = ""
    depends_on: List[str] = field(default_factory=list)
    # publish_event
    event_type: str = ""
    params: Dict[str, Any] = field(default_factory=dict)
    # wait_event
    filter: Dict[str, Any] = field(default_factory=dict)
    timeout: float = 30.0
    # check_state
    key: str = ""
    expect: Any = None
    on_fail: str = "abort"
    fail_message: str = ""
    # module_action
    action: str = ""
    module: str = ""
    # delay
    duration: float = 0.0
    # tts_notify
    text: str = ""


@dataclass
class WorkflowDefinition:
    '''
    :brief 工作流定义
    '''
    id: str = ""
    name: str = ""
    description: str = ""
    trigger: str = ""
    category: str = "general"
    steps: List[WorkflowStep] = field(default_factory=list)


class StepStatus:
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    TIMEOUT = "timeout"


class WorkflowStatus:
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ABORTED = "aborted"


# ============ 工作流引擎 ============

class WorkflowEngine:
    '''
    :brief 工作流引擎
    :desc
        负责加载、验证、执行工作流定义。
        通过 EventBus 发布/订阅事件完成步骤, 通过 StateStore 共享运行状态。
        同一时刻只允许运行一个工作流, 避免资源冲突。
    '''

    def __init__(self, event_bus, state_store, submodule_registry=None):
        '''
        :brief 初始化工作流引擎
        :param event_bus: EventBus 实例
        :param state_store: StateStore 实例
        :param submodule_registry: 子模块注册表 {name: SubModule}
        '''
        self._event_bus = event_bus
        self._state_store = state_store
        self._submodule_registry = submodule_registry or {}

        # 工作流定义注册表
        self._workflows: Dict[str, WorkflowDefinition] = {}

        # 运行时状态
        self._current_workflow: Optional[WorkflowDefinition] = None
        self._current_status = WorkflowStatus.IDLE
        self._step_statuses: Dict[str, str] = {}
        self._execution_thread: Optional[threading.Thread] = None
        self._abort_flag = threading.Event()
        self._wait_event_received = threading.Event()
        self._wait_event_data: Optional[Any] = None
        self._lock = threading.Lock()
        self._execution_count = 0
        self._execution_log: List[Dict[str, Any]] = []

        # 订阅工作流控制事件
        from core.pub.event.workflow import (
            WorkflowExecuteRequestEvent,
            WorkflowAbortRequestEvent,
        )
        self._event_bus.subscribe(WorkflowExecuteRequestEvent, self._on_execute_request)
        self._event_bus.subscribe(WorkflowAbortRequestEvent, self._on_abort_request)

        self._initialized = False
        logger.info("[Workflow] WorkflowEngine initialized")

    def initialize(self):
        '''
        :brief 初始化状态键
        '''
        from core.pub.states.workflow import (
            KEY_WORKFLOW_INITIALIZED, KEY_WORKFLOW_RUNNING,
            KEY_WORKFLOW_CURRENT_ID, KEY_WORKFLOW_CURRENT_NAME,
            KEY_WORKFLOW_CURRENT_STEP, KEY_WORKFLOW_STEPS_COMPLETED,
            KEY_WORKFLOW_STEPS_TOTAL, KEY_WORKFLOW_STATUS,
            KEY_WORKFLOW_REGISTERED_COUNT, KEY_WORKFLOW_EXECUTION_COUNT,
        )
        self._state_store.set(KEY_WORKFLOW_INITIALIZED, True)
        self._state_store.set(KEY_WORKFLOW_RUNNING, False)
        self._state_store.set(KEY_WORKFLOW_CURRENT_ID, "")
        self._state_store.set(KEY_WORKFLOW_CURRENT_NAME, "")
        self._state_store.set(KEY_WORKFLOW_CURRENT_STEP, "")
        self._state_store.set(KEY_WORKFLOW_STEPS_COMPLETED, 0)
        self._state_store.set(KEY_WORKFLOW_STEPS_TOTAL, 0)
        self._state_store.set(KEY_WORKFLOW_STATUS, WorkflowStatus.IDLE)
        self._state_store.set(KEY_WORKFLOW_REGISTERED_COUNT, len(self._workflows))
        self._state_store.set(KEY_WORKFLOW_EXECUTION_COUNT, 0)
        self._initialized = True

    # ============ 工作流加载 ============

    def load_from_file(self, filepath: str) -> int:
        '''
        :brief 从 JSON 文件加载工作流定义
        :param filepath: workflows.json 路径
        :return 加载的工作流数量
        '''
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)

            workflows = data.get("workflows", [])
            count = 0
            for wf_data in workflows:
                wf = self._parse_workflow(wf_data)
                if wf and self._validate_workflow(wf):
                    self._workflows[wf.id] = wf
                    count += 1
                    logger.debug(f"[Workflow] Loaded: {wf.id} ({wf.name})")

            if self._initialized:
                from core.pub.states.workflow import KEY_WORKFLOW_REGISTERED_COUNT
                self._state_store.set(KEY_WORKFLOW_REGISTERED_COUNT, len(self._workflows))

            logger.info(f"[Workflow] Loaded {count} workflows from {filepath}")
            return count
        except FileNotFoundError:
            logger.warning(f"[Workflow] Workflow file not found: {filepath}")
            return 0
        except json.JSONDecodeError as e:
            logger.error(f"[Workflow] Invalid JSON in {filepath}: {e}")
            return 0
        except Exception as e:
            logger.error(f"[Workflow] Failed to load workflows: {e}")
            return 0

    def _parse_workflow(self, data: Dict) -> Optional[WorkflowDefinition]:
        '''
        :brief 解析单个工作流定义
        '''
        try:
            steps = []
            for s in data.get("steps", []):
                step = WorkflowStep(
                    id=s.get("id", ""),
                    type=s.get("type", ""),
                    depends_on=s.get("depends_on", []),
                    event_type=s.get("event_type", ""),
                    params=s.get("params", {}),
                    filter=s.get("filter", {}),
                    timeout=s.get("timeout", 30.0),
                    key=s.get("key", ""),
                    expect=s.get("expect"),
                    on_fail=s.get("on_fail", "abort"),
                    fail_message=s.get("fail_message", ""),
                    action=s.get("action", ""),
                    module=s.get("module", ""),
                    duration=s.get("duration", 0.0),
                    text=s.get("text", ""),
                )
                steps.append(step)

            return WorkflowDefinition(
                id=data.get("id", ""),
                name=data.get("name", ""),
                description=data.get("description", ""),
                trigger=data.get("trigger", ""),
                category=data.get("category", "general"),
                steps=steps,
            )
        except Exception as e:
            logger.error(f"[Workflow] Failed to parse workflow: {e}")
            return None

    def _validate_workflow(self, wf: WorkflowDefinition) -> bool:
        '''
        :brief 验证工作流定义有效性
        '''
        if not wf.id:
            logger.error("[Workflow] Workflow missing 'id'")
            return False
        if not wf.steps:
            logger.error(f"[Workflow] Workflow '{wf.id}' has no steps")
            return False

        step_ids = {s.id for s in wf.steps}
        for step in wf.steps:
            if not step.id:
                logger.error(f"[Workflow] Step in '{wf.id}' missing 'id'")
                return False
            if step.type not in ("publish_event", "wait_event", "check_state",
                                  "module_action", "delay", "tts_notify"):
                logger.error(f"[Workflow] Step '{step.id}' has invalid type: {step.type}")
                return False
            for dep in step.depends_on:
                if dep not in step_ids:
                    logger.error(f"[Workflow] Step '{step.id}' depends on unknown step: {dep}")
                    return False

        # DAG 环检测
        if self._has_cycle(wf.steps):
            logger.error(f"[Workflow] Workflow '{wf.id}' has circular dependencies")
            return False

        return True

    def _has_cycle(self, steps: List[WorkflowStep]) -> bool:
        '''
        :brief DAG 环检测 (DFS)
        '''
        graph = {s.id: s.depends_on for s in steps}
        visited = set()
        rec_stack = set()

        def dfs(node):
            visited.add(node)
            rec_stack.add(node)
            for dep in graph.get(node, []):
                if dep not in visited:
                    if dfs(dep):
                        return True
                elif dep in rec_stack:
                    return True
            rec_stack.discard(node)
            return False

        for step_id in graph:
            if step_id not in visited:
                if dfs(step_id):
                    return True
        return False

    # ============ 工作流查询 ============

    def get_workflows(self) -> List[Dict[str, Any]]:
        '''
        :brief 获取所有注册的工作流摘要
        '''
        result = []
        for wf in self._workflows.values():
            result.append({
                "id": wf.id,
                "name": wf.name,
                "description": wf.description,
                "trigger": wf.trigger,
                "category": wf.category,
                "step_count": len(wf.steps),
            })
        return result

    def get_workflow_detail(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        '''
        :brief 获取工作流详情 (包含步骤)
        '''
        wf = self._workflows.get(workflow_id)
        if not wf:
            return None

        steps = []
        for s in wf.steps:
            step_info = {
                "id": s.id,
                "type": s.type,
                "depends_on": s.depends_on,
            }
            if s.event_type:
                step_info["event_type"] = s.event_type
            if s.params:
                step_info["params"] = s.params
            if s.filter:
                step_info["filter"] = s.filter
            if s.key:
                step_info["key"] = s.key
                step_info["expect"] = s.expect
            if s.module:
                step_info["module"] = s.module
                step_info["action"] = s.action
            if s.duration:
                step_info["duration"] = s.duration
            if s.text:
                step_info["text"] = s.text
            if s.timeout != 30.0:
                step_info["timeout"] = s.timeout
            if s.on_fail != "abort":
                step_info["on_fail"] = s.on_fail
            if s.fail_message:
                step_info["fail_message"] = s.fail_message
            steps.append(step_info)

        return {
            "id": wf.id,
            "name": wf.name,
            "description": wf.description,
            "trigger": wf.trigger,
            "category": wf.category,
            "steps": steps,
        }

    def get_running_status(self) -> Dict[str, Any]:
        '''
        :brief 获取当前运行状态
        '''
        with self._lock:
            if not self._current_workflow:
                return {
                    "status": WorkflowStatus.IDLE,
                    "workflow_id": None,
                    "workflow_name": None,
                    "steps": {},
                    "log": [],
                }

            return {
                "status": self._current_status,
                "workflow_id": self._current_workflow.id,
                "workflow_name": self._current_workflow.name,
                "steps": dict(self._step_statuses),
                "log": list(self._execution_log[-50:]),
            }

    # ============ 工作流执行 ============

    def execute(self, workflow_id: str, trigger: str = "manual",
                params_override: Dict[str, Any] = None) -> Tuple[bool, str]:
        '''
        :brief 执行工作流
        :param workflow_id: 工作流ID
        :param trigger: 触发方式
        :param params_override: 参数覆盖
        :return (成功, 消息)
        '''
        with self._lock:
            if self._current_status == WorkflowStatus.RUNNING:
                return False, f"Workflow '{self._current_workflow.id}' is already running"

            wf = self._workflows.get(workflow_id)
            if not wf:
                return False, f"Workflow '{workflow_id}' not found"

            self._current_workflow = wf
            self._current_status = WorkflowStatus.RUNNING
            self._step_statuses = {s.id: StepStatus.PENDING for s in wf.steps}
            self._abort_flag.clear()
            self._execution_log = []

        # 更新 StateStore
        self._update_state(wf, WorkflowStatus.RUNNING)

        # 发布启动事件
        from core.pub.event.workflow import WorkflowStartedEvent
        self._event_bus.publish(WorkflowStartedEvent(
            source="workflow_engine",
            workflow_id=wf.id,
            workflow_name=wf.name,
            total_steps=len(wf.steps),
            trigger=trigger,
        ))

        self._log(f"Starting workflow: {wf.name} ({wf.id})")

        # 在后台线程执行
        self._execution_thread = threading.Thread(
            target=self._execute_workflow,
            args=(wf, params_override or {}),
            daemon=True,
            name=f"workflow-{wf.id}",
        )
        self._execution_thread.start()

        return True, f"Workflow '{wf.name}' started"

    def abort(self, reason: str = "user") -> Tuple[bool, str]:
        '''
        :brief 中止当前运行的工作流
        '''
        with self._lock:
            if self._current_status != WorkflowStatus.RUNNING:
                return False, "No workflow is running"
            wf_id = self._current_workflow.id

        self._abort_flag.set()
        self._wait_event_received.set()

        self._log(f"Abort requested: {reason}")

        # 等待执行线程结束 (最多3秒)
        if self._execution_thread and self._execution_thread.is_alive():
            self._execution_thread.join(timeout=3.0)

        return True, f"Workflow '{wf_id}' abort requested"

    def _execute_workflow(self, wf: WorkflowDefinition, params_override: Dict):
        '''
        :brief 工作流执行主循环 (在后台线程中运行)
        '''
        start_time = time.time()
        completed_steps: Set[str] = set()

        try:
            # 拓扑排序执行
            while True:
                if self._abort_flag.is_set():
                    self._finish_workflow(wf, WorkflowStatus.ABORTED,
                                          start_time, len(completed_steps))
                    return

                # 找到可执行的步骤 (所有依赖已完成)
                ready_steps = []
                all_done = True
                for step in wf.steps:
                    status = self._step_statuses.get(step.id)
                    if status == StepStatus.PENDING:
                        all_done = False
                        deps_met = all(
                            self._step_statuses.get(d) in (StepStatus.COMPLETED, StepStatus.SKIPPED)
                            for d in step.depends_on
                        )
                        if deps_met:
                            ready_steps.append(step)
                    elif status in (StepStatus.RUNNING,):
                        all_done = False

                if all_done:
                    self._finish_workflow(wf, WorkflowStatus.COMPLETED,
                                          start_time, len(completed_steps))
                    return

                if not ready_steps:
                    # 无可执行步骤但未完成 = 死锁或全部失败
                    has_failed = any(
                        s in (StepStatus.FAILED, StepStatus.TIMEOUT)
                        for s in self._step_statuses.values()
                    )
                    if has_failed:
                        self._finish_workflow(wf, WorkflowStatus.FAILED,
                                              start_time, len(completed_steps))
                        return
                    time.sleep(0.1)
                    continue

                # 顺序执行就绪步骤 (单工作流模式, 一次执行一个)
                for step in ready_steps:
                    if self._abort_flag.is_set():
                        self._finish_workflow(wf, WorkflowStatus.ABORTED,
                                              start_time, len(completed_steps))
                        return

                    success = self._execute_step(wf, step)
                    if success:
                        completed_steps.add(step.id)
                    elif step.on_fail == "abort":
                        self._finish_workflow(wf, WorkflowStatus.FAILED,
                                              start_time, len(completed_steps))
                        return
                    # on_fail == "skip": 继续执行

        except Exception as e:
            logger.exception(f"[Workflow] Unexpected error in workflow '{wf.id}': {e}")
            self._log(f"Unexpected error: {e}")
            self._finish_workflow(wf, WorkflowStatus.FAILED,
                                  start_time, len(completed_steps))

    def _execute_step(self, wf: WorkflowDefinition, step: WorkflowStep) -> bool:
        '''
        :brief 执行单个步骤
        :return True=成功, False=失败
        '''
        step_start = time.time()

        self._step_statuses[step.id] = StepStatus.RUNNING
        self._publish_step_event(wf, step, StepStatus.RUNNING, 0)
        self._log(f"Step [{step.id}] ({step.type}) started")

        # 更新当前步骤
        from core.pub.states.workflow import KEY_WORKFLOW_CURRENT_STEP
        self._state_store.set(KEY_WORKFLOW_CURRENT_STEP, step.id)

        try:
            if step.type == "publish_event":
                success = self._exec_publish_event(step)
            elif step.type == "wait_event":
                success = self._exec_wait_event(step)
            elif step.type == "check_state":
                success = self._exec_check_state(step)
            elif step.type == "module_action":
                success = self._exec_module_action(step)
            elif step.type == "delay":
                success = self._exec_delay(step)
            elif step.type == "tts_notify":
                success = self._exec_tts_notify(step)
            else:
                self._log(f"Step [{step.id}] unknown type: {step.type}")
                success = False

            elapsed = (time.time() - step_start) * 1000
            if success:
                self._step_statuses[step.id] = StepStatus.COMPLETED
                self._publish_step_event(wf, step, StepStatus.COMPLETED, elapsed)
                self._log(f"Step [{step.id}] completed ({elapsed:.0f}ms)")

                from core.pub.states.workflow import KEY_WORKFLOW_STEPS_COMPLETED
                completed = self._state_store.get(KEY_WORKFLOW_STEPS_COMPLETED, 0)
                self._state_store.set(KEY_WORKFLOW_STEPS_COMPLETED, completed + 1)
            else:
                status = StepStatus.FAILED
                self._step_statuses[step.id] = status
                self._publish_step_event(wf, step, status, elapsed,
                                          detail=step.fail_message or "Step failed")
                self._log(f"Step [{step.id}] failed ({elapsed:.0f}ms)")

            return success

        except Exception as e:
            elapsed = (time.time() - step_start) * 1000
            self._step_statuses[step.id] = StepStatus.FAILED
            self._publish_step_event(wf, step, StepStatus.FAILED, elapsed, str(e))
            self._log(f"Step [{step.id}] error: {e}")
            logger.exception(f"[Workflow] Step '{step.id}' exception: {e}")
            return False

    # ============ 步骤执行器 ============

    def _exec_publish_event(self, step: WorkflowStep) -> bool:
        '''
        :brief 发布事件步骤
        '''
        event_cls = self._event_bus.find_event_class(step.event_type)
        if not event_cls:
            self._log(f"Event type not found: {step.event_type}")
            return False

        try:
            event = event_cls(source="workflow_engine", **step.params)
            self._event_bus.publish(event)
            try:
                from core.pub.event.runtime import RuntimeActionResultEvent, STATUS_ACCEPTED
                self._event_bus.publish(RuntimeActionResultEvent(
                    source="workflow_engine",
                    domain="workflow",
                    op=step.event_type,
                    status=STATUS_ACCEPTED,
                    message="Workflow event published; explicit observation/result still required for product success",
                    observation={"step_type": step.type},
                ))
            except Exception as e:
                self._log(f"Failed to publish runtime accepted result for {step.event_type}: {e}")
            return True
        except Exception as e:
            self._log(f"Failed to publish {step.event_type}: {e}")
            return False

    def _exec_wait_event(self, step: WorkflowStep) -> bool:
        '''
        :brief 等待事件步骤
        '''
        event_cls = self._event_bus.find_event_class(step.event_type)
        if not event_cls:
            self._log(f"Event type not found: {step.event_type}")
            return False

        self._wait_event_received.clear()
        self._wait_event_data = None

        def on_event(event):
            # 检查过滤条件
            if step.filter:
                for key, expected in step.filter.items():
                    actual = getattr(event, key, None)
                    if actual != expected:
                        return
            self._wait_event_data = event
            self._wait_event_received.set()

        self._event_bus.subscribe(event_cls, on_event)
        try:
            received = self._wait_event_received.wait(timeout=step.timeout)
            if not received:
                if self._abort_flag.is_set():
                    return False
                self._step_statuses[step.id] = StepStatus.TIMEOUT
                self._log(f"Wait timeout for {step.event_type} ({step.timeout}s)")
                return False
            return True
        finally:
            self._event_bus.unsubscribe(event_cls, on_event)

    def _exec_check_state(self, step: WorkflowStep) -> bool:
        '''
        :brief 检查状态步骤
        '''
        actual = self._state_store.get(step.key)
        if actual == step.expect:
            return True
        self._log(f"State check failed: {step.key} = {actual}, expected {step.expect}")
        if step.on_fail == "skip":
            self._step_statuses[step.id] = StepStatus.SKIPPED
        return False

    def _exec_module_action(self, step: WorkflowStep) -> bool:
        '''
        :brief 模块操作步骤 (start/stop/reload)
        '''
        module = self._submodule_registry.get(step.module)
        if module is None:
            self._log(f"Module not found: {step.module}")
            return False

        try:
            if step.action == "start":
                if hasattr(module, 'initialize'):
                    module.initialize()
                    return True
            elif step.action == "stop":
                if hasattr(module, 'shutdown'):
                    module.shutdown()
                    return True
            elif step.action == "reload":
                if hasattr(module, 'restart'):
                    module.restart()
                    return True
            else:
                self._log(f"Unknown action: {step.action}")
                return False
        except Exception as e:
            self._log(f"Module action failed: {step.module}.{step.action} - {e}")
            return False
        return False

    def _exec_delay(self, step: WorkflowStep) -> bool:
        '''
        :brief 延时步骤
        '''
        remaining = step.duration
        while remaining > 0 and not self._abort_flag.is_set():
            sleep_time = min(remaining, 0.1)
            time.sleep(sleep_time)
            remaining -= sleep_time
        return not self._abort_flag.is_set()

    def _exec_tts_notify(self, step: WorkflowStep) -> bool:
        '''
        :brief TTS 通知步骤 (发布 TTSRequestEvent)
        '''
        tts_event_cls = self._event_bus.find_event_class("TTSRequestEvent")
        if not tts_event_cls:
            self._log("TTSRequestEvent not found, skipping TTS notify")
            return True

        try:
            event = tts_event_cls(source="workflow_engine", text=step.text)
            self._event_bus.publish(event)
            return True
        except Exception as e:
            self._log(f"TTS notify failed: {e}")
            return True

    # ============ 辅助方法 ============

    def _finish_workflow(self, wf: WorkflowDefinition, status: str,
                          start_time: float, completed_count: int):
        '''
        :brief 结束工作流并发布完成/错误/中止事件
        '''
        elapsed = (time.time() - start_time) * 1000

        with self._lock:
            self._current_status = status

        self._update_state(wf, status)
        self._log(f"Workflow finished: {status} ({elapsed:.0f}ms, {completed_count}/{len(wf.steps)} steps)")

        from core.pub.event.workflow import (
            WorkflowCompletedEvent, WorkflowErrorEvent, WorkflowAbortedEvent,
        )

        if status == WorkflowStatus.COMPLETED:
            self._event_bus.publish(WorkflowCompletedEvent(
                source="workflow_engine",
                workflow_id=wf.id,
                workflow_name=wf.name,
                total_elapsed_ms=elapsed,
                steps_completed=completed_count,
                steps_total=len(wf.steps),
            ))
        elif status == WorkflowStatus.FAILED:
            failed_steps = [
                sid for sid, st in self._step_statuses.items()
                if st in (StepStatus.FAILED, StepStatus.TIMEOUT)
            ]
            self._event_bus.publish(WorkflowErrorEvent(
                source="workflow_engine",
                workflow_id=wf.id,
                workflow_name=wf.name,
                step_id=failed_steps[0] if failed_steps else "",
                error_type="step_failed",
                message=f"Workflow failed at step(s): {', '.join(failed_steps)}",
            ))
        elif status == WorkflowStatus.ABORTED:
            current_step = self._state_store.get(
                "workflow.current_step", "")
            self._event_bus.publish(WorkflowAbortedEvent(
                source="workflow_engine",
                workflow_id=wf.id,
                workflow_name=wf.name,
                reason="user",
                aborted_at_step=current_step,
            ))

        self._execution_count += 1
        from core.pub.states.workflow import KEY_WORKFLOW_EXECUTION_COUNT
        self._state_store.set(KEY_WORKFLOW_EXECUTION_COUNT, self._execution_count)

        with self._lock:
            self._current_workflow = None
            self._current_status = WorkflowStatus.IDLE

    def _update_state(self, wf: WorkflowDefinition, status: str):
        '''
        :brief 更新 StateStore 中的工作流状态
        '''
        from core.pub.states.workflow import (
            KEY_WORKFLOW_RUNNING, KEY_WORKFLOW_CURRENT_ID,
            KEY_WORKFLOW_CURRENT_NAME, KEY_WORKFLOW_STATUS,
            KEY_WORKFLOW_STEPS_COMPLETED, KEY_WORKFLOW_STEPS_TOTAL,
        )
        running = status == WorkflowStatus.RUNNING
        self._state_store.set(KEY_WORKFLOW_RUNNING, running)
        self._state_store.set(KEY_WORKFLOW_CURRENT_ID, wf.id if running else "")
        self._state_store.set(KEY_WORKFLOW_CURRENT_NAME, wf.name if running else "")
        self._state_store.set(KEY_WORKFLOW_STATUS, status)
        if running:
            self._state_store.set(KEY_WORKFLOW_STEPS_COMPLETED, 0)
            self._state_store.set(KEY_WORKFLOW_STEPS_TOTAL, len(wf.steps))

    def _publish_step_event(self, wf: WorkflowDefinition, step: WorkflowStep,
                             status: str, elapsed_ms: float, detail: str = ""):
        '''
        :brief 发布步骤状态事件
        '''
        from core.pub.event.workflow import WorkflowStepEvent
        step_index = next(
            (i for i, s in enumerate(wf.steps) if s.id == step.id), 0
        )
        self._event_bus.publish(WorkflowStepEvent(
            source="workflow_engine",
            workflow_id=wf.id,
            workflow_name=wf.name,
            step_id=step.id,
            step_type=step.type,
            step_index=step_index,
            status=status,
            detail=detail,
            elapsed_ms=elapsed_ms,
        ))

    def _log(self, message: str):
        '''
        :brief 添加执行日志条目
        '''
        entry = {
            "timestamp": time.time(),
            "message": message,
        }
        self._execution_log.append(entry)
        if len(self._execution_log) > 200:
            self._execution_log = self._execution_log[-100:]
        logger.info(f"[Workflow] {message}")

    # ============ 事件处理 ============

    def _on_execute_request(self, event):
        '''
        :brief 处理工作流执行请求事件
        '''
        success, msg = self.execute(
            event.workflow_id,
            trigger=event.trigger,
            params_override=event.params_override,
        )
        if not success:
            logger.warning(f"[Workflow] Execute request failed: {msg}")

    def _on_abort_request(self, event):
        '''
        :brief 处理工作流中止请求事件
        '''
        success, msg = self.abort(reason=event.reason)
        if not success:
            logger.warning(f"[Workflow] Abort request failed: {msg}")

    def shutdown(self):
        '''
        :brief 关闭工作流引擎
        '''
        if self._current_status == WorkflowStatus.RUNNING:
            self.abort(reason="shutdown")
        logger.info("[Workflow] WorkflowEngine shutdown")
