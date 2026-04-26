import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from config import CONFIG_PATH
from core.action_registry import ActionRegistry
from core.capability_manifest import (
    STATUS_AVAILABLE,
    STATUS_UNAVAILABLE,
    CapabilityManifest,
)
from core.StateStore import StateStore
from core.pub.states.hal import (
    KEY_HAL_CAMERA_AVAILABLE,
    KEY_HAL_LIDAR_AVAILABLE,
    KEY_HAL_MOTOR_DRIVER_AVAILABLE,
)
from core.pub.states.system import PLATFORM_CAR
from core.pub.event.semantic import (
    PlanCandidateEvent,
    PlanStepStartedEvent,
    SemanticRequestEvent,
)


def test_capability_manifest_evaluates_required_states():
    manifest = CapabilityManifest.load(CONFIG_PATH / "capability_manifest.json")
    manifest.validate()
    store = StateStore()

    unavailable = manifest.evaluate("motion.control", store, PLATFORM_CAR, "real")
    assert unavailable.status == STATUS_UNAVAILABLE
    assert KEY_HAL_MOTOR_DRIVER_AVAILABLE in unavailable.required_states

    store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, True)
    available = manifest.evaluate("motion.control", store, PLATFORM_CAR, "real")
    assert available.status == STATUS_AVAILABLE


def test_capability_manifest_rejects_disallowed_source_mode():
    manifest = CapabilityManifest.load(CONFIG_PATH / "capability_manifest.json")
    manifest.validate()
    store = StateStore()
    store.set(KEY_HAL_CAMERA_AVAILABLE, True)

    status = manifest.evaluate("camera.stream", store, PLATFORM_CAR, "sim")
    assert status.status == "unsupported"
    assert "source_mode" in status.reason


def test_action_registry_validates_and_evaluates_capabilities():
    manifest = CapabilityManifest.load(CONFIG_PATH / "capability_manifest.json")
    registry = ActionRegistry.load(CONFIG_PATH / "action_registry.json")
    manifest.validate()
    registry.validate()

    store = StateStore()
    store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, True)
    store.set(KEY_HAL_LIDAR_AVAILABLE, False)

    actions = registry.evaluate_actions(manifest, store, PLATFORM_CAR, "real")
    assert actions["move.stop"]["available"] is True
    assert actions["mapping.start"]["available"] is False
    assert "hal.lidar.available" in actions["mapping.start"]["unavailable_reason"]


def test_action_registry_contains_product_level_ops_not_legacy_names_only():
    registry = ActionRegistry.load(CONFIG_PATH / "action_registry.json")
    registry.validate()

    assert "move.forward" in registry.actions
    assert "navigation.goal" in registry.actions
    assert "forward" not in registry.actions


def test_semantic_events_preserve_trace_metadata():
    request = SemanticRequestEvent(source="unit", text="去客厅巡逻", trace_id="trace-1", correlation_id="req-1")
    candidate = PlanCandidateEvent(
        source="semantic_planner",
        trace_id=request.trace_id,
        correlation_id=request.request_id,
        request_id=request.request_id,
        plan_id="plan-1",
        steps=[{"op": "navigation.goal"}],
    )
    step = PlanStepStartedEvent(
        source="plan_executor",
        trace_id=request.trace_id,
        correlation_id="step-1",
        plan_id=candidate.plan_id,
        step_id="step-1",
        op="navigation.goal",
    )

    assert request.request_id == "req-1"
    assert candidate.trace_id == "trace-1"
    assert candidate.steps[0]["op"] == "navigation.goal"
    assert step.domain == "semantic"
