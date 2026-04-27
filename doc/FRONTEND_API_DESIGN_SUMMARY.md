# AC_FS32 前端 API 规范 - 交付物总结

## 📋 交付物清单

本次 API 规范设计包含以下 4 份完整文档：

### 1. **API 规范文档** - `doc/API_SPECIFICATION.md`
   - 统一响应格式定义
   - 分页和缓存规范
   - RBAC 权限模型
   - 28 个端点的完整 OpenAPI 3.0 规范
     - **P0 优先级**（16 个）：统计、设备、地图、任务、通知
     - **P1 优先级**（8 个）：对话、用户设置、共享
     - **P2 可选**（4 个）：任务重跑、批量操作、Webhooks、增量同步

### 2. **FastAPI 路由框架** - `backend/api_routes_framework.py`
   - 23 个端点的完整实现骨架
   - 遵循既有的 ApiResponse 响应模式
   - 包含权限检查、缓存调用、数据库查询的伪代码
   - 即插即用的装饰器和辅助函数

### 3. **数据库 Schema 变更** - `doc/DATABASE_SCHEMA_MIGRATION.sql`
   - 5 张新增表的完整 SQL 定义
     - `telemetry_records` - 遥测数据
     - `notifications` - 用户通知
     - `device_shares` - 设备共享
     - `nogo_zones` - 地图禁区
     - `task_traces` - 任务追踪
   - 现有表的字段扩展（Device、Map、User、Conversation）
   - SQLAlchemy ORM 模型定义
   - Alembic 迁移脚本示例

### 4. **缓存策略指南** - `doc/CACHE_STRATEGY.py`
   - Redis Key 命名规范（14 个示例）
   - TTL 配置表（10 个资源）
   - CacheManager 工具类（完整实现）
   - 缓存装饰器 `@cached_response`
   - CacheInvalidationManager 失效策略
   - 缓存监控工具 CacheMonitor
   - 最佳实践和反模式

### 5. **部署检查清单** - `doc/IMPLEMENTATION_CHECKLIST.md`
   - 5 个实现阶段的详细步骤（总计 3-4 周）
   - 单元测试、集成测试、性能测试方案
   - 生产部署检查清单
   - 上线后监控建议

---

## 🎯 关键指标

| 指标 | 数值 |
|------|------|
| 新增 API 端点总数 | 28 |
| P0 优先级（必须） | 16 |
| P1 优先级（重要） | 8 |
| P2 可选 | 4 |
| 新增数据库表 | 5 |
| 现有表扩展 | 4 |
| Redis 缓存键规则 | 14 种 |
| 预期实现周期 | 3-4 周 |

---

## 📊 API 端点分布

### P0 优先级（WEB-01, 02, 03, 04, 08）- **16 个端点**

**统计与仪表板**
- GET /api/user/stats
- GET /api/devices/online-count
- GET /api/devices/{device_id}/status

**设备管理**
- GET /api/devices
- GET /api/devices/{device_id}/telemetry/history
- POST /api/devices/{device_id}/telemetry/export

**地图管理**
- GET /api/maps/current-progress
- GET /api/maps/{map_id}/metadata
- GET /api/maps/{map_id}/preview
- PUT /api/maps/{map_id}/nogo-zones

**任务追踪**
- GET /api/tasks
- GET /api/tasks/{task_id}/dag
- GET /api/task-trace

**通知中心**
- GET /api/notifications
- PUT /api/notifications/{notification_id}/read
- DELETE /api/notifications/{notification_id}

### P1 优先级（WEB-05, 07, 09）- **8 个端点**

**对话历史**
- GET /api/conversations
- GET /api/conversations/{id}/history
- POST /api/conversations/export

**用户设置**
- POST /api/user/password-change
- POST /api/user/2fa/enable
- POST /api/devices/{device_id}/share
- GET /api/devices/authorized
- DELETE /api/devices/{device_id}/revoke-access

### P2 可选 - **4 个端点**
- POST /api/tasks/{task_id}/retry
- POST /api/devices/batch
- POST /api/webhooks/register
- GET /api/sync/delta

---

## 💾 数据库设计

### 新增表总览

```sql
telemetry_records      -- 遥测数据（设备实时数据）
  ├─ device_id（FK）
  ├─ metric_name（电池、温度等）
  └─ recorded_at（时间序列）

notifications          -- 用户通知
  ├─ user_id（FK）
  ├─ category（system/device/task）
  └─ is_read（状态）

device_shares          -- 设备共享权限
  ├─ device_id（FK）
  ├─ owner_id（FK）
  ├─ target_user_id（FK）
  └─ permission（viewer/operator/admin）

nogo_zones             -- 地图禁区标记
  ├─ map_id（FK）
  ├─ shape（polygon/circle）
  └─ coordinates（JSON）

task_traces            -- 任务执行日志
  ├─ task_id（FK）
  ├─ event_type
  ├─ level（debug/info/warning/error）
  └─ metadata（JSON）
```

### 索引策略
- 时间序列查询（telemetry_records）：复合索引 `(device_id, metric_name, recorded_at)`
- 用户数据查询（notifications）：`(user_id, is_read)` 和 `(created_at)`
- 权限检查（device_shares）：`(device_id, target_user_id)` 唯一约束

---

## ⚡ 缓存架构

### 缓存分层

```
HTTP 请求
    ↓
业务逻辑层（检查权限、验证参数）
    ↓
缓存检查（Redis）← 命中则直接返回
    ↓
数据库查询（SELECT）
    ↓
数据处理和聚合
    ↓
缓存写入（Redis，带 TTL）
    ↓
HTTP 响应（设置 Cache-Control 头）
```

### Redis Key 命名规范

```
user:stats:{user_id}
device:list:{group}:{page}
device:status:{device_id}
device:telemetry:{device_id}:{metric}:{hours}
map:preview:{map_id}:{width}:{height}:{overlay}
conversation:list:{user_id}:{page}
task:list:{user_id}:{status}:{page}
notification:list:{user_id}:{page}
notification:unread:{user_id}
```

### TTL 配置

| 资源 | TTL | 原因 |
|------|-----|------|
| 用户统计 | 5m | 中等变化频率 |
| 设备列表 | 1m | 设备状态可能变化 |
| 设备状态 | 10s | 实时性要求高 |
| 地图进度 | 30s | 建图中快速变化 |
| 地图缩略图 | 1h | 图片变化不频繁 |
| 遥测历史 | 10m | 历史数据相对稳定 |
| 通知列表 | 30s | 快速更新 |

### 缓存失效策略

```python
# 事件驱动的级联失效
on_device_update()      → 清除 device:* 和 device:list:*
on_task_completed()     → 清除 task:* 并产生通知
on_new_notification()   → 清除 notification:list:* 和 unread:*
on_map_update()         → 清除 map:* 和 map:progress:*
```

---

## 🔐 权限模型（RBAC）

三层权限体系：

```
┌─────────────┐
│   admin     │  完全访问所有端点
└────┬────────┘
     │
┌────▼────────┐
│  operator   │  设备管理、控制、数据查询、导出
└────┬────────┘
     │
┌────▼────────┐
│  viewer     │  仅读权限（GET 端点）
└─────────────┘
```

权限检查位置：
- 路由函数头部：`Depends(get_current_user)`
- 资源访问前：`check_device_access(db, device, current_user)`
- 修改操作：验证 `current_user.role in ["operator", "admin"]`

---

## 📈 实现路线图

### 第 1 周：P0 优先级核心功能
- [ ] 统计与设备管理端点（6 个）
- [ ] 地图端点前 3 个
- [ ] 基础缓存集成

### 第 2 周：地图和任务追踪
- [ ] 地图管理完整功能（4 个）
- [ ] 任务追踪（3 个）
- [ ] 通知中心（3 个）
- [ ] 数据库迁移和测试

### 第 3 周：P1 优先级和优化
- [ ] 对话导出（3 个）
- [ ] 用户设置（5 个）
- [ ] 完整测试覆盖
- [ ] 性能优化

### 第 4 周（可选）：P2 功能和部署
- [ ] 任务重跑、批量操作
- [ ] Webhooks、增量同步
- [ ] 文档完善
- [ ] 生产部署

---

## 🧪 测试覆盖

### 测试类型分布

| 类型 | 覆盖率目标 | 工具 |
|------|----------|------|
| 单元测试 | 80% | pytest |
| 集成测试 | 关键流程 | pytest + testclient |
| 性能测试 | P0 端点 | Apache Bench / wrk |
| 安全测试 | RBAC、注入 | 手动 + 工具 |

### 关键测试场景

```python
# 1. 权限检查
def test_unauthorized_access():
    # 用户 A 不能访问用户 B 的数据
    assert response.status_code == 403

# 2. 缓存命中
def test_cache_hit():
    # 第一次查询从数据库
    # 第二次查询从缓存（< 100ms）
    assert response_time[1] < response_time[0]

# 3. 错误处理
def test_invalid_device():
    # 访问不存在的设备
    assert response.status_code == 404

# 4. 边界条件
def test_large_dataset():
    # 查询 1000+ 条数据，响应 < 500ms
    assert elapsed_time < 0.5
```

---

## 📝 文件结构

```
doc/
├── API_SPECIFICATION.md          ← 完整 API 规范（27KB）
├── DATABASE_SCHEMA_MIGRATION.sql  ← SQL 脚本（13KB）
├── CACHE_STRATEGY.py              ← 缓存实现（15KB）
├── IMPLEMENTATION_CHECKLIST.md    ← 部署检查（10KB）
└── (本文件)

backend/
├── api_routes_framework.py        ← 路由骨架（23KB）
├── database/
│   ├── models.py                 ← 需添加 ORM 模型
│   └── init_db.py                ← 需添加初始化逻辑
└── (其他现有文件)
```

---

## 🚀 快速开始

### 1. 理解架构（1 小时）
```bash
# 阅读以下文件
cat doc/API_SPECIFICATION.md          # 全面理解 API 设计
cat doc/CACHE_STRATEGY.py             # 理解缓存架构
cat doc/DATABASE_SCHEMA_MIGRATION.sql # 理解数据库设计
```

### 2. 环境准备（30 分钟）
```bash
# 启动 Redis
docker-compose up -d redis

# 执行数据库迁移
python -m sqlalchemy database init  # 或使用 Alembic

# 验证连接
redis-cli PING  # 应返回 PONG
```

### 3. 实现第一个端点（2 小时）
```bash
# 使用框架实现 GET /api/user/stats
# 参考：backend/api_routes_framework.py 中的示例
# 运行测试验证
pytest tests/test_user_stats.py -v
```

### 4. 集成现有系统
```bash
# 在 main.py 中注册路由
from backend.api_routes_framework import router
app.include_router(router)

# 测试 API
curl -H "Authorization: Bearer <token>" http://localhost:8000/api/user/stats
```

---

## 💡 核心设计决策

### 1. 分层缓存策略
**为什么**：减少数据库压力，提升响应速度  
**实施**：Redis 层 + 数据库层，短 TTL（30s-10m）

### 2. 事件驱动失效
**为什么**：确保缓存一致性，避免过期数据  
**实施**：数据变化时立即清除相关缓存，而非等待 TTL 过期

### 3. RBAC + 资源级权限
**为什么**：细粒度权限控制，支持设备共享  
**实施**：角色级 + 资源级检查，权限矩阵存在 DeviceShare 表

### 4. JSON 元数据存储
**为什么**：灵活存储复杂数据（网格质量、坐标、元数据）  
**实施**：使用 JSON 字段代替过度归一化

---

## ⚠️ 重要注意事项

### 部署前必读

1. **数据库备份** - 执行迁移脚本前必须备份生产数据库
2. **Redis 容量** - 根据预期数据量调整 `maxmemory` 配置
3. **性能测试** - 部署前必须进行压力测试，确保响应时间 < 500ms
4. **监控告警** - 上线前配置 Redis 内存告警（> 80%）
5. **灰度发布** - 建议先在测试环境验证，再灰度上线

### 常见陷阱

❌ **不要**：在缓存键中包含用户敏感信息  
✅ **应该**：使用 user_id 而不是 username

❌ **不要**：为所有查询都设置缓存  
✅ **应该**：仅缓存实时性要求不高的数据（如统计）

❌ **不要**：忘记清除相关缓存  
✅ **应该**：使用 CacheInvalidationManager 自动失效

---

## 📞 支持和反馈

实现过程中如有问题：

1. 参考 `doc/API_SPECIFICATION.md` 的完整规范
2. 查看 `backend/api_routes_framework.py` 中的代码示例
3. 检查 `doc/CACHE_STRATEGY.py` 的缓存实现
4. 遵循 `doc/IMPLEMENTATION_CHECKLIST.md` 的步骤

---

## 📄 许可证

本 API 规范遵循 AC_FS32 项目的 MPL-2.0 许可证。

---

**文档生成日期**：2026/03/19  
**版本**：1.0.0  
**作者**：AC_FS32 开发团队

