import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.DataBuffer import DataBuffer
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.pub.event.ai import AgentRequestEvent, AgentResponseEvent
from core.pub.event.semantic import SemanticRequestEvent
from sub.controller.events import ChassisPresetActionEvent
from sub.llm_agent import LLMAgent


class FakeProvider:
    def get_model_info(self):
        return {"default": "fake-text", "vision": ""}

    def chat(self, messages, image_b64=None):
        return '{"response":"准备前进","action":["forward"],"intent":"command"}'


def _agent_runtime():
    bus = EventBus()
    store = StateStore()
    return bus, store, DataBuffer(), StreamChannel(name="test")


def test_llm_agent_keyword_path_submits_semantic_request_not_direct_dispatch():
    bus, store, buffer, channel = _agent_runtime()
    agent = LLMAgent(bus, store, buffer, channel)
    semantic_requests = []
    responses = []
    direct_events = []
    bus.subscribe(SemanticRequestEvent, semantic_requests.append)
    bus.subscribe(AgentResponseEvent, responses.append)
    bus.subscribe(ChassisPresetActionEvent, direct_events.append)

    agent.initialize(
        semantic_pipeline={"enabled": True, "legacy_direct_dispatch_enabled": False},
        action_registry={"forward": {"description": "前进"}},
    )
    bus.publish(AgentRequestEvent(source="test", text="前进"))
    agent.shutdown()

    assert not direct_events
    assert semantic_requests[-1].entrypoint == "llm_agent.keyword"
    assert semantic_requests[-1].context["legacy_action"] == "forward"
    assert responses[-1].intent == "command"
    assert "计划" in responses[-1].response_text


def test_llm_agent_llm_action_path_submits_semantic_request_not_direct_dispatch():
    bus, store, buffer, channel = _agent_runtime()
    store.set("llm_service.provider", FakeProvider())
    agent = LLMAgent(bus, store, buffer, channel)
    semantic_requests = []
    direct_events = []
    bus.subscribe(SemanticRequestEvent, semantic_requests.append)
    bus.subscribe(ChassisPresetActionEvent, direct_events.append)

    agent.initialize(
        semantic_pipeline={"enabled": True, "legacy_direct_dispatch_enabled": False},
        action_registry={"forward": {"description": "前进"}},
    )
    bus.publish(AgentRequestEvent(source="test", text="please move"))
    agent.shutdown()

    assert not direct_events
    assert semantic_requests[-1].entrypoint == "llm_agent.llm"
    assert semantic_requests[-1].context["llm_actions"] == ["forward"]
