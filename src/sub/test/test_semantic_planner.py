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
    PLAN_STATUS_SUCCEEDED,
    PlanAcceptedEvent,
    PlanCandidateEvent,
    PlanFinishedEvent,
    PlanRejectedEvent,
    SemanticRequestEvent,
)
from core.pub.states.hal import KEY_HAL_MOTOR_DRIVER_AVAILABLE
from sub.controller.events import ChassisPresetActionCompleteEvent, ChassisPresetActionEvent
from sub.plan_executor import PlanExecutor
from sub.semantic_planner import SemanticPlanner

ROUTES = [
    {
        "keywords": ["前进", "向前"],
        "op": "move.forward",
        "summary": "小车向前移动",
        "params": {"speed": 0.2, "duration": 1.0},
        "requires_confirmation": True,
    }
]
ALIASES = {
    "forward": {
        "op": "move.forward",
        "summary": "小车向前移动",
        "params": {"speed": 0.2, "duration": 1.0},
        "param_names": ["speed", "duration"],
        "requires_confirmation": True,
    }
}


def _runtime():
    bus = EventBus()
    store = StateStore()
    store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, True)
    return bus, store, DataBuffer(), StreamChannel(name="test")


def test_semantic_planner_emits_registry_plan_candidate():
    bus, store, buffer, channel = _runtime()
    planner = SemanticPlanner(bus, store, buffer, channel)
    candidates = []
    rejects = []
    bus.subscribe(PlanCandidateEvent, candidates.append)
    bus.subscribe(PlanRejectedEvent, rejects.append)

    planner.initialize(routes=ROUTES)
    bus.publish(SemanticRequestEvent(source="test", trace_id="trace-1", request_id="request-1", text="小车前进"))
    planner.shutdown()

    assert not rejects
    assert len(candidates) == 1
    assert candidates[0].steps[0]["op"] == "move.forward"
    assert candidates[0].requires_confirmation is True


def test_semantic_planner_rejects_unsupported_command():
    bus, store, buffer, channel = _runtime()
    planner = SemanticPlanner(bus, store, buffer, channel)
    rejects = []
    bus.subscribe(PlanRejectedEvent, rejects.append)

    planner.initialize(routes=ROUTES)
    bus.publish(SemanticRequestEvent(source="test", trace_id="trace-1", request_id="request-1", text="帮我做饭"))
    planner.shutdown()

    assert rejects[-1].reason == "unsupported command"


def test_semantic_planner_maps_legacy_llm_actions_to_registry_ops():
    bus, store, buffer, channel = _runtime()
    planner = SemanticPlanner(bus, store, buffer, channel)
    candidates = []
    bus.subscribe(PlanCandidateEvent, candidates.append)

    planner.initialize(routes=ROUTES, action_aliases=ALIASES)
    bus.publish(
        SemanticRequestEvent(
            source="test",
            trace_id="trace-legacy",
            request_id="request-legacy",
            text="move",
            context={"llm_actions": ["forward(0.3,2.0)"]},
        )
    )
    planner.shutdown()

    assert candidates[-1].steps[0]["op"] == "move.forward"
    assert candidates[-1].steps[0]["params"] == {"speed": 0.3, "duration": 2.0}


def test_semantic_planner_supports_multistep_plan_dsl_and_param_defaults():
    bus, store, buffer, channel = _runtime()
    planner = SemanticPlanner(bus, store, buffer, channel)
    candidates = []
    bus.subscribe(PlanCandidateEvent, candidates.append)

    planner.initialize(
        routes=[
            {
                "keywords": ["巡逻"],
                "summary": "前进后停止",
                "steps": [
                    {"op": "move.forward", "params": {"speed": 0.2}},
                    {"op": "move.stop", "params": {}},
                ],
            }
        ]
    )
    bus.publish(
        SemanticRequestEvent(source="test", trace_id="trace-multi", request_id="request-multi", text="开始巡逻")
    )
    planner.shutdown()

    assert len(candidates[-1].steps) == 2
    assert candidates[-1].steps[0]["params"]["duration"] == 0.0
    assert candidates[-1].steps[1]["op"] == "move.stop"


def test_semantic_planner_rejects_invalid_plan_dsl_params():
    bus, store, buffer, channel = _runtime()
    planner = SemanticPlanner(bus, store, buffer, channel)
    rejects = []
    bus.subscribe(PlanRejectedEvent, rejects.append)

    planner.initialize(
        routes=[
            {
                "keywords": ["错误"],
                "op": "move.forward",
                "params": {"speed": "fast", "duration": 1.0},
            }
        ]
    )
    bus.publish(SemanticRequestEvent(source="test", trace_id="trace-bad", request_id="request-bad", text="错误动作"))
    planner.shutdown()

    assert rejects[-1].reason == "param speed must be number"


def test_semantic_planner_and_executor_run_real_event_adapter_path():
    bus, store, buffer, channel = _runtime()
    planner = SemanticPlanner(bus, store, buffer, channel)
    executor = PlanExecutor(bus, store, buffer, channel)
    finished = []
    dispatched = []

    def on_preset(event):
        dispatched.append(event)
        bus.publish(ChassisPresetActionCompleteEvent(source="controller", action=event.action, success=True))

    def on_candidate(event):
        bus.publish(
            PlanAcceptedEvent(
                source="test", trace_id=event.trace_id, request_id=event.request_id, plan_id=event.plan_id
            )
        )

    bus.subscribe(ChassisPresetActionEvent, on_preset)
    bus.subscribe(PlanFinishedEvent, finished.append)

    executor.initialize(arbitration={"enabled": False})
    planner.initialize(routes=ROUTES)
    bus.subscribe(PlanCandidateEvent, on_candidate)

    bus.publish(SemanticRequestEvent(source="test", trace_id="trace-e2e", request_id="request-e2e", text="请向前走"))

    deadline = time.time() + 1.0
    while time.time() < deadline and not finished:
        time.sleep(0.01)

    planner.shutdown()
    executor.shutdown()

    assert dispatched
    assert dispatched[0].action == "forward"
    assert finished[-1].status == PLAN_STATUS_SUCCEEDED
