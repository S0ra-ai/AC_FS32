"""
:brief RES-06 远程救援服务测试
:desc 覆盖签名校验、状态快照、日志限制与模块重启事件发布。

:author Copilot
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本
"""

import shutil
import sys
import time
import unittest
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.EventBus import EventBus
from core.RemoteRescueService import RemoteRescueService
from core.StateStore import StateStore
from core.pub.event.lifecycle import SubmoduleReloadRequestEvent
from core.pub.event.remote_rescue import RemoteRescueCommandEvent, RemoteRescueResultEvent
from core.pub.states import KEY_SYSTEM_MODE, KEY_SYSTEM_RUNNING, SYSTEM_MODE_NORMAL
from core.private.states import KEY_INTERNAL_SUBMODULES_STATUS


class TestRemoteRescueService(unittest.TestCase):
    def setUp(self):
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.log_dir = Path(__file__).resolve().parents[3] / "data" / "test_remote_rescue_logs"
        if self.log_dir.exists():
            shutil.rmtree(self.log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.secret = "unit-test-shared-secret"
        self.service = RemoteRescueService(
            self.event_bus,
            self.state_store,
            {
                "enabled": True,
                "auth": {"mode": "shared_secret", "shared_secret": self.secret, "max_clock_skew_seconds": 3600},
                "log_dir": str(self.log_dir),
                "log_limits": {"max_bytes": 120, "max_lines": 5, "max_files": 2},
            },
        )
        self.results = []
        self.event_bus.subscribe(RemoteRescueResultEvent, self.results.append)

    def tearDown(self):
        if self.log_dir.exists():
            shutil.rmtree(self.log_dir)

    def _event(self, command, params=None, nonce="nonce-1", signature_secret=None):
        command_id = f"cmd-{nonce}"
        timestamp = time.time()
        signature = RemoteRescueService.sign_shared_secret(
            signature_secret or self.secret,
            command,
            command_id,
            params or {},
            "car-test",
            timestamp,
            nonce,
        )
        return RemoteRescueCommandEvent(
            source="test",
            command_type=command,
            command_id=command_id,
            params=params or {},
            device_id="car-test",
            operator_id="ops",
            auth={"mode": "shared_secret", "timestamp": timestamp, "nonce": nonce, "signature": signature},
        )

    def test_rejects_invalid_signature(self):
        event = self._event("dump_state", nonce="bad-signature", signature_secret="wrong")
        result = self.service.handle_command_event(event)
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, "invalid_signature")
        self.assertEqual(self.results[-1].command_id, event.command_id)

    def test_dump_state_redacts_secret_values(self):
        self.state_store.set(KEY_SYSTEM_MODE, SYSTEM_MODE_NORMAL)
        self.state_store.set(KEY_SYSTEM_RUNNING, True)
        self.state_store.set(KEY_INTERNAL_SUBMODULES_STATUS, {"controller": "running"})
        self.state_store.set("integration.api_token", "secret-token-value")
        result = self.service.handle_command_event(self._event("dump_state", nonce="dump-state"))
        self.assertTrue(result.success)
        self.assertEqual(result.result["system"]["mode"], SYSTEM_MODE_NORMAL)
        self.assertEqual(result.result["modules"]["controller"], "running")
        self.assertEqual(result.result["states"]["integration.api_token"], "[REDACTED]")

    def test_get_logs_applies_size_limit_and_redaction(self):
        log_file = self.log_dir / "system.log"
        log_file.write_text(
            "\n".join(
                [
                    "line 1 ok",
                    "line 2 token=abc123",
                    "line 3 password: hunter2",
                    "line 4 Bearer abc.def.ghi",
                    "line 5 end",
                    "line 6 overflow",
                ]
            ),
            encoding="utf-8",
        )
        result = self.service.handle_command_event(
            self._event(
                "get_logs",
                params={"max_bytes": 80, "max_lines": 4, "file": "system.log"},
                nonce="get-logs",
            )
        )
        self.assertTrue(result.success)
        content = result.result["logs"][0]["content"]
        self.assertLessEqual(result.result["logs"][0]["bytes"], 120)
        self.assertIn("[REDACTED]", content)
        self.assertNotIn("abc123", content)
        self.assertNotIn("hunter2", content)
        self.assertNotIn("abc.def.ghi", content)

    def test_restart_module_emits_reload_request(self):
        reloads = []
        self.event_bus.subscribe(SubmoduleReloadRequestEvent, reloads.append)
        result = self.service.handle_command_event(
            self._event(
                "restart_module",
                params={"module": "controller"},
                nonce="restart-module",
            )
        )
        self.assertTrue(result.success)
        self.assertEqual(result.status, "accepted")
        self.assertEqual(len(reloads), 1)
        self.assertEqual(reloads[0].module_name, "controller")
        self.assertEqual(reloads[0].reason, "remote_rescue_restart_module")


if __name__ == "__main__":
    unittest.main()
