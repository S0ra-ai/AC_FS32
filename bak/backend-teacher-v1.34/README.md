# backend/teacher 归档（v1.34）

## 归档原因

智巡 ZhiXun 产品定位调整为机器人小车，自 v1.35 起移除健身/教师领域。
本目录是 `backend/teacher/` 在 v1.34 的最后快照（BE-01）。

## 归档内容

- `__init__.py`
- `router.py` —— 原 `/api/teacher/*` 路由
- `schemas.py` —— Pydantic schema

## 当前线上状态

- `/api/teacher/*` 在 backend 中已替换为 `backend/_deprecated/sunset.py` 提供的 410 Gone 占位
- Sunset 时间：**2026-05-27**（30 天后完全下线）

> 注意：`backend/database/models.py` 中的 `Teacher`/`Class`/`Task` ORM 模型与 `backend/admin/router.py`
> 中的教师管理接口暂未归档（仍由管理后台使用）。如后续彻底废弃需另起任务。

## 恢复方法（如需）

```powershell
cd E:\Project\AC_FS32
git mv bak/backend-teacher-v1.34/__init__.py backend/teacher/__init__.py
git mv bak/backend-teacher-v1.34/router.py    backend/teacher/router.py
git mv bak/backend-teacher-v1.34/schemas.py   backend/teacher/schemas.py
```

随后在 `backend/main.py::_mount_routers` 重新登记：

```python
("backend.teacher.router", "/api/teacher", "教师端"),
```

并移除 `backend/_deprecated/sunset.py` 中对 `/api/teacher` 的占位挂载。

## 关联

- 归档任务：BE-01
- 归档日期：2026-04-27
- 关联文档：`doc/PRODUCT_OVERVIEW.md`
