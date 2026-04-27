'''
:brief MotorDriver 硬件看门狗喂狗机制单元测试 (RES-01)
:desc
    本测试不依赖真实串口, 通过 Mock 替换 MotorDriver 内部 _port,
    验证以下行为:
      1) start_watchdog 后喂狗线程按 200ms 节奏调用 _port.write
      2) 第一帧为 RESET (SubCmd=0x01), 之后均为 HEARTBEAT (0x00)
      3) stop_watchdog 后无任何残留写入 (静默期)
      4) 串口写入连续失败到达阈值时发布 SubsystemErrorEvent

:author AI
:date 2026/04/30
:version 1.0.0
'''
from __future__ import annotations

import sys
import time
import threading
from pathlib import Path
from unittest.mock import MagicMock

import pytest

PROJECT_SRC = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_SRC))

from core.hal.motor_driver import (  # noqa: E402
    MotorDriver,
    PacketFunction,
    WatchdogSubCommand,
)
from core.EventBus import EventBus  # noqa: E402
from core.StateStore import StateStore  # noqa: E402
from core.pub.event.errors import SubsystemErrorEvent  # noqa: E402


# ---------- 测试夹具 ----------

def _build_driver(write_side_effect=None):
    '''构造一个不打开真实串口、但 _port 已被 Mock 的 MotorDriver'''
    drv = MotorDriver(device="MOCK", baudrate=1000000, timeout=0.1)
    mock_port = MagicMock()
    mock_port.is_open = True
    if write_side_effect is not None:
        mock_port.write.side_effect = write_side_effect
    drv._port = mock_port
    drv._is_open = True
    return drv, mock_port


def _decode_subcmd(call_bytes: bytes) -> int:
    '''从写入字节流提取 SubCmd: 0xAA 0x55 FuncID Length SubCmd CRC8'''
    assert len(call_bytes) == 6, f"watchdog frame length must be 6, got {len(call_bytes)}"
    assert call_bytes[0] == 0xAA and call_bytes[1] == 0x55
    assert call_bytes[2] == int(PacketFunction.PACKET_FUNC_WATCHDOG)
    assert call_bytes[3] == 0x01
    return call_bytes[4]


# ---------- 测试用例 ----------

def test_feed_watchdog_writes_correct_frame():
    drv, port = _build_driver()
    try:
        ok = drv.feed_watchdog(int(WatchdogSubCommand.SUBCMD_HEARTBEAT))
        assert ok is True
        port.write.assert_called_once()
        sent = port.write.call_args[0][0]
        assert _decode_subcmd(sent) == int(WatchdogSubCommand.SUBCMD_HEARTBEAT)
        assert drv._wd_last_feed_ts > 0
        assert drv._wd_fail_count == 0
    finally:
        drv._is_open = False


def test_start_watchdog_emits_reset_then_heartbeats():
    '''验证第一帧为 RESET 握手, 后续按 200ms 节奏发送 HEARTBEAT'''
    drv, port = _build_driver()
    drv.configure_watchdog(enabled=True, interval_ms=200, max_failures=5)
    try:
        assert drv.start_watchdog() is True
        # 等待 ~ 0.65s 即应有: RESET + 至少 3 次 HEARTBEAT (start 时 1 RESET, t=0/0.2/0.4/0.6)
        time.sleep(0.65)
        drv.stop_watchdog()
    finally:
        drv._is_open = False

    calls = [c[0][0] for c in port.write.call_args_list]
    assert len(calls) >= 4, f"expected >=4 frames, got {len(calls)}"
    sub_cmds = [_decode_subcmd(b) for b in calls]
    # 第一帧必须是 RESET
    assert sub_cmds[0] == int(WatchdogSubCommand.SUBCMD_RESET)
    # 其余应全部是 HEARTBEAT
    assert all(s == int(WatchdogSubCommand.SUBCMD_HEARTBEAT) for s in sub_cmds[1:])
    # 节奏检查: 总帧数应在 [4, 8] 之间 (容忍线程调度抖动)
    assert 4 <= len(calls) <= 8, f"frame count out of expected range: {len(calls)}"


def test_stop_watchdog_no_residual_writes():
    drv, port = _build_driver()
    drv.configure_watchdog(enabled=True, interval_ms=100, max_failures=5)
    try:
        drv.start_watchdog()
        time.sleep(0.25)
        drv.stop_watchdog()
        # 停止时刻的写入计数
        count_after_stop = port.write.call_count
        # 静默期: 1 秒内不应再有任何 write 调用
        time.sleep(1.0)
        assert port.write.call_count == count_after_stop, (
            f"watchdog still writing after stop: "
            f"{port.write.call_count - count_after_stop} extra calls"
        )
        assert drv._wd_active is False
        assert drv._wd_thread is None
    finally:
        drv._is_open = False


def test_consecutive_failures_publish_subsystem_error_event():
    '''串口连续写入失败到达阈值时, 应发布一次 SubsystemErrorEvent'''
    bus = EventBus()
    store = StateStore()
    received: list = []
    evt_received = threading.Event()

    def _on_err(e: SubsystemErrorEvent):
        if e.error_code == "HAL_WD_FAIL":
            received.append(e)
            evt_received.set()

    bus.subscribe(SubsystemErrorEvent, _on_err)

    drv, port = _build_driver(write_side_effect=OSError("mock serial write fail"))
    drv.attach_runtime(event_bus=bus, state_store=store)
    drv.configure_watchdog(enabled=True, interval_ms=50, max_failures=3)

    try:
        drv.start_watchdog()
        # 等待至少 3 次失败 + 一些缓冲
        assert evt_received.wait(timeout=3.0), \
            f"SubsystemErrorEvent not received in time; fail_count={drv._wd_fail_count}"
        drv.stop_watchdog()
    finally:
        drv._is_open = False
        bus.unsubscribe(SubsystemErrorEvent, _on_err)

    assert len(received) >= 1
    err = received[0]
    assert err.module == "hal.motor_driver"
    assert err.source == "MotorDriver"
    # 确认状态键被写入
    assert store.get("hal.motor_driver.watchdog_fail_count", 0) >= 3
    # 失败时不应更新 last_feed_ts
    assert store.get("hal.motor_driver.watchdog_last_feed_ts", -1.0) == 0.0


def test_disabled_watchdog_does_not_start():
    drv, port = _build_driver()
    drv.configure_watchdog(enabled=False)
    try:
        assert drv.start_watchdog() is False
        assert drv._wd_active is False
        time.sleep(0.3)
        port.write.assert_not_called()
    finally:
        drv._is_open = False


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
