# BE-06 Compute Worker 集成

## 1. 目标

BE-06 为智巡机器人小车后端提供建图 / 自主任务的异步算力任务通道：FastAPI 只负责创建 `compute_mapping_jobs` 队列记录和查询状态，长耗时处理由 worker 线程或独立进程轮询数据库执行，避免阻塞请求处理线程。

## 2. 运行模式

### 2.1 推荐：独立进程

```powershell
uv run python scripts\run_compute_worker.py
```

常用参数：

| 参数 | 说明 |
|------|------|
| `--once` | 只处理一个 `queued` 任务，适合 smoke / CI |
| `--recover-only` | 只恢复长时间停留在 `running` / `uploading_artifact` 的中断任务 |
| `--cleanup-orphans` | 启动前清理本地过期孤儿 artifact 文件 |

### 2.2 可选：FastAPI 内嵌线程

默认关闭，避免多副本 API 服务重复抢占任务。开发机可通过环境变量启用：

```powershell
$env:COMPUTE_WORKER_AUTOSTART="true"
uv run uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

关闭时 FastAPI lifespan 会调用 `stop_app_worker()`，后台线程通过 `threading.Event` 优雅退出。

## 3. 配置

| 环境变量 | 默认值 | 说明 |
|----------|--------|------|
| `COMPUTE_WORKER_AUTOSTART` | `false` | 是否随 FastAPI 启动内嵌 worker 线程 |
| `COMPUTE_WORKER_POLL_INTERVAL_SECONDS` | `2.0` | 独立进程 / 线程空闲轮询间隔 |
| `COMPUTE_WORKER_CLAIM_TIMEOUT_SECONDS` | `900` | 中断恢复阈值，超时运行态任务会标记 `failed` |
| `COMPUTE_WORKER_ARTIFACT_DIR` | `data/artifacts` | 本地产物目录；COS 未启用时与 artifact API 共用 |
| `COMPUTE_WORKER_SIMULATED_SECONDS` | `0.0` | 开发 smoke 用模拟耗时；生产保持 0 或替换真实处理器 |

## 4. API 契约

| Method | Path | 说明 |
|--------|------|------|
| `POST` | `/api/maps/{device_id}/sessions` | 创建建图会话，同时创建并 enqueue compute job |
| `GET` | `/api/maps/compute/jobs` | 查询 job 列表，支持 `device_id` / `status` / `limit` |
| `GET` | `/api/maps/compute/jobs/{job_id}` | 查询单个 job 状态 |
| `POST` | `/api/maps/compute/jobs/{job_id}/enqueue` | 将失败 / 取消任务重新入队 |
| `POST` | `/api/maps/compute/jobs/{job_id}/cancel` | 取消排队中或运行中任务 |
| `GET` | `/api/maps/compute/jobs/{job_id}/artifacts` | 查询单个 job 产物 |
| `GET` | `/api/maps/artifacts?job_id=...` | 按 job 过滤地图产物列表 |

任务终态包括：`succeeded`、`failed`、`cancelled`、`fallback_local`。失败任务不会生成 artifact，错误原因写入 `message` 字段。

## 5. 产物与恢复

- 默认本地产物目录为 `data/artifacts`。
- worker 生成的开发 no-op 产物是 JSON manifest，用于验证队列、状态、校验和恢复链路；它不冒充真实 SLAM 栅格地图。
- 真实生产算力可在 `backend.compute_worker.ComputeWorker._process_job()` 中替换 manifest 生成逻辑，仍复用 DB 状态和 artifact API。
- 启动时会执行 `recover_interrupted_jobs()`，将超时停留在 `running` / `uploading_artifact` 的任务标记为 `failed`，避免服务崩溃后 UI 一直显示运行中。

## 6. 验证

```powershell
uv run python scripts\smoke\backend_startup.py
uv run python scripts\smoke\compute_worker.py
```

`compute_worker.py` 会覆盖：

1. API 提交 job。
2. worker 处理 no-op 产物。
3. status / artifact / checksum 可查询和校验。
4. 强制失败 job 进入 `failed`，且不生成成功产物。
