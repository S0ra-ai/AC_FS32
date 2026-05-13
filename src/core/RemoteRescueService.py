"""
:brief RES-06 远程救援服务
:desc 验证、审计并执行远程救援命令，提供日志拉取、状态快照和安全恢复入口。

:author Copilot
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.pub.event.lifecycle import SubmoduleReloadRequestEvent, SystemModeChangeEvent, SystemShutdownRequestEvent
from core.pub.event.remote_rescue import RemoteRescueCommandEvent, RemoteRescueResultEvent
from core.pub.states import (
    KEY_HAL_CAMERA_AVAILABLE,
    KEY_HAL_LIDAR_AVAILABLE,
    KEY_HAL_MICROPHONE_AVAILABLE,
    KEY_HAL_MOTOR_DRIVER_AVAILABLE,
    KEY_HAL_SPEAKER_AVAILABLE,
    KEY_SYSTEM_MODE,
    KEY_SYSTEM_RUNNING,
    SYSTEM_MODE_NORMAL,
    SYSTEM_MODE_SAFE,
)
from core.private.states import KEY_INTERNAL_SUBMODULES_STATUS, KEY_INTERNAL_UPTIME

logger = logging.getLogger("RemoteRescue")
audit_logger = logging.getLogger("RemoteRescue.audit")


class RemoteRescueService:
    """
    :brief RES-06 远程救援命令处理器
    :desc 只执行通过配置认证的救援命令；所有命令都会发布显式结果并写入审计日志。
    """

    SUPPORTED_COMMANDS = {
        "get_logs",
        "restart_module",
        "dump_state",
        "full_restart",
        "enter_safe_mode",
        "exit_degraded",
    }
    _SECRET_KEY_RE = re.compile(
        r"(?i)(password|passwd|pwd|token|secret|api[_-]?key|access[_-]?key|secret[_-]?key|authorization)"
        r"([\s:=]+)([^\s,;]+)"
    )
    _BEARER_RE = re.compile(r"(?i)Bearer\s+[A-Za-z0-9._~+/=-]+")
    _ASSIGNMENT_RE = re.compile(r"(?i)(password|token|secret|api[_-]?key)\s*=\s*([^\s]+)")

    def __init__(
        self,
        event_bus: EventBus,
        state_store: StateStore,
        config: Optional[Dict[str, Any]] = None,
        main_controller: Optional[Any] = None,
    ) -> None:
        self.event_bus = event_bus
        self.state_store = state_store
        self.main_controller = main_controller
        self.config = self._normalize_config(config or {})
        self._started = False
        self._seen_nonces: Dict[str, float] = {}

    @classmethod
    def from_system_config(
        cls,
        event_bus: EventBus,
        state_store: StateStore,
        system_config: Dict[str, Any],
        main_controller: Optional[Any] = None,
    ) -> "RemoteRescueService":
        res_cfg = (system_config.get("resilience", {}) or {}).get("remote_rescue", {}) or {}
        logging_cfg = system_config.get("logging", {}) or {}
        if "log_dir" not in res_cfg and logging_cfg.get("log_dir"):
            res_cfg = dict(res_cfg)
            res_cfg["log_dir"] = logging_cfg.get("log_dir")
        return cls(event_bus, state_store, res_cfg, main_controller=main_controller)

    @staticmethod
    def sign_shared_secret(
        secret: str,
        command_type: str,
        command_id: str,
        params: Optional[Dict[str, Any]],
        device_id: str,
        timestamp: float,
        nonce: str,
    ) -> str:
        canonical = RemoteRescueService._canonical_auth_payload(
            command_type=command_type,
            command_id=command_id,
            params=params or {},
            device_id=device_id,
            timestamp=timestamp,
            nonce=nonce,
        )
        return hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()

    def start(self) -> None:
        if self._started:
            return
        if not self.config.get("enabled", False):
            logger.info("[RemoteRescue] Disabled by config")
            return
        self.event_bus.subscribe(RemoteRescueCommandEvent, self.handle_command_event)
        self._started = True
        logger.info("[RemoteRescue] Service enabled; auth_mode=%s", self.config.get("auth", {}).get("mode"))

    def shutdown(self) -> None:
        if not self._started:
            return
        self.event_bus.unsubscribe(RemoteRescueCommandEvent, self.handle_command_event)
        self._started = False

    def handle_command_event(self, event: RemoteRescueCommandEvent) -> RemoteRescueResultEvent:
        command = (event.command_type or "").strip()
        self._audit("received", event, success=None, message="command received")
        try:
            if not self.config.get("enabled", False):
                raise RemoteRescueError("remote_rescue_disabled", "Remote rescue is disabled")
            if command not in self.SUPPORTED_COMMANDS:
                raise RemoteRescueError("unsupported_command", f"Unsupported remote rescue command: {command}")
            allowed = set(self.config.get("allowed_commands") or self.SUPPORTED_COMMANDS)
            if command not in allowed:
                raise RemoteRescueError("command_not_allowed", f"Command not allowed by config: {command}")

            ok, error_code, message = self._authenticate(event)
            if not ok:
                raise RemoteRescueError(error_code, message)

            result = self._execute(command, event)
            result_event = self._publish_result(
                event,
                success=True,
                status=result.pop("status", "succeeded"),
                message=result.pop("message", "ok"),
                result=result,
            )
            self._audit("result", event, success=True, message=result_event.message)
            return result_event
        except RemoteRescueError as exc:
            result_event = self._publish_result(
                event,
                success=False,
                status="failed",
                message=exc.message,
                result={},
                error_code=exc.code,
            )
            self._audit("failure", event, success=False, message=f"{exc.code}: {exc.message}")
            return result_event
        except Exception as exc:
            logger.exception("[RemoteRescue] Command failed unexpectedly")
            result_event = self._publish_result(
                event,
                success=False,
                status="failed",
                message=str(exc),
                result={},
                error_code="internal_error",
            )
            self._audit("failure", event, success=False, message=f"internal_error: {exc}")
            return result_event

    def _execute(self, command: str, event: RemoteRescueCommandEvent) -> Dict[str, Any]:
        if command == "get_logs":
            return self._cmd_get_logs(event.params)
        if command == "dump_state":
            return self._cmd_dump_state()
        if command == "restart_module":
            return self._cmd_restart_module(event)
        if command == "full_restart":
            return self._cmd_full_restart(event)
        if command == "enter_safe_mode":
            return self._cmd_set_mode(event, SYSTEM_MODE_SAFE, "remote_rescue_enter_safe_mode")
        if command == "exit_degraded":
            return self._cmd_set_mode(event, SYSTEM_MODE_NORMAL, "remote_rescue_exit_degraded")
        raise RemoteRescueError("unsupported_command", f"Unsupported command: {command}")

    def _cmd_get_logs(self, params: Dict[str, Any]) -> Dict[str, Any]:
        limits = self.config.get("log_limits", {}) or {}
        max_bytes = self._clamp_int(params.get("max_bytes"), 1, int(limits.get("max_bytes", 65536)))
        max_lines = self._clamp_int(params.get("max_lines"), 1, int(limits.get("max_lines", 500)))
        max_files = self._clamp_int(params.get("max_files"), 1, int(limits.get("max_files", 3)))
        requested = str(params.get("file", "")).strip()

        log_dir = self._log_dir()
        if not log_dir.exists():
            raise RemoteRescueError("log_dir_missing", f"Log directory not found: {log_dir}")

        files = self._select_log_files(log_dir, requested, max_files)
        if not files:
            raise RemoteRescueError("log_file_missing", "No readable log files matched request")

        remaining = max_bytes
        logs = []
        for file_path in files:
            if remaining <= 0:
                break
            content, truncated = self._read_tail(file_path, remaining, max_lines)
            content = self.redact_text(content)
            encoded_len = len(content.encode("utf-8"))
            remaining = max(0, remaining - encoded_len)
            logs.append(
                {
                    "file": file_path.name,
                    "content": content,
                    "truncated": truncated or remaining == 0,
                    "bytes": encoded_len,
                }
            )

        return {
            "status": "succeeded",
            "message": "logs_collected",
            "logs": logs,
            "limit_bytes": max_bytes,
            "limit_lines": max_lines,
        }

    def _cmd_dump_state(self) -> Dict[str, Any]:
        keys = sorted(self.state_store.keys())
        states = {key: self._safe_json_value(self.state_store.get(key)) for key in keys}
        states = self._redact_obj(states)
        modules = dict(self.state_store.get(KEY_INTERNAL_SUBMODULES_STATUS, {}) or {})
        if self.main_controller is not None and hasattr(self.main_controller, "submodules"):
            modules.update({name: modules.get(name, "loaded") for name in self.main_controller.submodules.keys()})

        hal = {
            "camera": bool(self.state_store.get(KEY_HAL_CAMERA_AVAILABLE, False)),
            "microphone": bool(self.state_store.get(KEY_HAL_MICROPHONE_AVAILABLE, False)),
            "speaker": bool(self.state_store.get(KEY_HAL_SPEAKER_AVAILABLE, False)),
            "motor_driver": bool(self.state_store.get(KEY_HAL_MOTOR_DRIVER_AVAILABLE, False)),
            "lidar": bool(self.state_store.get(KEY_HAL_LIDAR_AVAILABLE, False)),
        }
        uptime = self.state_store.get(KEY_INTERNAL_UPTIME, None)
        if self.main_controller is not None and hasattr(self.main_controller, "get_uptime"):
            try:
                uptime = self.main_controller.get_uptime()
            except Exception:
                pass

        return {
            "status": "succeeded",
            "message": "state_dump_collected",
            "system": {
                "mode": self.state_store.get(KEY_SYSTEM_MODE, "UNKNOWN"),
                "running": bool(self.state_store.get(KEY_SYSTEM_RUNNING, False)),
                "uptime_seconds": uptime,
            },
            "modules": modules,
            "hal": hal,
            "states": states,
        }

    def _cmd_restart_module(self, event: RemoteRescueCommandEvent) -> Dict[str, Any]:
        module_name = str(event.params.get("module") or event.params.get("module_name") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_]+", module_name):
            raise RemoteRescueError("invalid_module", "module/module_name is required and must be snake_case")

        if self.main_controller is not None and hasattr(self.main_controller, "submodules"):
            submodules = getattr(self.main_controller, "submodules", {}) or {}
            configs = getattr(self.main_controller, "submodule_configs", {}) or {}
            if module_name not in submodules and module_name not in configs:
                raise RemoteRescueError("module_not_found", f"Module not found: {module_name}")

        self.event_bus.publish(
            SubmoduleReloadRequestEvent(
                source="RemoteRescue",
                module_name=module_name,
                reason="remote_rescue_restart_module",
                detail=f"command_id={event.command_id}",
                preserve_config=True,
            )
        )
        return {
            "status": "accepted",
            "message": "module_restart_requested",
            "module": module_name,
        }

    def _cmd_full_restart(self, event: RemoteRescueCommandEvent) -> Dict[str, Any]:
        timeout = float(event.params.get("timeout", self.config.get("full_restart_timeout_seconds", 10.0)))
        self.event_bus.publish(
            SystemShutdownRequestEvent(
                source="RemoteRescue",
                reason="remote_rescue_full_restart",
                detail=f"command_id={event.command_id}; process manager should restart the process",
                graceful=True,
                timeout=timeout,
            )
        )
        return {
            "status": "accepted",
            "message": "full_restart_requested",
            "restart_model": "graceful_shutdown_then_process_manager_restart",
            "timeout": timeout,
        }

    def _cmd_set_mode(self, event: RemoteRescueCommandEvent, mode: str, reason: str) -> Dict[str, Any]:
        old_mode = str(self.state_store.get(KEY_SYSTEM_MODE, SYSTEM_MODE_NORMAL))
        changed = old_mode != mode
        if self.main_controller is not None and hasattr(self.main_controller, "_transition_system_mode"):
            changed = bool(self.main_controller._transition_system_mode(mode, reason, source="RemoteRescue"))
        else:
            self.state_store.set(KEY_SYSTEM_MODE, mode)
            if changed:
                self.event_bus.publish(
                    SystemModeChangeEvent(
                        source="RemoteRescue",
                        old_mode=old_mode,
                        new_mode=mode,
                        reason=reason,
                        detail=f"command_id={event.command_id}",
                    )
                )
        return {
            "status": "succeeded",
            "message": "system_mode_updated",
            "old_mode": old_mode,
            "new_mode": mode,
            "changed": changed,
        }

    def _authenticate(self, event: RemoteRescueCommandEvent) -> Tuple[bool, str, str]:
        auth_cfg = self.config.get("auth", {}) or {}
        mode = str(auth_cfg.get("mode", "shared_secret")).strip().lower()
        auth = event.auth or {}
        if mode in ("", "none"):
            return False, "auth_required", "Remote rescue refuses unauthenticated commands"
        if mode == "shared_secret":
            return self._authenticate_shared_secret(event, auth_cfg, auth)
        if mode == "backend_token":
            expected = str(auth_cfg.get("backend_token", ""))
            token = str(auth.get("token") or event.raw_payload.get("token") or "")
            if expected and hmac.compare_digest(token, expected):
                return True, "", ""
            return False, "invalid_token", "Invalid backend token"
        return False, "unsupported_auth_mode", f"Unsupported auth mode: {mode}"

    def _authenticate_shared_secret(
        self,
        event: RemoteRescueCommandEvent,
        auth_cfg: Dict[str, Any],
        auth: Dict[str, Any],
    ) -> Tuple[bool, str, str]:
        secret = str(auth_cfg.get("shared_secret") or os.environ.get("AC_FS32_REMOTE_RESCUE_SECRET", ""))
        if not secret:
            return False, "auth_config_missing", "remote_rescue.auth.shared_secret is required"
        signature = str(auth.get("signature") or event.raw_payload.get("signature") or "")
        timestamp = auth.get("timestamp", event.raw_payload.get("timestamp"))
        nonce = str(auth.get("nonce") or event.raw_payload.get("nonce") or "")
        if not signature or timestamp is None or not nonce:
            return False, "signature_required", "signature, timestamp and nonce are required"
        try:
            ts = float(timestamp)
        except (TypeError, ValueError):
            return False, "invalid_timestamp", "timestamp must be numeric"
        max_skew = float(auth_cfg.get("max_clock_skew_seconds", 300))
        if abs(time.time() - ts) > max_skew:
            return False, "timestamp_out_of_range", "timestamp is outside allowed clock skew"
        self._purge_old_nonces(max_skew)
        if nonce in self._seen_nonces:
            return False, "replay_detected", "nonce has already been used"
        expected = self.sign_shared_secret(
            secret=secret,
            command_type=event.command_type,
            command_id=event.command_id,
            params=event.params,
            device_id=event.device_id,
            timestamp=ts,
            nonce=nonce,
        )
        if not hmac.compare_digest(signature, expected):
            return False, "invalid_signature", "Invalid remote rescue signature"
        self._seen_nonces[nonce] = time.time()
        return True, "", ""

    @staticmethod
    def _canonical_auth_payload(
        command_type: str,
        command_id: str,
        params: Dict[str, Any],
        device_id: str,
        timestamp: float,
        nonce: str,
    ) -> str:
        payload = {
            "command": command_type,
            "command_id": command_id,
            "device_id": device_id,
            "nonce": nonce,
            "params": params or {},
            "timestamp": float(timestamp),
        }
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    def _publish_result(
        self,
        event: RemoteRescueCommandEvent,
        success: bool,
        status: str,
        message: str,
        result: Dict[str, Any],
        error_code: str = "",
    ) -> RemoteRescueResultEvent:
        result_event = RemoteRescueResultEvent(
            source="RemoteRescue",
            command_type=event.command_type,
            command_id=event.command_id,
            success=success,
            status=status,
            message=message,
            result=result,
            device_id=event.device_id,
            operator_id=event.operator_id,
            error_code=error_code,
        )
        self.event_bus.publish(result_event)
        return result_event

    def _audit(self, stage: str, event: RemoteRescueCommandEvent, success: Optional[bool], message: str) -> None:
        audit_logger.info(
            "stage=%s command=%s command_id=%s device_id=%s operator_id=%s success=%s message=%s",
            stage,
            event.command_type,
            event.command_id,
            event.device_id,
            event.operator_id,
            success,
            self.redact_text(message),
        )

    def _normalize_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        cfg = dict(config)
        cfg.setdefault("enabled", False)
        cfg.setdefault("allowed_commands", sorted(self.SUPPORTED_COMMANDS))
        cfg.setdefault("full_restart_timeout_seconds", 10.0)
        cfg.setdefault("auth", {})
        cfg["auth"].setdefault("mode", "shared_secret")
        cfg["auth"].setdefault("max_clock_skew_seconds", 300)
        cfg.setdefault("log_limits", {})
        cfg["log_limits"].setdefault("max_bytes", 65536)
        cfg["log_limits"].setdefault("max_lines", 500)
        cfg["log_limits"].setdefault("max_files", 3)
        cfg.setdefault("log_dir", "logs")
        return cfg

    def _log_dir(self) -> Path:
        raw = Path(str(self.config.get("log_dir", "logs")))
        if raw.is_absolute():
            return raw
        try:
            from config import PROJECT_ROOT

            return PROJECT_ROOT / raw
        except Exception:
            return Path.cwd() / raw

    def _select_log_files(self, log_dir: Path, requested: str, max_files: int) -> list[Path]:
        if requested:
            name = Path(requested).name
            candidate = (log_dir / name).resolve()
            if log_dir.resolve() not in candidate.parents and candidate != log_dir.resolve():
                raise RemoteRescueError("invalid_log_file", "Requested log file escapes log_dir")
            return [candidate] if candidate.is_file() else []
        candidates = [p for p in log_dir.iterdir() if p.is_file() and p.suffix.lower() in {".log", ".txt"}]
        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return candidates[:max_files]

    def _read_tail(self, file_path: Path, max_bytes: int, max_lines: int) -> Tuple[str, bool]:
        size = file_path.stat().st_size
        read_size = min(size, max_bytes)
        with file_path.open("rb") as f:
            if size > read_size:
                f.seek(size - read_size)
            data = f.read(read_size)
        text = data.decode("utf-8", errors="replace")
        lines = text.splitlines()[-max_lines:]
        truncated = size > read_size or len(text.splitlines()) > len(lines)
        return "\n".join(lines), truncated

    @classmethod
    def redact_text(cls, text: str) -> str:
        text = cls._BEARER_RE.sub("Bearer [REDACTED]", text)
        text = cls._SECRET_KEY_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", text)
        text = cls._ASSIGNMENT_RE.sub(lambda m: f"{m.group(1)}=[REDACTED]", text)
        return text

    def _redact_obj(self, value: Any) -> Any:
        if isinstance(value, dict):
            redacted = {}
            for key, item in value.items():
                if re.search(r"(?i)(password|token|secret|api[_-]?key|authorization)", str(key)):
                    redacted[key] = "[REDACTED]"
                else:
                    redacted[key] = self._redact_obj(item)
            return redacted
        if isinstance(value, list):
            return [self._redact_obj(item) for item in value]
        if isinstance(value, str):
            return self.redact_text(value)
        return value

    def _safe_json_value(self, value: Any) -> Any:
        try:
            json.dumps(value, ensure_ascii=False)
            return value
        except Exception:
            return repr(value)

    @staticmethod
    def _clamp_int(value: Any, minimum: int, maximum: int) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            parsed = maximum
        return max(minimum, min(parsed, maximum))

    def _purge_old_nonces(self, max_age: float) -> None:
        now = time.time()
        expired = [nonce for nonce, seen_at in self._seen_nonces.items() if now - seen_at > max_age]
        for nonce in expired:
            self._seen_nonces.pop(nonce, None)


class RemoteRescueError(Exception):
    """远程救援命令错误，必须反馈给调用方。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
