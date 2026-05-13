import sys
import time
from dataclasses import dataclass
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.EventBus import Event, EventBus
from core.DataBuffer import DataBuffer
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.event_envelope import classify_event_type, normalize_event
from core.pub.event.runtime import (
    PRIORITY_CRITICAL,
    PRIORITY_NORMAL,
    RuntimeActionResultEvent,
    RuntimeCommandEvent,
    STATUS_ACCEPTED,
    STATUS_REJECTED,
    STATUS_RUNNING,
    STATUS_SUCCEEDED,
    STATUS_SUPERSEDED,
    STATUS_TIMEOUT,
)
from sub.event_runtime import CommandArbitrator, EventRuntimeModule, ManagedEventDispatcher, TraceRecorder
from sub.controller.events import ChassisMoveEvent, ChassisStopEvent
from sub.llm_agent.action_dispatcher import ActionDispatcher, ActionRegistry


@dataclass
class CustomTraceEvent(Event):
    trace_id: str = "trace-1"
    correlation_id: str = "action-1"
    source_mode: str = "debug"
    payload_value: int = 42


def test_normalize_legacy_event_adds_trace_metadata():
    event = ChassisMoveEvent(source="test", linear_speed=0.1, angular_speed=0.2)

    envelope = normalize_event(event)
    data = envelope.to_dict()

    assert data["event_type"] == "ChassisMoveEvent"
    assert data["source"] == "test"
    assert data["source_mode"] == "real"
    assert data["trace_id"] == event.event_id
    assert data["correlation_id"] == event.event_id
    assert data["risk_level"] == "needs_confirm"
    assert data["payload"]["linear_speed"] == 0.1
    assert data["payload"]["angular_speed"] == 0.2


def test_normalize_new_event_preserves_metadata():
    event = CustomTraceEvent(source="unit")

    envelope = normalize_event(event)

    assert envelope.trace_id == "trace-1"
    assert envelope.correlation_id == "action-1"
    assert envelope.source_mode == "debug"
    assert envelope.payload["payload_value"] == 42


def test_event_type_classification():
    assert classify_event_type(ChassisMoveEvent) == "command"
    assert classify_event_type(ChassisStopEvent) == "command"


def test_event_bus_records_slow_handler_diagnostics():
    bus = EventBus()
    bus.set_handler_warning_budget_ms(1)

    def slow_handler(event):
        time.sleep(0.003)

    bus.subscribe(CustomTraceEvent, slow_handler)
    bus.publish(CustomTraceEvent())

    diagnostics = bus.get_handler_diagnostics()
    assert len(diagnostics) == 1
    assert diagnostics[0]["event_type"] == "CustomTraceEvent"
    assert diagnostics[0]["handler"] == "slow_handler"
    assert diagnostics[0]["elapsed_ms"] >= 1


def test_runtime_command_event_uses_command_id_as_correlation():
    command = RuntimeCommandEvent(source="unit", op="test.op")

    assert command.trace_id == command.event_id
    assert command.correlation_id == command.command_id


def test_command_arbitrator_rejects_conflicting_normal_owner():
    bus = EventBus()
    results = []
    bus.subscribe(RuntimeActionResultEvent, results.append)
    arbitrator = CommandArbitrator(bus)

    first = RuntimeCommandEvent(source="voice", owner="voice", domain="motion", op="move.forward")
    second = RuntimeCommandEvent(source="backend", owner="backend", domain="motion", op="move.turn")

    assert arbitrator.submit(first) is True
    assert arbitrator.submit(second) is False

    assert [event.status for event in results] == [STATUS_ACCEPTED, STATUS_REJECTED]
    assert results[-1].error_code == "COMMAND_CONFLICT"


def test_command_arbitrator_allows_critical_preemption():
    bus = EventBus()
    results = []
    bus.subscribe(RuntimeActionResultEvent, results.append)
    arbitrator = CommandArbitrator(bus)

    first = RuntimeCommandEvent(source="backend", owner="backend", domain="motion", op="move.forward")
    stop = RuntimeCommandEvent(
        source="safety",
        owner="safety",
        domain="motion",
        op="move.stop",
        priority=PRIORITY_CRITICAL,
    )

    assert arbitrator.submit(first) is True
    assert arbitrator.submit(stop) is True

    assert [event.status for event in results] == [STATUS_ACCEPTED, STATUS_SUPERSEDED, STATUS_ACCEPTED]
    assert arbitrator.get_active()["motion"]["owner"] == "safety"


def test_managed_dispatcher_publishes_running_and_success_result():
    bus = EventBus()
    results = []
    bus.subscribe(RuntimeActionResultEvent, results.append)
    dispatcher = ManagedEventDispatcher(bus, max_queue_size=4)
    dispatcher.start()

    command = RuntimeCommandEvent(source="unit", domain="semantic", op="planner.test", priority=PRIORITY_NORMAL)
    assert dispatcher.submit(command, lambda event: {"ok": True}) is True

    deadline = time.time() + 1.0
    while time.time() < deadline and len(results) < 3:
        time.sleep(0.01)
    dispatcher.shutdown()

    assert [event.status for event in results] == [STATUS_ACCEPTED, STATUS_RUNNING, STATUS_SUCCEEDED]
    assert results[-1].observation == {"ok": True}


def test_managed_dispatcher_marks_elapsed_timeout():
    bus = EventBus()
    results = []
    bus.subscribe(RuntimeActionResultEvent, results.append)
    dispatcher = ManagedEventDispatcher(bus, max_queue_size=4)
    dispatcher.start()

    command = RuntimeCommandEvent(source="unit", domain="semantic", op="planner.slow", timeout_ms=1)

    def slow_handler(event):
        time.sleep(0.003)
        return {"late": True}

    assert dispatcher.submit(command, slow_handler) is True

    deadline = time.time() + 1.0
    while time.time() < deadline and len(results) < 3:
        time.sleep(0.01)
    dispatcher.shutdown()

    assert results[-1].status == STATUS_TIMEOUT
    assert results[-1].error_code == "COMMAND_TIMEOUT"


def test_trace_recorder_writes_normalized_jsonl(tmp_path):
    bus = EventBus()
    recorder = TraceRecorder(bus, tmp_path, retention_seconds=24 * 60 * 60)
    recorder.start()

    event = RuntimeCommandEvent(source="unit", domain="motion", op="move.forward")
    bus.publish(event)
    recorder.shutdown()

    records = recorder.recent()
    assert len(records) == 1
    assert records[0]["event_type"] == "RuntimeCommandEvent"
    assert records[0]["source_mode"] == "real"

    trace_file = tmp_path / "event_trace.jsonl"
    lines = trace_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    assert '"RuntimeCommandEvent"' in lines[0]


def test_event_runtime_module_initializes_dispatcher_trace_and_diagnostics(tmp_path):
    bus = EventBus()
    module = EventRuntimeModule(bus, StateStore(), DataBuffer(), StreamChannel(name="test"))

    module.initialize(
        trace={"enabled": True, "dir": str(tmp_path), "retention_seconds": 86400}, dispatcher={"enabled": True}
    )
    command = RuntimeCommandEvent(source="unit", owner="unit", domain="motion", op="move.forward")

    assert module.submit_command(command) is True
    diagnostics = module.get_diagnostics()

    assert diagnostics["initialized"] is True
    assert diagnostics["active_commands"]["motion"]["owner"] == "unit"
    assert diagnostics["dispatcher"]["queue_name"] == "event_runtime"
    assert diagnostics["trace_recent"]

    module.shutdown()


def test_legacy_action_dispatcher_emits_accepted_runtime_result():
    bus = EventBus()
    legacy_results = []
    runtime_results = []
    stop_events = []
    registry = ActionRegistry(
        {
            "stop": {
                "event_class": "sub.controller.events.ChassisStopEvent",
                "params": {},
            }
        }
    )

    from core.pub.event.ai import ActionResultEvent

    bus.subscribe(ActionResultEvent, legacy_results.append)
    bus.subscribe(RuntimeActionResultEvent, runtime_results.append)
    bus.subscribe(ChassisStopEvent, stop_events.append)

    dispatcher = ActionDispatcher(bus, registry, source="unit")

    assert dispatcher.dispatch(["stop"]) == [True]
    assert len(stop_events) == 1
    assert legacy_results[-1].success is True
    assert "已分发" in legacy_results[-1].message
    assert runtime_results[-1].status == STATUS_ACCEPTED
    assert runtime_results[-1].op == "stop"
