import asyncio
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))

from backend.conversation.context_manager import ContextManager
from backend.conversation.command_builder import ConversationCommandBuilder
from backend.conversation.schemas import CommandAction
from backend.control.command_builder import CommandBuilder
from backend.conversation.workflow_planner import WorkflowPlanner
from backend.database.models import ActionResultRecord, Base, Device, User
from backend.mqtt_bridge.handlers import events as backend_events
from backend.mqtt_bridge.handlers.events import handle_event
from backend.shared_action_registry import from_tool_name, get_action, planner_tools, registry_version, to_tool_name
from core.DataBuffer import DataBuffer
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.pub.event.runtime import RuntimeActionResultEvent
from core.pub.event.semantic import PlanAcceptedEvent, PlanCandidateEvent
from sub.mqtt_client import MqttClientModule


class FakeLlmClient:
    async def chat(self, messages, system_prompt="", tools=None):
        return {
            "content": "",
            "tool_calls": [
                {"function": {"name": to_tool_name("move.forward"), "arguments": '{"speed": 0.2, "duration": 1.0}'}}
            ],
        }


class FakeMqttBridge:
    def __init__(self):
        self.published = []

    async def publish(self, topic, payload):
        self.published.append((topic, payload))


def test_backend_registry_uses_shared_action_catalog():
    assert registry_version() == "1.0.0"
    assert get_action("move.forward")["op"] == "move.forward"
    assert get_action("forward")["op"] == "move.forward"
    assert from_tool_name(to_tool_name("move.forward")) == "move.forward"
    assert any(tool["x_ac_op"] == "move.forward" for tool in planner_tools())


def test_backend_workflow_planner_outputs_shared_registry_ops():
    planner = WorkflowPlanner(FakeLlmClient())

    reply, actions = asyncio.run(planner.plan("前进"))

    assert reply == "好的，正在执行：move.forward"
    assert actions[0].action == "move.forward"
    assert actions[0].params == {"speed": 0.2, "duration": 1.0}


def test_backend_conversation_command_builder_accepts_shared_ops_and_legacy_aliases():
    bridge = FakeMqttBridge()
    builder = ConversationCommandBuilder()

    results = asyncio.run(
        builder.execute_actions(
            [
                CommandAction(device_id="car-1", action="move.forward", params={"speed": 0.2}),
                CommandAction(device_id="car-1", action="stop", params={}),
            ],
            bridge,
        )
    )

    assert [result.status for result in results] == ["accepted", "accepted"]
    assert bridge.published[0][1]["cmd"] == "move"
    assert bridge.published[0][1]["op"] == "move.forward"
    assert bridge.published[0][1]["command_id"] == results[0].command_id
    assert bridge.published[1][1]["cmd"] == "stop"
    assert bridge.published[1][1]["op"] == "move.stop"


def test_backend_control_command_payload_is_compatible_with_robot_mqtt_client():
    command = CommandBuilder._make("move.forward", {"speed": 0.2, "duration": 1.0})

    assert command["command"] == "move.forward"
    assert command["action"] == "move.forward"
    assert command["op"] == "move.forward"
    assert command["params"] == {"speed": 0.2, "duration": 1.0}


def test_backend_action_results_are_persisted_as_acceptance_records():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)

    db = session_factory()
    try:
        db.add(User(id="user-1", username="tester", password_hash="hash", role="admin"))
        db.commit()
    finally:
        db.close()

    ctx = ContextManager(session_factory=session_factory)
    ctx.add_action_results(
        "conv-1",
        [
            CommandAction(
                device_id="car-1",
                action="move.forward",
                params={"speed": 0.2},
                status="accepted",
                command_id="cmd-1",
                result_message="mqtt_publish_accepted",
            )
        ],
        user_id="user-1",
    )

    db = session_factory()
    try:
        row = db.query(ActionResultRecord).filter(ActionResultRecord.command_id == "cmd-1").one()
        assert row.action == "move.forward"
        assert row.status == "accepted"
        assert row.conversation_id == "conv-1"
        assert row.result_message == "mqtt_publish_accepted"
    finally:
        db.close()

    records = ctx.get_action_results("conv-1", "user-1")
    assert records["total"] == 1
    assert records["actions"][0]["status"] == "accepted"
    assert records["actions"][0]["action"] == "move.forward"


def test_robot_mqtt_remote_product_op_enters_plan_executor_path():
    bus = EventBus()
    candidates = []
    accepted = []
    bus.subscribe(PlanCandidateEvent, candidates.append)
    bus.subscribe(PlanAcceptedEvent, accepted.append)
    module = MqttClientModule(
        bus,
        StateStore(),
        DataBuffer(),
        StreamChannel(name="test"),
    )

    module._handle_control_message(
        {
            "op": "move.forward",
            "command_id": "cmd-1",
            "params": {"speed": 0.2, "duration": 1.0},
            "trace_id": "trace-1",
        }
    )

    assert len(candidates) == 1
    assert candidates[0].steps[0]["op"] == "move.forward"
    assert candidates[0].steps[0]["params"]["speed"] == 0.2
    assert len(accepted) == 1
    assert accepted[0].plan_id == candidates[0].plan_id


def test_robot_mqtt_publishes_runtime_action_result_to_backend_events():
    module = MqttClientModule(
        EventBus(),
        StateStore(),
        DataBuffer(),
        StreamChannel(name="test"),
    )
    published = []
    module._connected = True
    module._publish = lambda suffix, payload, qos=1: published.append((suffix, payload, qos))

    module._on_action_result_publish(
        RuntimeActionResultEvent(
            source="plan_executor",
            command_id="cmd-1",
            op="move.forward",
            status="succeeded",
            message="done",
            observation={"status": "IDLE"},
            trace_id="trace-1",
        )
    )

    assert published[0][0] == "events"
    assert published[0][1]["type"] == "action_result"
    assert published[0][1]["command_id"] == "cmd-1"
    assert published[0][1]["status"] == "succeeded"


def test_backend_event_handler_updates_robot_action_result(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    monkeypatch.setattr(backend_events, "SessionLocal", session_factory)

    class NoClientConnectionManager:
        def get_client_count(self, device_id):
            return 0

    monkeypatch.setattr(backend_events, "connection_manager", NoClientConnectionManager())

    db = session_factory()
    try:
        db.add(Device(device_id="car-1", name="car", is_online=True))
        db.add(
            ActionResultRecord(
                command_id="cmd-1",
                device_id="car-1",
                action="move.forward",
                status="accepted",
                source="backend",
            )
        )
        db.commit()
    finally:
        db.close()

    handle_event(
        "car-1",
        {
            "type": "action_result",
            "command_id": "cmd-1",
            "op": "move.forward",
            "status": "succeeded",
            "message": "plan succeeded",
            "observation": {"status": "IDLE"},
            "elapsed_ms": 42.0,
            "source_mode": "real",
        },
    )

    db = session_factory()
    try:
        row = db.query(ActionResultRecord).filter(ActionResultRecord.command_id == "cmd-1").one()
        assert row.status == "succeeded"
        assert row.result_message == "plan succeeded"
        assert row.source == "robot"
        assert "observation" in row.params_json
    finally:
        db.close()
