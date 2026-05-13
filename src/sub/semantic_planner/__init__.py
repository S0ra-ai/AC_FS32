"""
:brief Semantic planner submodule.
:desc
    Produces preview plans from local deterministic hot-command routes.
    It does not execute actions; execution is owned by PlanExecutor.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add registry-backed deterministic semantic planner
"""

from __future__ import annotations

import re
import uuid
from typing import Any, Dict, List, Optional

from core.action_registry import ActionRegistry, load_default_registry
from core.capability_manifest import STATUS_AVAILABLE, STATUS_DEGRADED, CapabilityManifest, load_default_manifest
from core.init.submod import SubModule
from core.pub.event.semantic import (
    PLAN_STATUS_PREVIEW,
    PLAN_STATUS_REJECTED,
    PlanCandidateEvent,
    PlanRejectedEvent,
    SemanticRequestEvent,
)
from core.pub.states.semantic import (
    KEY_ACTION_REGISTRY_VERSION,
    KEY_SEMANTIC_CURRENT_PLAN_ID,
    KEY_SEMANTIC_CURRENT_REQUEST_ID,
    KEY_SEMANTIC_LAST_FAILURE,
    KEY_SEMANTIC_MODE,
    KEY_SEMANTIC_PLAN_STATUS,
    KEY_SEMANTIC_PLANNER_INITIALIZED,
)
from sub.logger import Logger

logger = Logger.get_logger("SemanticPlanner")


class SemanticPlanner(SubModule):
    """
    :brief Local deterministic semantic planner.
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "semantic_planner"
        self._registry: Optional[ActionRegistry] = None
        self._capabilities: Optional[CapabilityManifest] = None

    def initialize(self, **kwargs) -> None:
        self._load_config(
            "semantic_planner",
            overrides=kwargs,
            defaults={
                "source_mode": "real",
                "mode": "router",
                "confidence": 0.92,
                "routes": [],
                "action_aliases": {},
            },
        )
        self._registry = load_default_registry()
        self._capabilities = load_default_manifest()
        self.stateStore.set(KEY_ACTION_REGISTRY_VERSION, self._registry.version)
        self.stateStore.set(KEY_SEMANTIC_MODE, self._current_config.get("mode", "router"))
        self.stateStore.set(KEY_SEMANTIC_PLANNER_INITIALIZED, True)
        self.subscribe_events()
        self._initialized = True
        logger.info("[SemanticPlanner] initialized registry=%s", self._registry.version)

    def shutdown(self) -> None:
        if not self._initialized:
            return
        self.unsubscribe_events()
        self.stateStore.set(KEY_SEMANTIC_PLANNER_INITIALIZED, False)
        self._initialized = False

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(SemanticRequestEvent, self._on_semantic_request)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(SemanticRequestEvent, self._on_semantic_request)

    def _on_semantic_request(self, event: SemanticRequestEvent) -> None:
        if not self._initialized:
            return
        text = (event.text or "").strip()
        self.stateStore.set(KEY_SEMANTIC_CURRENT_REQUEST_ID, event.request_id)
        if not text:
            self._reject(event, "", "empty semantic request")
            return

        matches = self._match_action_aliases(event.context.get("llm_actions", []))
        if not matches and event.context.get("legacy_action"):
            matches = self._match_action_aliases([event.context["legacy_action"]])
        if not matches:
            matches = self._match_routes(text)
        if not matches:
            self._reject(event, "", "unsupported command")
            return

        candidates = []
        for route in matches[:3]:
            candidate = self._build_candidate(event, route)
            if candidate:
                candidates.append(candidate)

        if not candidates:
            self._reject(event, "", self.stateStore.get(KEY_SEMANTIC_LAST_FAILURE, "no available candidate"))
            return

        primary = candidates[0]
        primary.alternatives = [
            {
                "plan_id": alt.plan_id,
                "summary": alt.summary,
                "risk_level": alt.risk_level,
                "confidence": alt.confidence,
                "steps": alt.steps,
            }
            for alt in candidates[1:]
        ]
        self.stateStore.set(KEY_SEMANTIC_CURRENT_PLAN_ID, primary.plan_id)
        self.stateStore.set(KEY_SEMANTIC_PLAN_STATUS, PLAN_STATUS_PREVIEW)
        self.eventBus.publish(primary)

    def _match_routes(self, text: str) -> List[Dict[str, Any]]:
        routes = self._current_config.get("routes", [])
        matched = []
        for route in routes:
            keywords = route.get("keywords", [])
            if any(keyword and keyword in text for keyword in keywords):
                matched.append(route)
        return matched

    def _match_action_aliases(self, actions: Any) -> List[Dict[str, Any]]:
        if isinstance(actions, str):
            actions = [actions]
        if not isinstance(actions, list):
            return []
        aliases = self._current_config.get("action_aliases", {})
        matched = []
        for raw_action in actions:
            action_name, args = _parse_legacy_action(str(raw_action))
            alias = aliases.get(action_name)
            if not alias:
                continue
            route = dict(alias)
            params = dict(route.get("params", {}))
            for index, param_name in enumerate(route.get("param_names", [])):
                if index < len(args):
                    params[param_name] = _coerce_number(args[index])
            route["params"] = params
            route.setdefault("summary", route.get("op", action_name))
            matched.append(route)
        return matched

    def _build_candidate(self, request: SemanticRequestEvent, route: Dict[str, Any]) -> Optional[PlanCandidateEvent]:
        assert self._registry is not None
        assert self._capabilities is not None
        source_mode = str(request.context.get("source_mode", self._current_config.get("source_mode", "real")))
        plan_id = str(uuid.uuid4())
        raw_steps = route.get("steps") if isinstance(route.get("steps"), list) else [route]
        steps = []
        risk_levels = []
        requires_confirmation = bool(route.get("requires_confirmation", False))

        for index, raw_step in enumerate(raw_steps):
            if not isinstance(raw_step, dict):
                self.stateStore.set(KEY_SEMANTIC_LAST_FAILURE, "invalid plan step")
                return None
            op = str(raw_step.get("op", ""))
            action = self._registry.get(op)
            if action is None:
                self.stateStore.set(KEY_SEMANTIC_LAST_FAILURE, f"unknown action op: {op}")
                return None
            capability = self._capabilities.evaluate(
                action.get("capability_required", ""),
                self.stateStore,
                self.get_effective_platform(),
                source_mode,
            )
            if capability.status not in {STATUS_AVAILABLE, STATUS_DEGRADED}:
                self.stateStore.set(KEY_SEMANTIC_LAST_FAILURE, capability.reason)
                return None
            params = raw_step.get("params", {}) if isinstance(raw_step.get("params", {}), dict) else {}
            params = self._apply_param_defaults(action, params)
            validation_error = self._validate_params(action, params)
            if validation_error:
                self.stateStore.set(KEY_SEMANTIC_LAST_FAILURE, validation_error)
                return None
            risk = action.get("risk_level", "safe")
            risk_levels.append(risk)
            requires_confirmation = requires_confirmation or bool(raw_step.get("requires_confirmation", risk != "safe"))
            steps.append(
                {
                    "id": str(raw_step.get("id", f"{plan_id}:step-{index + 1}")),
                    "op": op,
                    "params": params,
                    "source_mode": source_mode,
                }
            )

        if not steps:
            self.stateStore.set(KEY_SEMANTIC_LAST_FAILURE, "plan has no steps")
            return None
        primary_risk = (
            "dangerous"
            if "dangerous" in risk_levels
            else ("needs_confirm" if "needs_confirm" in risk_levels else "safe")
        )
        return PlanCandidateEvent(
            source=self.module_name,
            trace_id=request.trace_id,
            correlation_id=request.request_id,
            causation_id=request.event_id,
            request_id=request.request_id,
            plan_id=plan_id,
            summary=route.get("summary", steps[0]["op"]),
            risk_level=primary_risk,
            confidence=float(route.get("confidence", self._current_config.get("confidence", 0.92))),
            requires_confirmation=requires_confirmation,
            steps=steps,
        )

    @staticmethod
    def _apply_param_defaults(action: Dict[str, Any], params: Dict[str, Any]) -> Dict[str, Any]:
        schema = action.get("params_schema", {}) if isinstance(action.get("params_schema", {}), dict) else {}
        properties = schema.get("properties", {}) if isinstance(schema.get("properties", {}), dict) else {}
        merged = dict(params)
        for name, spec in properties.items():
            if name not in merged and isinstance(spec, dict) and "default" in spec:
                merged[name] = spec["default"]
        return merged

    @staticmethod
    def _validate_params(action: Dict[str, Any], params: Dict[str, Any]) -> str:
        schema = action.get("params_schema", {}) if isinstance(action.get("params_schema", {}), dict) else {}
        properties = schema.get("properties", {}) if isinstance(schema.get("properties", {}), dict) else {}
        required = schema.get("required", []) if isinstance(schema.get("required", []), list) else []
        for name in required:
            if name not in params:
                return f"missing required param: {name}"
        for name, value in params.items():
            spec = properties.get(name)
            if not isinstance(spec, dict):
                continue
            expected = spec.get("type")
            if expected == "number" and not isinstance(value, (int, float)):
                return f"param {name} must be number"
            if expected == "integer" and not isinstance(value, int):
                return f"param {name} must be integer"
            if expected == "boolean" and not isinstance(value, bool):
                return f"param {name} must be boolean"
            if expected == "string" and not isinstance(value, str):
                return f"param {name} must be string"
            if expected == "array" and not isinstance(value, list):
                return f"param {name} must be array"
        return ""

    def _reject(self, request: SemanticRequestEvent, plan_id: str, reason: str) -> None:
        self.stateStore.set(KEY_SEMANTIC_LAST_FAILURE, reason)
        self.stateStore.set(KEY_SEMANTIC_PLAN_STATUS, PLAN_STATUS_REJECTED)
        self.eventBus.publish(
            PlanRejectedEvent(
                source=self.module_name,
                trace_id=request.trace_id,
                correlation_id=request.request_id,
                causation_id=request.event_id,
                request_id=request.request_id,
                plan_id=plan_id,
                reason=reason,
            )
        )


__all__ = ["SemanticPlanner"]


def _parse_legacy_action(raw_action: str) -> tuple[str, List[str]]:
    text = raw_action.strip()
    match = re.match(r"^(\w+)\((.*)\)$", text)
    if not match:
        return text.lower(), []
    name = match.group(1).lower()
    args_text = match.group(2).strip()
    if not args_text:
        return name, []
    args = [part.strip().strip("'\"") for part in args_text.split(",")]
    return name, args


def _coerce_number(value: str) -> Any:
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value
