import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.runtime_profiles import apply_runtime_profile, select_runtime_profile


def test_runtime_profile_disables_and_adds_modules_without_mutating_base_config():
    base = {
        "enabled_modules": ["logger", "controller", "voice_recognition"],
        "modules": {
            "logger": {"enabled": True},
            "controller": {"enabled": True},
            "voice_recognition": {"enabled": True},
        },
    }
    profile = {
        "name": "minimal_car",
        "disable_modules": ["voice_recognition"],
        "extra_modules": ["telemetry_bridge"],
        "module_overrides": {"controller": {"auto_start": True}},
    }

    merged = apply_runtime_profile(base, profile)

    assert merged["active_profile"] == "minimal_car"
    assert "voice_recognition" not in merged["enabled_modules"]
    assert "telemetry_bridge" in merged["enabled_modules"]
    assert merged["modules"]["voice_recognition"]["enabled"] is False
    assert merged["modules"]["controller"]["auto_start"] is True
    assert base["modules"]["controller"].get("auto_start") is None


def test_select_runtime_profile_falls_back_to_default_profile():
    selected = select_runtime_profile(
        {
            "default_profile": "dev_car",
            "profiles": {"dev_car": {"description": "dev"}},
        }
    )

    assert selected["name"] == "dev_car"
    assert selected["description"] == "dev"
