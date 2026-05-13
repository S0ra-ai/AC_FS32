import sys
import time
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.DataBuffer import DataBuffer
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.pub.event.semantic import (
    PLAN_STATUS_FAILED,
    PLAN_STATUS_SUCCEEDED,
    PlanAcceptedEvent,
    PlanCandidateEvent,
    PlanFinishedEvent,
    PlanStepFinishedEvent,
)
from core.pub.states.hal import KEY_HAL_MOTOR_DRIVER_AVAILABLE
from sub.controller.events import ChassisPresetActionCompleteEvent, ChassisPresetActionEvent
from sub.event_runtime import EventRuntimeModule
from sub.plan_executor import PlanExecutor


def test_plan_executor_dispatches_action_and_waits_for_observation():
    bus = EventBus()
    store = StateStore()
    store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, True)
    executor = PlanExecutor(bus, store, DataBuffer(), StreamChannel(name="test"))
    dispatched = []
    step_finished = []
    plan_finished = []

    def on_preset(event):
        dispatched.append(event)
        bus.publish(ChassisPresetActionCompleteEvent(source="controller", action=event.action, success=True))

    bus.subscribe(ChassisPresetActionEvent, on_preset)
    bus.subscribe(PlanStepFinishedEvent, step_finished.append)
    bus.subscribe(PlanFinishedEvent, plan_finished.append)

    executor.initialize(arbitration={"enabled": False})
    candidate = PlanCandidateEvent(
        source="test",
        trace_id="trace-plan",
        correlation_id="candidate-1",
        request_id="request-1",
        plan_id="plan-1",
        steps=[
            {
                "id": "step-1",
                "op": "move.forward",
                "params": {"speed": 0.1, "duration": 0.0},
            }
        ],
    )

    bus.publish(candidate)
    bus.publish(PlanAcceptedEvent(source="test", trace_id="trace-plan", plan_id="plan-1"))

    deadline = time.time() + 1.0
    while time.time() < deadline and not plan_finished:
        time.sleep(0.01)

    executor.shutdown()

    assert len(dispatched) == 1
    assert dispatched[0].action == "forward"
    assert step_finished[-1].status == "succeeded"
    assert step_finished[-1].observation["event_type"] == "ChassisPresetActionCompleteEvent"
    assert plan_finished[-1].status == PLAN_STATUS_SUCCEEDED


def test_plan_executor_does_not_turn_failed_observation_into_success():
    bus = EventBus()
    store = StateStore()
    store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, True)
    executor = PlanExecutor(bus, store, DataBuffer(), StreamChannel(name="test"))
    plan_finished = []

    def on_preset(event):
        bus.publish(ChassisPresetActionCompleteEvent(source="controller", action=event.action, success=False))

    bus.subscribe(ChassisPresetActionEvent, on_preset)
    bus.subscribe(PlanFinishedEvent, plan_finished.append)

    executor.initialize(arbitration={"enabled": False})
    bus.publish(
        PlanCandidateEvent(
            source="test",
            trace_id="trace-failed",
            request_id="request-failed",
            plan_id="plan-failed",
            steps=[{"id": "step-failed", "op": "move.forward", "params": {"speed": 0.1, "duration": 0.0}}],
        )
    )
    bus.publish(PlanAcceptedEvent(source="test", trace_id="trace-failed", plan_id="plan-failed"))

    deadline = time.time() + 1.0
    while time.time() < deadline and not plan_finished:
        time.sleep(0.01)

    executor.shutdown()

    assert plan_finished[-1].status == PLAN_STATUS_FAILED
    assert plan_finished[-1].failed_step_id == "step-failed"


def test_plan_executor_uses_event_runtime_arbitration_and_releases_owner():
    bus = EventBus()
    store = StateStore()
    store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, True)
    runtime = EventRuntimeModule(bus, store, DataBuffer(), StreamChannel(name="test"))
    executor = PlanExecutor(bus, store, DataBuffer(), StreamChannel(name="test"))
    plan_finished = []

    def on_preset(event):
        bus.publish(ChassisPresetActionCompleteEvent(source="controller", action=event.action, success=True))

    bus.subscribe(ChassisPresetActionEvent, on_preset)
    bus.subscribe(PlanFinishedEvent, plan_finished.append)

    runtime.initialize(trace={"enabled": False}, dispatcher={"enabled": False})
    executor.initialize()
    bus.publish(
        PlanCandidateEvent(
            source="test",
            trace_id="trace-arbitrated",
            request_id="request-arbitrated",
            plan_id="plan-arbitrated",
            steps=[{"id": "step-arbitrated", "op": "move.forward", "params": {"speed": 0.1, "duration": 0.0}}],
        )
    )
    bus.publish(PlanAcceptedEvent(source="test", trace_id="trace-arbitrated", plan_id="plan-arbitrated"))

    deadline = time.time() + 1.0
    while time.time() < deadline and not plan_finished:
        time.sleep(0.01)

    executor.shutdown()
    diagnostics = runtime.get_diagnostics()
    runtime.shutdown()

    assert plan_finished[-1].status == PLAN_STATUS_SUCCEEDED
    assert diagnostics["active_commands"] == {}
