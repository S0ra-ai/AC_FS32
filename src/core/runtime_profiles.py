"""
:brief Runtime profile helpers.
:desc Applies named deployment profiles to submodule configuration without mutating source JSON.

:author AI
:date 2026/04/27
:version 0.1.0
:history
    0.1.0 - 2026/04/27
        :brief Add runtime profile merge helpers
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List


def apply_runtime_profile(submodule_config: Dict[str, Any], profile: Dict[str, Any]) -> Dict[str, Any]:
    """
    :brief Merge a runtime profile into submodule configuration.
    :param submodule_config: Parsed config/submodules.json content
    :param profile: One profile object from config/runtime_profiles.json
    :return: New merged config
    """
    merged = copy.deepcopy(submodule_config)
    modules = merged.setdefault("modules", {})
    base_enabled = list(merged.get("enabled_modules", []))
    profile_enabled = profile.get("enabled_modules", base_enabled)
    enabled = _ordered_unique(profile_enabled if isinstance(profile_enabled, list) else base_enabled)

    for name in profile.get("disable_modules", []):
        enabled = [item for item in enabled if item != name]
        modules.setdefault(name, {})["enabled"] = False

    for name in profile.get("extra_modules", []):
        if name not in enabled:
            enabled.append(name)
        modules.setdefault(name, {})["enabled"] = True

    overrides = profile.get("module_overrides", {})
    if isinstance(overrides, dict):
        for name, override in overrides.items():
            if not isinstance(override, dict):
                continue
            target = modules.setdefault(name, {})
            target.update(override)
            if override.get("enabled") is True and name not in enabled:
                enabled.append(name)
            if override.get("enabled") is False:
                enabled = [item for item in enabled if item != name]

    merged["enabled_modules"] = _ordered_unique(enabled)
    merged["active_profile"] = profile.get("name", "")
    return merged


def select_runtime_profile(profiles_config: Dict[str, Any], requested: str = "") -> Dict[str, Any]:
    """
    :brief Select a profile by name, falling back to default_profile.
    """
    profiles = profiles_config.get("profiles", {}) if isinstance(profiles_config, dict) else {}
    if not isinstance(profiles, dict):
        return {}
    profile_name = requested or profiles_config.get("default_profile", "")
    profile = profiles.get(profile_name, {})
    if isinstance(profile, dict):
        result = copy.deepcopy(profile)
        result.setdefault("name", profile_name)
        return result
    return {}


def _ordered_unique(values: List[Any]) -> List[Any]:
    seen = set()
    result = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result
