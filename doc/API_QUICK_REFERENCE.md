# 前端 API 快速参考卡

## 🎯 3 分钟速览

### API 基础信息
- **基础 URL**：`http://localhost:8000/api`
- **认证**：Bearer Token (JWT)
- **响应格式**：统一 ApiResponse (success, code, message, data, timestamp)
- **错误处理**：标准 HTTP 状态码 + 错误消息

### 端点总数
- **P0（必须）**：16 个
- **P1（重要）**：8 个
- **P2（可选）**：4 个
- **总计**：28 个端点

---

## 📋 P0 优先级端点（必须实现）

| 端点 | 方法 | 缓存 | 权限 | 优先级 |
|------|------|------|------|--------|
| /user/stats | GET | 5m | viewer+ | ⭐⭐⭐ |
| /devices/online-count | GET | 30s | viewer+ | ⭐⭐⭐ |
| /devices/{id}/status | GET | 10s | viewer+ | ⭐⭐⭐ |
| /devices | GET | 1m | viewer+ | ⭐⭐⭐ |
| /devices/{id}/telemetry/history | GET | 10m | viewer+ | ⭐⭐⭐ |
| /devices/{id}/telemetry/export | POST | - | operator+ | ⭐⭐⭐ |
| /maps/current-progress | GET | 30s | viewer+ | ⭐⭐⭐ |
| /maps/{id}/metadata | GET | 10m | viewer+ | ⭐⭐⭐ |
| /maps/{id}/preview | GET | 1h | viewer+ | ⭐⭐⭐ |
| /maps/{id}/nogo-zones | PUT | - | operator+ | ⭐⭐⭐ |
| /tasks | GET | 1m | viewer+ | ⭐⭐⭐ |
| /tasks/{id}/dag | GET | - | viewer+ | ⭐⭐⭐ |
| /task-trace | GET | - | viewer+ | ⭐⭐⭐ |
| /notifications | GET | 30s | viewer+ | ⭐⭐⭐ |
| /notifications/{id}/read | PUT | - | viewer+ | ⭐⭐⭐ |
| /notifications/{id} | DELETE | - | viewer+ | ⭐⭐⭐ |

---

## 📦 P1 优先级端点（重要）

| 端点 | 方法 | 缓存 | 权限 |
|------|------|------|------|
| /conversations | GET | 2m | viewer+ |
| /conversations/{id}/history | GET | 10m | viewer+ |
| /conversations/export | POST | - | operator+ |
| /user/password-change | POST | - | owner |
| /user/2fa/enable | POST | - | owner |
| /devices/{id}/share | POST | - | operator+ |
| /devices/authorized | GET | 1m | viewer+ |
| /devices/{id}/revoke-access | DELETE | - | operator+ |

---

## 🗄️ 数据库表新增

```sql
telemetry_records      -- 遥测数据（时间序列）
notifications          -- 用户通知
device_shares          -- 设备共享权限
nogo_zones             -- 地图禁区
task_traces            -- 任务执行日志
```

**现有表扩展**：Device、Map、User、Conversation

---

## ⚡ Redis 缓存键模板

```
user:stats:{user_id}
device:list:{group}:{page}
device:status:{device_id}
device:telemetry:{device_id}:{metric}:{hours}
map:preview:{map_id}:{width}:{height}:{overlay}
notification:list:{user_id}:{page}
task:list:{user_id}:{status}:{page}
conversation:list:{user_id}:{page}
```

**失效策略**：数据变化时立即清除相关缓存

---

## 🔐 权限检查示例

```python
# 路由级权限检查
@router.get("/api/resource")
async def get_resource(current_user = Depends(get_current_user)):
    if current_user.role not in ["operator", "admin"]:
        raise HTTPException(status_code=403, detail="权限不足")
    # ...

# 资源级权限检查
check_device_access(db, device, current_user)  # 检查用户是否拥有/被授权该设备
```

---

## 📝 响应格式示例

### 成功响应
```json
{
  "success": true,
  "code": 200,
  "message": "操作成功",
  "data": {
    "items": [...],
    "pagination": {"page": 1, "limit": 20, "total": 100, "pages": 5}
  },
  "timestamp": "2024-03-19T10:30:00Z"
}
```

### 错误响应
```json
{
  "success": false,
  "code": 404,
  "message": "设备不存在",
  "data": null,
  "timestamp": "2024-03-19T10:30:00Z"
}
```

---

## 🚀 实现优先级顺序

### 第 1 周
1. 数据库迁移（5 表）
2. 基础缓存框架
3. 统计和设备端点（6 个）
4. 地图管理前半部分（2 个）

### 第 2 周
5. 地图管理完整（4 个）
6. 任务追踪（3 个）
7. 通知中心（3 个）

### 第 3 周
8. 对话导出（3 个）
9. 用户设置和共享（5 个）
10. 完整测试和优化

---

## 📊 关键指标

| 指标 | 目标 |
|------|------|
| API 响应时间（99%） | < 500ms |
| 缓存命中率 | > 80% |
| 错误率 | < 0.1% |
| 测试覆盖率 | > 80% |
| 可用性 | > 99.5% |

---

## 🛠️ 快速开发指令

```bash
# 启动开发环境
docker-compose up -d redis postgres
uvicorn backend.main:app --reload

# 运行测试
pytest tests/ -v --cov=backend

# 检查代码质量
flake8 backend/ && black backend/

# 查看 API 文档
open http://localhost:8000/docs

# 数据库迁移
alembic upgrade head

# 查看缓存状态
redis-cli MONITOR

# 生成 OpenAPI spec
curl http://localhost:8000/openapi.json > openapi.json
```

---

## 📂 关键文件位置

| 文件 | 说明 |
|------|------|
| `doc/API_SPECIFICATION.md` | 完整 API 规范（27KB，28 个端点） |
| `doc/DATABASE_SCHEMA_MIGRATION.sql` | SQL 迁移脚本（5 表，8 列扩展） |
| `doc/CACHE_STRATEGY.py` | 缓存实现和管理（Redis 集成） |
| `doc/IMPLEMENTATION_CHECKLIST.md` | 部署前检查清单 |
| `backend/api_routes_framework.py` | FastAPI 路由骨架（23 个端点） |

---

## ⚠️ 常见错误

❌ **错误 1**：数据库迁移前未备份  
✅ **正确做法**：`BACKUP DATABASE ac_fs32;` 先行

❌ **错误 2**：忘记清除缓存导致数据不一致  
✅ **正确做法**：使用 `CacheInvalidationManager.on_device_update()`

❌ **错误 3**：权限检查不完整，允许跨账户访问  
✅ **正确做法**：所有资源访问都检查 ownership

❌ **错误 4**：大数据量查询超时  
✅ **正确做法**：必须分页（limit ≤ 100）并加索引

---

## 🔗 相关链接

- [完整 API 规范](API_SPECIFICATION.md)
- [数据库设计](DATABASE_SCHEMA_MIGRATION.sql)
- [缓存策略](CACHE_STRATEGY.py)
- [部署检查](IMPLEMENTATION_CHECKLIST.md)
- [路由框架](../backend/api_routes_framework.py)

---

## 💬 常见问题

### Q: 如何添加新的缓存键？
A: 在 `doc/CACHE_STRATEGY.py` 的 `CACHE_TTL` 字典中添加，遵循 `domain:resource:id:variant` 格式

### Q: 如何验证权限？
A: 使用 `Depends(get_current_user)` 获取用户，然后检查 `current_user.role`

### Q: 缓存失效的时机？
A: 在数据库 INSERT/UPDATE/DELETE 之后立即清除相关缓存

### Q: 如何处理大数据量导出？
A: 返回流式响应（StreamingResponse），分块读取数据库

### Q: 响应时间过长怎么办？
A: 检查是否命中缓存、是否有 N+1 查询、是否需要添加数据库索引

---

## 📈 性能优化建议

1. **启用查询缓存**：对不经常变化的数据缓存 10 分钟
2. **数据库索引**：在 `(user_id, is_read)`、`(device_id, created_at)` 等字段添加索引
3. **批量查询**：使用 SQLAlchemy 的 bulk 操作而非逐条插入
4. **连接池**：配置 `pool_size=10, max_overflow=20`
5. **异步操作**：对于耗时操作（导出、大批量）使用后台任务

---

**最后更新**：2026/03/19  
**版本**：1.0  
**作者**：AC_FS32 开发团队
