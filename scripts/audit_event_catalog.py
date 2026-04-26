'''
:brief Audit AC_FS32 event classes and EventBus call sites.
:desc
    Static AST-based inventory for event governance. It does not import robot
    modules, so it can run on development machines without hardware deps.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add event catalog and publish/subscribe call-site audit
'''
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit AC_FS32 event catalog and EventBus call sites.")
    parser.add_argument("--src", default=str(SRC_ROOT), help="Source root to scan.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    args = parser.parse_args()

    src_root = Path(args.src).resolve()
    report = build_report(src_root)
    print(json.dumps(report, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0


def build_report(src_root: Path) -> Dict[str, Any]:
    python_files = sorted(src_root.rglob("*.py"))
    events: List[Dict[str, Any]] = []
    call_sites: List[Dict[str, Any]] = []

    for path in python_files:
        tree = _parse(path)
        if tree is None:
            continue
        rel_path = str(path.relative_to(PROJECT_ROOT))
        if _is_event_definition_file(path):
            events.extend(_extract_event_classes(tree, rel_path))
        call_sites.extend(_extract_event_bus_calls(tree, rel_path))

    return {
        "summary": {
            "event_count": len(events),
            "publish_call_count": sum(1 for item in call_sites if item["method"] == "publish"),
            "subscribe_call_count": sum(1 for item in call_sites if item["method"] == "subscribe"),
        },
        "events": events,
        "call_sites": call_sites,
    }


def _parse(path: Path) -> Optional[ast.AST]:
    try:
        return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (SyntaxError, UnicodeDecodeError):
        return None


def _is_event_definition_file(path: Path) -> bool:
    parts = set(path.parts)
    return path.name == "events.py" or ("core" in parts and "event" in parts and path.suffix == ".py")


def _extract_event_classes(tree: ast.AST, rel_path: str) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        if not node.name.endswith("Event"):
            continue
        fields = _extract_dataclass_fields(node)
        results.append({
            "name": node.name,
            "file": rel_path,
            "line": node.lineno,
            "category": _classify_name(node.name, rel_path),
            "risk_level": _infer_risk(node.name),
            "owner": _infer_owner(rel_path),
            "fields": fields,
        })
    return results


def _extract_dataclass_fields(node: ast.ClassDef) -> List[str]:
    fields: List[str] = []
    for stmt in node.body:
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            fields.append(stmt.target.id)
        elif isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name):
                    fields.append(target.id)
    return fields


def _extract_event_bus_calls(tree: ast.AST, rel_path: str) -> List[Dict[str, Any]]:
    calls: List[Dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute):
            continue
        if func.attr not in {"publish", "subscribe", "unsubscribe"}:
            continue
        receiver = _name_of(func.value)
        if receiver and not _looks_like_event_bus(receiver):
            continue
        calls.append({
            "file": rel_path,
            "line": node.lineno,
            "method": func.attr,
            "receiver": receiver or "",
            "event": _event_arg_name(node),
        })
    return calls


def _name_of(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _name_of(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def _looks_like_event_bus(receiver: str) -> bool:
    lowered = receiver.lower()
    return "event_bus" in lowered or "eventbus" in lowered or lowered.endswith(".bus") or lowered == "bus"


def _event_arg_name(node: ast.Call) -> str:
    if not node.args:
        return ""
    arg = node.args[0]
    if isinstance(arg, ast.Call):
        return _name_of(arg.func)
    return _name_of(arg)


def _classify_name(name: str, rel_path: str) -> str:
    lowered = name.lower()
    module = rel_path.lower()
    if any(token in lowered for token in ("result", "complete", "completed", "response", "status")):
        return "result"
    if any(token in lowered for token in ("request", "control", "command", "move", "stop", "goal", "enter", "exit", "execute", "abort", "reload")):
        return "command"
    if any(token in lowered for token in ("scan", "odometry", "sensor", "telemetry", "stream", "update")):
        return "telemetry"
    if "simulation" in module or "debug" in lowered:
        return "debug"
    return "domain"


def _infer_risk(name: str) -> str:
    lowered = name.lower()
    if "fatal" in lowered or "emergency" in lowered:
        return "dangerous"
    if any(token in lowered for token in ("move", "goal", "motion", "teleop", "presetaction", "activation", "shutdown")):
        return "needs_confirm"
    return "safe"


def _infer_owner(rel_path: str) -> str:
    parts = Path(rel_path).parts
    if "sub" in parts:
        index = parts.index("sub")
        if index + 1 < len(parts):
            return parts[index + 1]
    if "event" in parts:
        index = parts.index("event")
        if index + 1 < len(parts):
            return Path(parts[index + 1]).stem
    return "core"


if __name__ == "__main__":
    raise SystemExit(main())
