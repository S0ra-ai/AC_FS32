# 智巡 ZhiXun · 产品定位说明（PRODUCT OVERVIEW）

> **现行定位**：智巡 ZhiXun 是一款 **机器人小车**（智能巡检 / 远程操控 / 感知融合 / 对话控制）。
> **不再覆盖**：健身互动（fitness）、教师端（teacher）、班级管理等教育场景。

## 重要时间线

| 版本 | 日期 | 变更 |
|------|------|------|
| ≤ v1.34 | 2026-04 | 历史版本同时支持 **机器人小车** + **健身互动** + **教师端** |
| **v1.35（当前主线）** | 2026-04-27 起 | **正式移除健身 / 教师领域**（BE-01 起一系列任务） |
| 30 天过渡期截止 | **2026-05-27** | `/api/fitness/*`、`/api/teacher/*`、`/ws/fitness` 占位完全下线 |

## v1.35 起移除的能力

- `/api/fitness/*` —— 运动会话、统计、排行榜
- `/api/teacher/*` —— 教师任务下发、班级统计
- `/ws/fitness` —— 健身实时数据广播
- `frontend/src/pages/fitness/`、`frontend/src/pages/teacher/`（待 PG-01~12 重写时清理）
- `frontend/src/api/modules/fitness.ts`、`teacher.ts`（已迁入 `_deprecated/`）

## 过渡期行为（30 天）

- HTTP：`/api/fitness/*`、`/api/teacher/*` 任意方法返回 **410 Gone**，响应头携带：
  - `Sunset: Wed, 27 May 2026 00:00:00 GMT`
  - `Deprecation: true`
  - `Link: </doc/PRODUCT_OVERVIEW.md>; rel="deprecation"`
- WebSocket：`/ws/fitness` 接入即推送 `{type: "deprecated", code: 410, sunset: "2026-05-27"}` 后以 `code=1008` 关闭
- 实现位置：`backend/_deprecated/sunset.py`

## 历史代码归档位置

| 模块 | 原路径 | 归档路径 |
|------|--------|----------|
| 健身后端 | `backend/fitness/` | `bak/backend-fitness-v1.34/` |
| 教师后端 | `backend/teacher/` | `bak/backend-teacher-v1.34/` |
| 健身前端 API | `frontend/src/api/modules/fitness.ts` | `frontend/src/api/_deprecated/fitness.ts` |
| 教师前端 API | `frontend/src/api/modules/teacher.ts` | `frontend/src/api/_deprecated/teacher.ts` |

恢复方法见各归档目录 README。

## 暂未清理的关联代码（已知遗留）

下列内容仍出现在主分支，将在后续任务（BE-02 / DB-01 等）评估是否一并清理：

- `backend/database/models.py` 中的 `Teacher` / `Class` / `Task` ORM 模型
- `backend/admin/router.py` 中的教师/班级管理接口（仍由管理后台使用）
- `backend/admin/schemas.py` 中的 `TeacherCreate` / `BindTeacherRequest` 等 schema
- `backend/mqtt_bridge/handlers/fitness.py`（订阅 `ac_fs32/+/fitness` MQTT 主题）
- `frontend/src/pages/fitness/`、`frontend/src/pages/teacher/`、`frontend/src/components/fitness-dashboard/`
- `frontend/src/pages/admin/teachers.vue`、`classes.vue`
- `doc/archive/releases/v1_4_0_fitness_system.md`（历史发布记录，保留以供溯源）

## 关联任务

- **BE-01**（本次）—— 归档 backend fitness/teacher 模块、建立 sunset 占位
- 后续：PG-01~12 前端页面重写、BE-02 数据模型清理、DB-01 数据迁移评估
