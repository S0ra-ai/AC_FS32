"""
:brief Shared Action Registry loader and validator.
:desc
    Product-level action catalog shared by robot edge, backend, Monitor,
    and user frontend. This is a contract, not a dynamic user plugin system.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add shared action registry validation
"""

from __future__ import annotations

import json
import importlib
from pathlib import Path
from typing import Any, Dict, Optional

from core.capability_manifest import CapabilityManifest, STATUS_UNAVAILABLE, STATUS_UNSUPPORTED


REQUIRED_ACTION_FIELDS = {
    "op",
    "name_zh",
    "description",
    "params_schema",
    "platforms",
    "risk_level",
    "capability_required",
    "adapter_type",
    "adapter_target",
    "observation",
    "timeout_ms",
    "retries",
}


class ActionRegistry:
    """
    :brief Shared product action registry.
    """

    def __init__(self, data: Dict[str, Any]):
        self._data = data
        self.version = str(data.get("_meta", {}).get("version", "0.0.0"))
        self.actions: Dict[str, Dict[str, Any]] = data.get("actions", {})

    @classmethod
    def load(cls, path: Path) -> "ActionRegistry":
        with path.open("r", encoding="utf-8") as fh:
            return cls(json.load(fh))

    def validate(self) -> None:
        if not self.actions:
            raise ValueError("action registry must define actions")
        seen_ops = set()
        for key, action in self.actions.items():
            missing = sorted(REQUIRED_ACTION_FIELDS - set(action))
            if missing:
                raise ValueError(f"action '{key}' missing fields: {', '.join(missing)}")
            op = action["op"]
            if op != key:
                raise ValueError(f"action key '{key}' must match op '{op}'")
            if op in seen_ops:
                raise ValueError(f"duplicate op '{op}'")
            seen_ops.add(op)
            self._validate_import_path(op, "adapter_target", action["adapter_target"])
            observation_event = action.get("observation", {}).get("event")
            if observation_event:
                self._validate_import_path(op, "observation.event", observation_event)

    def get(self, op: str) -> Optional[Dict[str, Any]]:
        return self.actions.get(op)

    def list_actions(self) -> Dict[str, Dict[str, Any]]:
        return dict(sorted(self.actions.items()))

    def evaluate_actions(
        self,
        capability_manifest: CapabilityManifest,
        state_store: Any,
        platform: int,
        source_mode: str,
    ) -> Dict[str, Dict[str, Any]]:
        """
        :brief Attach current capability status to each action.
        """
        evaluated: Dict[str, Dict[str, Any]] = {}
        for op, action in sorted(self.actions.items()):
            capability_name = action.get("capability_required", "")
            capability = capability_manifest.evaluate(capability_name, state_store, platform, source_mode)
            item = dict(action)
            item["capability_status"] = capability.to_dict()
            if capability.status in {STATUS_UNSUPPORTED, STATUS_UNAVAILABLE}:
                item["available"] = False
                item["unavailable_reason"] = capability.reason
            else:
                item["available"] = True
                item["unavailable_reason"] = ""
            evaluated[op] = item
        return evaluated

    @staticmethod
    def _validate_import_path(op: str, field_name: str, import_path: str) -> None:
        try:
            module_path, class_name = import_path.rsplit(".", 1)
        except ValueError as exc:
            raise ValueError(f"action '{op}' has invalid {field_name}: {import_path}") from exc
        try:
            module = importlib.import_module(module_path)
            getattr(module, class_name)
        except Exception as exc:
            raise ValueError(f"action '{op}' cannot import {field_name} '{import_path}': {exc}") from exc


def load_default_registry() -> ActionRegistry:
    from config import CONFIG_PATH

    registry = ActionRegistry.load(CONFIG_PATH / "action_registry.json")
    registry.validate()
    return registry
