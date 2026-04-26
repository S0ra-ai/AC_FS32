'''
:brief Capability and source-mode manifest helpers.
:desc
    Loads product capability declarations and evaluates their current
    availability from StateStore without inventing unavailable hardware.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add capability manifest evaluation
'''
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from core.pub.states.system import PLATFORM_CONST_TO_KEY, PLATFORM_TEST


STATUS_AVAILABLE = "available"
STATUS_DEGRADED = "degraded"
STATUS_UNAVAILABLE = "unavailable"
STATUS_UNSUPPORTED = "unsupported"

SOURCE_REAL = "real"
SOURCE_REPLAY = "replay"
SOURCE_DEBUG = "debug"
SOURCE_SIM = "sim"


@dataclass
class CapabilityStatus:
    '''
    :brief Evaluated capability status.
    '''
    capability: str
    status: str
    reason: str = ""
    source_mode: str = SOURCE_REAL
    owner: str = ""
    required_states: Dict[str, Any] = field(default_factory=dict)
    optional_states: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability": self.capability,
            "status": self.status,
            "reason": self.reason,
            "source_mode": self.source_mode,
            "owner": self.owner,
            "required_states": self.required_states,
            "optional_states": self.optional_states,
        }


class CapabilityManifest:
    '''
    :brief Capability manifest loader/evaluator.
    '''

    def __init__(self, data: Dict[str, Any]):
        self._data = data
        self.version = str(data.get("_meta", {}).get("version", "0.0.0"))
        self.capabilities: Dict[str, Dict[str, Any]] = data.get("capabilities", {})
        self.source_modes: Dict[str, Dict[str, Any]] = data.get("source_modes", {})

    @classmethod
    def load(cls, path: Path) -> "CapabilityManifest":
        with path.open("r", encoding="utf-8") as fh:
            return cls(json.load(fh))

    def validate(self) -> None:
        '''
        :brief Validate manifest shape.
        :raises ValueError: when required fields are missing.
        '''
        if not self.capabilities:
            raise ValueError("capability manifest must define capabilities")
        for name, capability in self.capabilities.items():
            for field_name in ("name_zh", "owner", "platforms", "source_modes_allowed"):
                if field_name not in capability:
                    raise ValueError(f"capability '{name}' missing '{field_name}'")

    def evaluate_all(
        self,
        state_store: Any,
        platform: int = PLATFORM_TEST,
        source_mode: str = SOURCE_REAL,
    ) -> Dict[str, Dict[str, Any]]:
        return {
            name: self.evaluate(name, state_store, platform, source_mode).to_dict()
            for name in sorted(self.capabilities)
        }

    def evaluate(
        self,
        capability_name: str,
        state_store: Any,
        platform: int = PLATFORM_TEST,
        source_mode: str = SOURCE_REAL,
    ) -> CapabilityStatus:
        capability = self.capabilities.get(capability_name)
        if capability is None:
            return CapabilityStatus(
                capability=capability_name,
                status=STATUS_UNSUPPORTED,
                reason="capability is not declared",
                source_mode=source_mode,
            )

        platform_key = PLATFORM_CONST_TO_KEY.get(platform, "test")
        allowed_platforms = set(capability.get("platforms", []))
        if allowed_platforms and platform_key not in allowed_platforms:
            return CapabilityStatus(
                capability=capability_name,
                status=STATUS_UNSUPPORTED,
                reason=capability.get("unsupported_reason", f"platform '{platform_key}' is not supported"),
                source_mode=source_mode,
                owner=capability.get("owner", ""),
            )

        allowed_sources = set(capability.get("source_modes_allowed", []))
        if allowed_sources and source_mode not in allowed_sources:
            return CapabilityStatus(
                capability=capability_name,
                status=STATUS_UNSUPPORTED,
                reason=f"source_mode '{source_mode}' is not allowed",
                source_mode=source_mode,
                owner=capability.get("owner", ""),
            )

        required = self._read_states(state_store, capability.get("required_states", []))
        missing_or_false = [key for key, value in required.items() if not bool(value)]
        if missing_or_false:
            return CapabilityStatus(
                capability=capability_name,
                status=STATUS_UNAVAILABLE,
                reason=f"required state unavailable: {', '.join(missing_or_false)}",
                source_mode=source_mode,
                owner=capability.get("owner", ""),
                required_states=required,
                optional_states=self._read_states(state_store, capability.get("optional_states", [])),
            )

        optional = self._read_states(state_store, capability.get("optional_states", []))
        degraded = [key for key, value in optional.items() if value is False]
        status = STATUS_DEGRADED if degraded else STATUS_AVAILABLE
        reason = f"optional state degraded: {', '.join(degraded)}" if degraded else ""
        return CapabilityStatus(
            capability=capability_name,
            status=status,
            reason=reason,
            source_mode=source_mode,
            owner=capability.get("owner", ""),
            required_states=required,
            optional_states=optional,
        )

    @staticmethod
    def is_production_source(source_mode: str) -> bool:
        return source_mode == SOURCE_REAL

    @staticmethod
    def _read_states(state_store: Any, keys: Iterable[str]) -> Dict[str, Any]:
        return {key: state_store.get(key, None) for key in keys}


def load_default_manifest() -> CapabilityManifest:
    from config import CONFIG_PATH

    manifest = CapabilityManifest.load(CONFIG_PATH / "capability_manifest.json")
    manifest.validate()
    return manifest
