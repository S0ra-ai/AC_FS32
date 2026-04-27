# backend/fitness 归档（v1.34）

## 归档原因

智巡 ZhiXun 产品定位调整为机器人小车，自 v1.35 起移除健身/教师领域。
本目录是 `backend/fitness/` 在 v1.34 的最后快照（BE-01）。

## 归档内容

- `__init__.py`
- `router.py` —— 原 `/api/fitness/*` 路由
- `schemas.py` —— Pydantic schema

## 当前线上状态

- `/api/fitness/*` 在 backend 中已替换为 `backend/_deprecated/sunset.py` 提供的 410 Gone 占位
- Sunset 时间：**2026-05-27**（30 天后完全下线）
- WebSocket `/ws/fitness` 接入即关闭并附 `code=1008, reason=endpoint deprecated`

## 恢复方法（如需）

```powershell
cd E:\Project\AC_FS32
git mv bak/backend-fitness-v1.34/__init__.py backend/fitness/__init__.py
git mv bak/backend-fitness-v1.34/router.py    backend/fitness/router.py
git mv bak/backend-fitness-v1.34/schemas.py   backend/fitness/schemas.py
```

随后在 `backend/main.py::_mount_routers` 重新登记：

```python
("backend.fitness.router", "/api/fitness", "健身"),
```

并移除 `backend/_deprecated/sunset.py` 中对 `/api/fitness` 的占位挂载。

## 关联

- 归档任务：BE-01
- 归档日期：2026-04-27
- 关联文档：`doc/PRODUCT_OVERVIEW.md`
