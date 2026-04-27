'''
:brief BE-02 后端启动 smoke 测试
:desc 使用 fastapi.testclient.TestClient 启动应用并：
        1) 校验 /health, /ready, /docs, /openapi.json
        2) 枚举 OpenAPI paths，对每个无路径参数且无必填 query 的 GET 端点尝试调用，
           统计 status_code 分布；500 视为失败
        3) 验证 deprecated 路由 /api/fitness/*, /api/teacher/* 返回 410
        4) 对所有 /ws/* WebSocket 端点尝试握手
        5) 输出 JSON + Markdown 报告至 docs/api/SMOKE_REPORT.md

:author AC_FS32
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief BE-02 初版
'''

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

# 将项目根加入 sys.path，便于 `python scripts/smoke/backend_startup.py` 直接运行
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

OK_STATUS = {200, 201, 202, 204, 401, 403, 404, 405, 410, 422}
REPORT_PATH = ROOT / "docs" / "api" / "SMOKE_REPORT.md"


def _has_required_query(op: dict) -> bool:
    for p in op.get("parameters", []) or []:
        if p.get("in") == "query" and p.get("required"):
            return True
    return False


def _path_has_param(path: str) -> bool:
    return "{" in path


def main() -> int:
    print("[BE-02] 导入 backend.main:app ...")
    from backend.main import app  # noqa: E402

    issues: list[str] = []
    fixes: list[str] = []  # 占位（本脚本仅检测）

    print("[BE-02] 启动 TestClient ...")
    with TestClient(app) as client:
        # 1) 基础端点
        basic = {}
        for path in ["/health", "/ready", "/docs", "/openapi.json", "/api/health"]:
            try:
                r = client.get(path)
                basic[path] = r.status_code
            except Exception as e:  # noqa: BLE001
                basic[path] = f"EXC:{e}"
                issues.append(f"{path} 抛异常: {e}")

        # OpenAPI paths
        openapi = client.get("/openapi.json").json()
        paths = openapi.get("paths", {})
        path_count = len(paths)
        op_count = sum(len(v) for v in paths.values())
        print(f"[BE-02] OpenAPI paths={path_count} operations={op_count}")

        # 2) 枚举 GET 端点
        get_results: list[dict] = []
        status_counter: Counter = Counter()
        skipped: list[str] = []
        failures_500: list[dict] = []

        for path, methods in paths.items():
            get_op = methods.get("get")
            if not get_op:
                continue
            if _path_has_param(path):
                skipped.append(f"{path} (含路径参数)")
                continue
            if _has_required_query(get_op):
                skipped.append(f"{path} (需必填 query)")
                continue
            try:
                r = client.get(path)
                code = r.status_code
                status_counter[code] += 1
                row = {"path": path, "status": code}
                if code == 500:
                    row["body"] = r.text[:500]
                    failures_500.append(row)
                    issues.append(f"GET {path} → 500")
                elif code not in OK_STATUS:
                    row["body"] = r.text[:200]
                get_results.append(row)
            except Exception as e:  # noqa: BLE001
                get_results.append({"path": path, "status": f"EXC:{e}"})
                issues.append(f"GET {path} 抛异常: {e}")

        # 3) deprecated 路由验证
        dep_results = {}
        for p in ["/api/fitness/anything", "/api/teacher/anything", "/api/fitness/", "/api/teacher/"]:
            try:
                r = client.get(p)
                dep_results[p] = {
                    "status": r.status_code,
                    "sunset": r.headers.get("sunset"),
                    "deprecation": r.headers.get("deprecation"),
                }
                if r.status_code != 410:
                    issues.append(f"deprecated {p} 期望 410 实际 {r.status_code}")
            except Exception as e:  # noqa: BLE001
                dep_results[p] = {"status": f"EXC:{e}"}
                issues.append(f"deprecated {p} 抛异常: {e}")

        # 4) WebSocket 握手测试
        ws_endpoints = [
            ("/ws", {}),
            ("/ws/fitness", {}),
            ("/ws/stream/test-device", {}),
            ("/ws/monitor/test-device", {}),
            ("/api/conversation/ws/test-device", {}),
        ]
        ws_results: list[dict] = []
        for path, _ in ws_endpoints:
            entry = {"path": path}
            try:
                with client.websocket_connect(path) as ws:
                    entry["handshake"] = "ok"
                    # 尝试读 1 条消息（如 deprecated 端点会主动 send_json 后 close）
                    try:
                        msg = ws.receive_text(timeout=0.5) if hasattr(ws, "receive_text") else None
                        entry["first_message"] = (msg or "")[:200] if isinstance(msg, str) else None
                    except Exception:  # noqa: BLE001
                        entry["first_message"] = None
                ws_results.append(entry)
            except Exception as e:  # noqa: BLE001
                # WebSocketDisconnect(code=1008) 也是合法握手后关闭，区分一下
                etxt = type(e).__name__ + ":" + str(e)[:200]
                if "1008" in etxt or "1000" in etxt or "Disconnect" in etxt:
                    entry["handshake"] = "ok-then-closed"
                    entry["close"] = etxt
                else:
                    entry["handshake"] = "fail"
                    entry["error"] = etxt
                    issues.append(f"WS {path} 握手失败: {etxt}")
                ws_results.append(entry)

        # 4.1) BE-04 WebSocket 心跳 / 认证 close code 契约
        ws_contract: list[dict] = []
        for path in ["/ws", "/ws/monitor/test-device"]:
            entry = {"path": path, "check": "ping_pong"}
            try:
                with client.websocket_connect(path) as ws:
                    ws.send_json({"type": "ping", "timestamp": 123})
                    msg = ws.receive_json()
                    entry["message"] = msg
                    if msg.get("type") != "pong":
                        issues.append(f"WS {path} ping 期望 pong 实际 {msg}")
                        entry["status"] = "fail"
                    else:
                        entry["status"] = "ok"
            except Exception as e:  # noqa: BLE001
                entry["status"] = "fail"
                entry["error"] = type(e).__name__ + ":" + str(e)[:200]
                issues.append(f"WS {path} ping/pong 失败: {entry['error']}")
            ws_contract.append(entry)

        auth_entry = {"path": "/api/conversation/ws/test-device", "check": "auth_close_code"}
        try:
            with client.websocket_connect("/api/conversation/ws/test-device"):
                auth_entry["status"] = "fail"
                issues.append("WS conversation 未携带 token 时不应建立连接")
        except Exception as e:  # noqa: BLE001
            code = getattr(e, "code", None)
            auth_entry["close_code"] = code
            auth_entry["reason"] = getattr(e, "reason", "")
            if code == 4000:
                auth_entry["status"] = "ok"
            else:
                auth_entry["status"] = "fail"
                issues.append(f"WS conversation 未认证 close code 期望 4000 实际 {code}")
        ws_contract.append(auth_entry)

    # ── 汇总报告 ──────────────────────────────────────────
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "openapi": {"path_count": path_count, "operation_count": op_count},
        "basic": basic,
        "get_status_distribution": dict(status_counter),
        "get_500_count": len(failures_500),
        "get_500": failures_500,
        "skipped_get_count": len(skipped),
        "deprecated": dep_results,
        "websocket": ws_results,
        "websocket_contract": ws_contract,
        "issues": issues,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    md_lines: list[str] = []
    md_lines.append("# BE-02 后端启动 Smoke 报告")
    md_lines.append("")
    md_lines.append(f"- 生成时间: `{summary['generated_at']}`")
    md_lines.append(f"- OpenAPI paths: **{path_count}**, operations: **{op_count}**")
    md_lines.append(f"- GET 500 数量: **{len(failures_500)}**")
    md_lines.append(f"- 阻塞性问题: **{len(issues)}**")
    md_lines.append("")
    md_lines.append("## 1. 基础端点")
    md_lines.append("")
    md_lines.append("| 端点 | 状态码 |")
    md_lines.append("|------|--------|")
    for k, v in basic.items():
        md_lines.append(f"| `{k}` | {v} |")
    md_lines.append("")
    md_lines.append("## 2. GET 端点状态分布")
    md_lines.append("")
    md_lines.append("| status_code | 数量 |")
    md_lines.append("|-------------|------|")
    for code, cnt in sorted(status_counter.items(), key=lambda x: str(x[0])):
        md_lines.append(f"| {code} | {cnt} |")
    md_lines.append("")
    md_lines.append(f"跳过（路径参数 / 必填 query）: **{len(skipped)}** 个")
    md_lines.append("")
    if failures_500:
        md_lines.append("### 2.1 500 错误明细")
        md_lines.append("")
        for row in failures_500:
            md_lines.append(f"- `{row['path']}` → 500")
            md_lines.append(f"  ```\n  {row.get('body','')}\n  ```")
        md_lines.append("")
    md_lines.append("## 3. Deprecated 路由验证 (BE-01)")
    md_lines.append("")
    md_lines.append("| 路径 | 状态码 | Sunset | Deprecation |")
    md_lines.append("|------|--------|--------|-------------|")
    for p, info in dep_results.items():
        md_lines.append(
            f"| `{p}` | {info.get('status')} | {info.get('sunset','-')} | {info.get('deprecation','-')} |"
        )
    md_lines.append("")
    md_lines.append("## 4. WebSocket 握手")
    md_lines.append("")
    md_lines.append("| 端点 | 握手 | 备注 |")
    md_lines.append("|------|------|------|")
    for w in ws_results:
        note = w.get("first_message") or w.get("close") or w.get("error") or ""
        md_lines.append(f"| `{w['path']}` | {w.get('handshake')} | {str(note)[:120]} |")
    md_lines.append("")
    md_lines.append("### 4.1 BE-04 WebSocket 契约")
    md_lines.append("")
    md_lines.append("| 端点 | 检查 | 结果 | 备注 |")
    md_lines.append("|------|------|------|------|")
    for w in ws_contract:
        note = w.get("message") or w.get("close_code") or w.get("error") or ""
        md_lines.append(f"| `{w['path']}` | {w.get('check')} | {w.get('status')} | {str(note)[:120]} |")
    md_lines.append("")
    md_lines.append("## 5. 阻塞性问题")
    md_lines.append("")
    if issues:
        for it in issues:
            md_lines.append(f"- {it}")
    else:
        md_lines.append("- 无")
    md_lines.append("")
    md_lines.append("## 6. 修改 / 新增文件")
    md_lines.append("")
    md_lines.append("- `backend/health.py` — 提供 `/health`, `/ready` 顶层探针")
    md_lines.append("- `backend/main.py` — OpenAPI 元数据、health 路由与 BE-04 WebSocket 心跳接入")
    md_lines.append("- `backend/ws/protocol.py` — BE-04 WebSocket close code、ping/pong、idle timeout 契约")
    md_lines.append("- `backend/compute_worker.py` — BE-06 compute worker 队列处理、恢复与本地 artifact 生成")
    md_lines.append("- `backend/mapping/router.py` — BE-06 job status / enqueue / cancel / artifact 查询端点")
    md_lines.append("- `scripts/smoke/backend_startup.py` — BE-02 smoke + BE-04 WS 契约检查")
    md_lines.append("- `scripts/smoke/compute_worker.py` — BE-06 worker API/产物/失败态 smoke")
    md_lines.append("- `docs/api/SMOKE_REPORT.md` — 本报告（可重跑覆盖）")
    md_lines.append("- `docs/api/COMPUTE_WORKER.md` — BE-06 worker 启动、配置与 API 契约")
    md_lines.append("")
    md_lines.append("## 7. 未解决项 / TODO")
    md_lines.append("")
    md_lines.append("- 含路径参数 / 必填 query 的 GET 端点未自动覆盖，需后续业务级测试补齐")
    md_lines.append("- POST/PUT/DELETE 端点未在 smoke 中调用（避免副作用）")

    REPORT_PATH.write_text("\n".join(md_lines), encoding="utf-8")
    json_path = REPORT_PATH.with_suffix(".json")
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[BE-02] 报告已写入: {REPORT_PATH}")
    print(f"[BE-02] JSON 已写入: {json_path}")
    print(f"[BE-02] 阻塞性问题: {len(issues)}, GET 500: {len(failures_500)}")

    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
