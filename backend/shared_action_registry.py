'''
:brief Backend access to the shared robot Action Registry.
:desc Loads config/action_registry.json so backend planning/control uses the same release-time op catalog as robot edge.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add backend shared registry loader and planner tool conversion
'''
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = PROJECT_ROOT / "config" / "action_registry.json"

LEGACY_ACTION_ALIASES = {
    "stop": "move.stop",
    "forward": "move.forward",
    "backward": "move.backward",
    "turn_left": "move.turn_left",
    "turn_right": "move.turn_right",
    "set_led": "peripheral.led",
    "play_sound": "peripheral.buzzer",
    "start_mapping": "mapping.start",
    "stop_mapping": "mapping.stop",
    "calibrate": "calibration.imu",
}


@lru_cache(maxsize=1)
def load_shared_action_registry() -> Dict[str, Any]:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def registry_version() -> str:
    return str(load_shared_action_registry().get("_meta", {}).get("version", ""))


def get_action(op_or_alias: str) -> Optional[Dict[str, Any]]:
    op = normalize_action_name(op_or_alias)
    return load_shared_action_registry().get("actions", {}).get(op)


def normalize_action_name(name: str) -> str:
    if name in load_shared_action_registry().get("actions", {}):
        return name
    if name in LEGACY_ACTION_ALIASES:
        return LEGACY_ACTION_ALIASES[name]
    return name.replace("__", ".")


def to_tool_name(op: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "__", op)


def from_tool_name(tool_name: str) -> str:
    return normalize_action_name(tool_name)


def planner_tools() -> List[Dict[str, Any]]:
    tools = []
    for op, action in sorted(load_shared_action_registry().get("actions", {}).items()):
        if action.get("risk_level") == "disabled":
            continue
        schema = action.get("params_schema", {"type": "object", "properties": {}})
        tools.append({
            "type": "function",
            "function": {
                "name": to_tool_name(op),
                "description": action.get("description") or action.get("name_zh") or op,
                "parameters": {
                    "type": "object",
                    "properties": schema.get("properties", {}),
                    "required": schema.get("required", []),
                },
            },
            "x_ac_op": op,
            "x_registry_version": registry_version(),
        })
    return tools


def public_actions() -> List[Dict[str, Any]]:
    return [
        {
            "op": op,
            "tool_name": to_tool_name(op),
            "name_zh": action.get("name_zh", ""),
            "description": action.get("description", ""),
            "risk_level": action.get("risk_level", ""),
            "capability_required": action.get("capability_required", ""),
            "params_schema": action.get("params_schema", {}),
        }
        for op, action in sorted(load_shared_action_registry().get("actions", {}).items())
    ]
