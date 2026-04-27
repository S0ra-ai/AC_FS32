'''
:brief 前端 API 实现和部署检查清单
:desc 包含实现步骤、验证测试、部署前检查

:author AC_FS32
:date 2026/03/19
:version 1.0.0
'''

# ============================================================
# 第一阶段：基础设施准备（1-2 天）
# ============================================================

## 1.1 数据库迁移准备

- [ ] 备份生产数据库
- [ ] 在测试环境执行 SQL 脚本（DATABASE_SCHEMA_MIGRATION.sql）
- [ ] 验证新表创建成功
  - [ ] telemetry_records
  - [ ] notifications
  - [ ] device_shares
  - [ ] nogo_zones
  - [ ] task_traces
  - [ ] conversations（若不存在）

- [ ] 验证现有表字段扩展成功
  - [ ] devices: battery_percentage, cpu_temperature, last_heartbeat_time
  - [ ] maps: resolution, grid_quality_map, estimated_error_mm
  - [ ] users: totp_secret, totp_enabled, backup_codes

- [ ] 检查索引创建
  ```sql
  SHOW INDEXES FROM telemetry_records;
  SHOW INDEXES FROM notifications;
  -- 验证所有必要索引存在
  ```

- [ ] 验证外键关系
  ```sql
  SELECT CONSTRAINT_NAME FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE 
  WHERE TABLE_NAME='notifications' AND REFERENCED_TABLE_NAME IS NOT NULL;
  ```

## 1.2 Redis 部署

- [ ] 启动 Redis 容器
  ```bash
  docker-compose up -d redis
  docker ps | grep redis  # 验证运行状态
  ```

- [ ] 测试 Redis 连接
  ```bash
  redis-cli -h localhost -p 6379 PING  # 应返回 PONG
  ```

- [ ] 验证 Redis 配置
  ```bash
  redis-cli CONFIG GET maxmemory
  redis-cli CONFIG GET maxmemory-policy
  # 验证内存限制和驱逐策略
  ```

- [ ] 监控 Redis 状态
  ```bash
  redis-cli INFO memory
  redis-cli DBSIZE
  ```

## 1.3 环境配置

- [ ] 更新 `.env` 文件
  ```env
  REDIS_URL=redis://localhost:6379/0
  DB_MAX_CONNECTIONS=20
  CACHE_ENABLED=true
  ```

- [ ] 更新 `backend/config.py`
  ```python
  REDIS_URL: str = "redis://localhost:6379/0"
  CACHE_TTL: dict = { ... }
  ```

- [ ] 检查依赖版本
  ```bash
  pip show redis sqlalchemy fastapi
  # 验证版本符合要求
  ```


# ============================================================
# 第二阶段：代码实现（2-3 周）
# ============================================================

## 2.1 P0 优先级端点实现（第 1 周）

### 统计与仪表板 (WEB-01)
- [ ] GET /api/user/stats
  - [ ] 实现本周运动时间查询
  - [ ] 实现勋章计数
  - [ ] 实现完成率计算
  - [ ] 缓存 5 分钟
  - [ ] 单元测试（至少 3 个测试用例）

### 在线设备数 (WEB-02)
- [ ] GET /api/devices/online-count
  - [ ] 实现在线/离线设备统计
  - [ ] 缓存 30 秒
  - [ ] 单元测试

### 设备快速状态 (WEB-02)
- [ ] GET /api/devices/{device_id}/status
  - [ ] 实现设备信息查询
  - [ ] 实现权限检查
  - [ ] 单元测试

### 设备列表（分组） (WEB-02, WEB-03)
- [ ] GET /api/devices
  - [ ] 实现分页和分组逻辑
  - [ ] 实现搜索功能
  - [ ] 缓存 1 分钟
  - [ ] 集成测试

### 遥测历史数据 (WEB-03)
- [ ] GET /api/devices/{device_id}/telemetry/history
  - [ ] 实现时间范围查询
  - [ ] 实现数据聚合（按指定间隔）
  - [ ] 缓存 10 分钟
  - [ ] 性能测试（确保在 1000+ 数据点时 < 500ms）

### 遥测数据导出 (WEB-03)
- [ ] POST /api/devices/{device_id}/telemetry/export
  - [ ] 实现 CSV 导出
  - [ ] 实现 JSON 导出
  - [ ] 权限检查（仅 operator/admin）
  - [ ] 集成测试

## 2.2 地图管理端点（第 1-2 周）

- [ ] GET /api/maps/current-progress
  - [ ] 实现进度查询
  - [ ] 缓存 30 秒
  - [ ] 单元测试

- [ ] GET /api/maps/{map_id}/metadata
  - [ ] 实现元数据查询
  - [ ] 缓存 10 分钟
  - [ ] 单元测试

- [ ] GET /api/maps/{map_id}/preview
  - [ ] 实现缩略图生成
  - [ ] 实现叠加层支持
  - [ ] 缓存 1 小时
  - [ ] 图像质量测试

- [ ] PUT /api/maps/{map_id}/nogo-zones
  - [ ] 实现禁区保存
  - [ ] 实现几何体验证
  - [ ] 缓存失效
  - [ ] 集成测试

## 2.3 任务追踪端点（第 2 周）

- [ ] GET /api/tasks
  - [ ] 实现列表查询和过滤
  - [ ] 缓存 1 分钟
  - [ ] 单元测试

- [ ] GET /api/tasks/{task_id}/dag
  - [ ] 实现 DAG 结构查询
  - [ ] 不缓存（实时数据）
  - [ ] 单元测试

- [ ] GET /api/task-trace
  - [ ] 实现追踪日志查询
  - [ ] 不缓存
  - [ ] 单元测试

## 2.4 通知中心端点（第 2 周）

- [ ] GET /api/notifications
  - [ ] 实现列表查询
  - [ ] 实现分类和未读过滤
  - [ ] 缓存 30 秒
  - [ ] 单元测试

- [ ] PUT /api/notifications/{notification_id}/read
  - [ ] 实现标记已读
  - [ ] 缓存失效
  - [ ] 单元测试

- [ ] DELETE /api/notifications/{notification_id}
  - [ ] 实现删除功能
  - [ ] 缓存失效
  - [ ] 单元测试

## 2.5 P1 优先级端点实现（第 3 周）

- [ ] GET /api/conversations - 对话列表
- [ ] GET /api/conversations/{id}/history - 对话历史
- [ ] POST /api/conversations/export - 导出对话
- [ ] POST /api/user/password-change - 修改密码
- [ ] POST /api/user/2fa/enable - 启用 2FA
- [ ] POST /api/devices/{id}/share - 共享设备
- [ ] GET /api/devices/authorized - 已授权设备
- [ ] DELETE /api/devices/{id}/revoke-access - 撤销共享

## 2.6 代码质量检查

- [ ] 所有端点都包含错误处理
- [ ] 所有端点都检查权限（RBAC）
- [ ] 所有端点的响应都符合 ApiResponse 格式
- [ ] 所有 TODO 注释都被实现或删除
- [ ] 所有导入都被使用（无冗余导入）
- [ ] 代码符合项目的编码规范

```bash
# 运行 linter 检查
python -m flake8 backend/
python -m black --check backend/
```

## 2.7 日志和监控

- [ ] 为每个端点添加适当的日志级别
- [ ] 添加性能监控（请求耗时记录）
- [ ] 添加缓存命中率监控

```python
import time
import logging

logger = logging.getLogger(__name__)

@router.get("/api/resource")
async def get_resource(current_user = Depends(get_current_user)):
    start_time = time.time()
    logger.info(f"[Request] GET /api/resource 开始，用户: {current_user.id}")
    
    try:
        result = ...
        elapsed = time.time() - start_time
        logger.info(f"[Request] GET /api/resource 完成，耗时: {elapsed:.3f}s")
        return result
    except Exception as e:
        logger.error(f"[Request] GET /api/resource 失败，错误: {e}")
        raise
```


# ============================================================
# 第三阶段：测试（1 周）
# ============================================================

## 3.1 单元测试

对每个端点编写至少 3 个测试用例：
- 成功情况
- 错误情况（权限不足、资源不存在等）
- 边界情况（空列表、大数据量等）

```bash
# 运行所有测试
pytest tests/ -v

# 运行覆盖率报告
pytest tests/ --cov=backend --cov-report=html
# 目标：覆盖率 > 80%
```

## 3.2 集成测试

- [ ] 测试缓存集成（读取、更新、失效）
- [ ] 测试数据库事务（并发写入）
- [ ] 测试权限检查（不同角色访问控制）
- [ ] 测试分页（多页数据）

```bash
pytest tests/integration/ -v
```

## 3.3 性能测试

- [ ] 使用 Apache Bench 或 wrk 进行压力测试

```bash
# 测试单个端点（100 并发，1000 请求）
ab -n 1000 -c 100 http://localhost:8000/api/user/stats

# 期望指标：
# - 平均响应时间 < 200ms
# - 99% 响应时间 < 500ms
# - 错误率 < 0.1%
```

## 3.4 缓存测试

- [ ] 验证缓存命中率
- [ ] 验证缓存失效逻辑
- [ ] 验证 TTL 正确性

```bash
# 监控 Redis 命中率
redis-cli INFO stats | grep hits
redis-cli INFO stats | grep misses
```

## 3.5 安全测试

- [ ] 测试 SQL 注入防护（ORM 参数化）
- [ ] 测试权限绕过（尝试访问他人资源）
- [ ] 测试 JWT 过期处理

```python
# 示例：尝试访问他人数据
headers = {"Authorization": f"Bearer {user1_token}"}
response = client.get(f"/api/devices/{user2_device_id}", headers=headers)
assert response.status_code == 403  # 应该被拒绝
```


# ============================================================
# 第四阶段：文档和部署（3-5 天）
# ============================================================

## 4.1 API 文档生成

- [ ] 验证 FastAPI 自动生成的 OpenAPI 文档
  ```
  http://localhost:8000/docs
  ```

- [ ] 验证所有端点都在文档中显示
- [ ] 验证请求/响应示例正确

- [ ] 导出 OpenAPI spec
  ```bash
  curl http://localhost:8000/openapi.json > openapi.json
  ```

## 4.2 代码文档

- [ ] 为每个端点函数添加完整的 docstring
- [ ] 添加参数和返回值说明
- [ ] 添加可能的异常说明

## 4.3 用户文档

- [ ] 编写前端集成指南
- [ ] 编写 API 使用示例
- [ ] 编写错误码说明

## 4.4 部署检查清单

- [ ] 关闭调试模式
  ```python
  DEBUG = False
  ```

- [ ] 验证所有环境变量已设置
  ```bash
  env | grep -E "REDIS|DB|SECRET|API"
  ```

- [ ] 验证日志级别正确（生产环境应为 INFO）
  ```python
  logging.basicConfig(level=logging.INFO)
  ```

- [ ] 验证 CORS 配置正确（允许前端域名）
  ```python
  app.add_middleware(
      CORSMiddleware,
      allow_origins=["https://example.com"],  # 生产环境指定具体域名
      allow_methods=["GET", "POST", "PUT", "DELETE"],
      allow_headers=["*"],
  )
  ```

- [ ] 验证 HTTPS 已启用（生产环境）
- [ ] 验证数据库连接池配置正确
  ```python
  engine = create_engine(
      DATABASE_URL,
      pool_size=10,
      max_overflow=20,
      pool_pre_ping=True,
  )
  ```

- [ ] 验证 Redis 连接正常
  ```bash
  redis-cli PING
  ```

- [ ] 执行数据库迁移（如有 Alembic）
  ```bash
  alembic upgrade head
  ```

- [ ] 执行缓存预热（可选）
  ```bash
  python scripts/warmup_cache.py
  ```

## 4.5 生产部署

- [ ] 更新 Docker 镜像
  ```bash
  docker build -t ac-fs32-backend:v1.0 .
  docker tag ac-fs32-backend:v1.0 registry.example.com/ac-fs32-backend:v1.0
  docker push registry.example.com/ac-fs32-backend:v1.0
  ```

- [ ] 更新 docker-compose.yml
  ```yaml
  services:
    backend:
      image: registry.example.com/ac-fs32-backend:v1.0
      environment:
        - REDIS_URL=redis://redis:6379/0
        - DATABASE_URL=postgresql://...
  ```

- [ ] 执行蓝绿部署或灰度发布
  ```bash
  docker-compose down backend
  docker-compose up -d backend
  ```

- [ ] 验证健康检查
  ```bash
  curl http://localhost:8000/health
  ```

- [ ] 监控日志和错误率
  ```bash
  docker logs -f backend
  ```


# ============================================================
# 第五阶段：上线后监控（持续）
# ============================================================

## 5.1 关键指标监控

| 指标 | 目标 | 告警阈值 |
|------|------|---------|
| API 响应时间（99%） | < 500ms | > 1000ms |
| 错误率 | < 0.1% | > 1% |
| 缓存命中率 | > 80% | < 50% |
| 数据库连接池使用率 | < 80% | > 95% |
| Redis 内存占用 | < 80% | > 90% |

## 5.2 监控实现

- [ ] 部署 Prometheus + Grafana
- [ ] 配置告警规则
- [ ] 配置仪表板（显示关键指标）

## 5.3 日志分析

- [ ] 部署 ELK Stack 或等效方案
- [ ] 设置日志告警（错误率、异常追踪）
- [ ] 定期审查慢查询日志

## 5.4 定期维护

- [ ] 每周检查 Redis 内存占用，清理过期数据
- [ ] 每月分析缓存命中率，优化 TTL
- [ ] 每季度评估性能，考虑是否需要扩容


# ============================================================
# 验证检查清单（部署前必须全部检查）
# ============================================================

部署前请逐项检查：

- [ ] 所有 P0 端点都已实现并通过单元测试
- [ ] 数据库迁移脚本已在测试环境成功执行
- [ ] Redis 已部署并正常运行
- [ ] 缓存策略已实现
- [ ] 所有端点都支持权限检查（RBAC）
- [ ] 所有错误都返回适当的 HTTP 状态码
- [ ] 所有响应都符合 ApiResponse 格式
- [ ] API 文档已生成并验证
- [ ] 测试覆盖率 > 80%
- [ ] 没有 TODO 注释（或明确标记为下一版本）
- [ ] 代码已通过 linter 检查（flake8, black）
- [ ] 敏感信息（密钥、数据库 URL）已移至环境变量
- [ ] 日志级别已设置为 INFO（生产）
- [ ] 监控和告警规则已配置
- [ ] 灾难恢复计划已制定

# ============================================================
# 快速参考：常见命令
# ============================================================

# 运行后端服务
uvicorn backend.main:app --reload

# 运行数据库迁移
alembic upgrade head

# 运行所有测试
pytest tests/ -v --cov=backend

# 检查代码质量
flake8 backend/ && black --check backend/

# 查看 API 文档
open http://localhost:8000/docs

# 监控 Redis
redis-cli MONITOR

# 查看 Docker 日志
docker-compose logs -f backend

