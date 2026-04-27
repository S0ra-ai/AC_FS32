'''
:brief 前端 API 缓存策略与 Redis 配置指南
:desc 完整的缓存设计、Key 命名规范、TTL 配置、失效策略

:author AC_FS32
:date 2026/03/19
:version 1.0.0
'''

# ============================================================
# 1. 缓存架构概述
# ============================================================

# 缓存层在应用中的位置：
#
#   HTTP Request
#       ↓
#   FastAPI 路由 (有 Cache-Control 响应头)
#       ↓
#   缓存检查 (Redis)
#       ↓
#   数据库查询 (若缓存未命中)
#       ↓
#   缓存写入 (若数据更新)
#       ↓
#   HTTP Response


# ============================================================
# 2. Redis Key 命名规范
# ============================================================

# 统一格式：domain:resource:identifier:variant:page
#
# domain    - 资源域（user, device, map, task, etc.）
# resource  - 资源类型（stats, list, detail, etc.）
# identifier - 资源主键（user_id, device_id, etc.）
# variant   - 变量部分（metric, hours, overlay, etc.）
# page      - 分页号（仅用于列表）

# 示例：
# user:stats:user-123                          - 用户统计
# device:list:online:1                         - 在线设备列表第 1 页
# device:status:robot-001                      - 设备状态
# device:telemetry:robot-001:battery:6h        - 6 小时电池数据
# map:preview:map-001:600:450:robot,trajectory - 地图缩略图（特定尺寸和叠加层）
# conversation:list:user-123:1                 - 用户对话列表
# task:list:user-123:running:1                 - 运行中的任务列表
# notification:list:user-123:unread:1          - 未读通知列表


# ============================================================
# 3. 缓存 TTL 配置表
# ============================================================

CACHE_TTL = {
    # 统计和仪表板
    "user_stats": 300,                    # 5 分钟
    "device_online_count": 30,            # 30 秒
    "device_status": 10,                  # 10 秒（实时性要求高）
    
    # 设备管理
    "device_list": 60,                    # 1 分钟
    "device_list_filtered": 60,           # 1 分钟
    "telemetry_history": 600,             # 10 分钟
    
    # 地图管理
    "map_progress": 30,                   # 30 秒（实时性要求高）
    "map_metadata": 600,                  # 10 分钟
    "map_preview": 3600,                  # 1 小时（图片变化不频繁）
    "nogo_zones": 600,                    # 10 分钟
    
    # 对话
    "conversation_list": 120,             # 2 分钟
    "conversation_history": 600,          # 10 分钟
    
    # 任务
    "task_list": 60,                      # 1 分钟
    "task_dag": 30,                       # 30 秒（DAG 可能实时变化）
    
    # 通知
    "notification_list": 30,              # 30 秒（快速更新）
    
    # 其他
    "user_info": 3600,                    # 1 小时
    "device_shares": 300,                 # 5 分钟
}


# ============================================================
# 4. 缓存实现 - Python/FastAPI 示例
# ============================================================

import json
import logging
from typing import Any, Optional, Callable
from functools import wraps

import redis

logger = logging.getLogger(__name__)


class CacheManager:
    '''缓存管理器 - 处理 Redis 读写和失效'''
    
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        self.redis_client = redis.from_url(redis_url, decode_responses=True)
    
    def get(self, key: str) -> Optional[Any]:
        '''从缓存读取'''
        try:
            value = self.redis_client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.warning(f"[Cache] 读取失败: {key}, 错误: {e}")
            return None
    
    def set(self, key: str, value: Any, ttl: int) -> bool:
        '''写入缓存'''
        try:
            self.redis_client.setex(key, ttl, json.dumps(value))
            logger.debug(f"[Cache] 写入: {key}, TTL: {ttl}s")
            return True
        except Exception as e:
            logger.warning(f"[Cache] 写入失败: {key}, 错误: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        '''删除缓存'''
        try:
            self.redis_client.delete(key)
            logger.debug(f"[Cache] 删除: {key}")
            return True
        except Exception as e:
            logger.warning(f"[Cache] 删除失败: {key}, 错误: {e}")
            return False
    
    def delete_pattern(self, pattern: str) -> int:
        '''按模式删除缓存（正则表达式）'''
        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                count = self.redis_client.delete(*keys)
                logger.debug(f"[Cache] 删除模式 {pattern}, 共 {count} 个键")
                return count
            return 0
        except Exception as e:
            logger.warning(f"[Cache] 删除模式失败: {pattern}, 错误: {e}")
            return 0
    
    def flush_all(self) -> bool:
        '''清空所有缓存（仅在测试环境使用）'''
        try:
            self.redis_client.flushdb()
            logger.warning("[Cache] 已清空所有缓存")
            return True
        except Exception as e:
            logger.error(f"[Cache] 清空缓存失败: {e}")
            return False


# 全局缓存管理器实例
cache_manager = CacheManager()


# ============================================================
# 5. 缓存装饰器 - 路由级缓存
# ============================================================

def cached_response(ttl: int, key_builder: Optional[Callable] = None):
    '''
    :brief 缓存 FastAPI 路由响应
    :desc 自动从缓存读取，若缓存未命中则执行函数并缓存结果
    :param ttl: 缓存过期时间（秒）
    :param key_builder: 自定义 Key 生成函数，签名：(request, *args, **kwargs) -> str
    '''
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 生成缓存键
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                cache_key = f"{func.__module__}:{func.__name__}"
            
            # 尝试从缓存读取
            cached_data = cache_manager.get(cache_key)
            if cached_data is not None:
                logger.debug(f"[Cache] 命中: {cache_key}")
                return cached_data
            
            # 缓存未命中，执行函数
            logger.debug(f"[Cache] 未命中: {cache_key}, 执行函数")
            result = await func(*args, **kwargs)
            
            # 写入缓存
            if result.get("success"):
                cache_manager.set(cache_key, result, ttl)
            
            return result
        
        return wrapper
    return decorator


# ============================================================
# 6. 路由级缓存应用示例
# ============================================================

from fastapi import APIRouter, Query, Depends
from backend.auth.jwt_handler import get_current_user
from backend.database.session import get_db
from backend.schemas.common import ApiResponse


router = APIRouter()


def build_stats_cache_key(user_id: str) -> str:
    '''生成用户统计缓存键'''
    return f"user:stats:{user_id}"


@router.get("/user/stats", response_model=ApiResponse)
@cached_response(
    ttl=CACHE_TTL["user_stats"],
    key_builder=lambda *args, **kwargs: build_stats_cache_key(
        kwargs.get("current_user").id if "current_user" in kwargs else "unknown"
    )
)
async def get_user_stats(
    current_user = Depends(get_current_user),
    db = Depends(get_db),
):
    '''获取用户统计（带缓存）'''
    # ... 实现逻辑
    return ApiResponse(success=True, data={})


def build_device_list_cache_key(
    page: int, limit: int, group: Optional[str] = None
) -> str:
    '''生成设备列表缓存键'''
    key_parts = ["device", "list"]
    if group:
        key_parts.append(group)
    key_parts.append(str(page))
    return ":".join(key_parts)


@router.get("/devices", response_model=ApiResponse)
@cached_response(
    ttl=CACHE_TTL["device_list"],
    key_builder=lambda *args, page=1, limit=20, group=None, **kwargs: 
        build_device_list_cache_key(page, limit, group)
)
async def list_devices(
    page: int = Query(1),
    limit: int = Query(20),
    group: Optional[str] = Query(None),
    current_user = Depends(get_current_user),
    db = Depends(get_db),
):
    '''获取设备列表（带缓存）'''
    # ... 实现逻辑
    return ApiResponse(success=True, data={})


# ============================================================
# 7. 缓存失效策略
# ============================================================

class CacheInvalidationManager:
    '''缓存失效管理器 - 处理相关缓存的级联失效'''
    
    @staticmethod
    def on_device_update(device_id: str):
        '''设备更新时清除相关缓存'''
        patterns = [
            f"device:*:{device_id}:*",          # 设备相关的所有缓存
            f"device:list:*:*",                 # 设备列表（可能包含更新的设备）
            "device:online-count",              # 在线设备计数（可能变化）
            f"notification:*:*:*",              # 可能产生新通知
        ]
        
        for pattern in patterns:
            count = cache_manager.delete_pattern(pattern)
            logger.info(f"[CacheInvalidation] 设备更新: {device_id}, 清除模式: {pattern}, {count} 个键")
    
    @staticmethod
    def on_task_update(task_id: str, status: str = None):
        '''任务更新时清除相关缓存'''
        patterns = [
            f"task:*:*:*",                      # 任务列表（状态可能变化）
            f"task:dag:{task_id}",              # 任务 DAG
            "notification:*:*:*",               # 可能产生新通知
        ]
        
        for pattern in patterns:
            count = cache_manager.delete_pattern(pattern)
            logger.info(f"[CacheInvalidation] 任务更新: {task_id} ({status}), 清除模式: {pattern}")
    
    @staticmethod
    def on_new_notification(user_id: str):
        '''新通知时清除用户的通知缓存'''
        pattern = f"notification:*:{user_id}:*"
        count = cache_manager.delete_pattern(pattern)
        logger.info(f"[CacheInvalidation] 新通知: {user_id}, 清除 {count} 个键")
    
    @staticmethod
    def on_map_update(map_id: str):
        '''地图更新时清除相关缓存'''
        patterns = [
            f"map:*:{map_id}:*",                # 地图相关的所有缓存
            "map:progress:*",                   # 建图进度
            "notification:*:*:*",               # 可能产生新通知
        ]
        
        for pattern in patterns:
            count = cache_manager.delete_pattern(pattern)
            logger.info(f"[CacheInvalidation] 地图更新: {map_id}, 清除模式: {pattern}")
    
    @staticmethod
    def on_device_share(device_id: str, user_id: str):
        '''设备共享时清除相关缓存'''
        patterns = [
            f"device:list:*",                   # 用户的设备列表可能变化
            f"device:authorized:*",             # 授权设备列表
        ]
        
        for pattern in patterns:
            cache_manager.delete_pattern(pattern)


# ============================================================
# 8. 事件驱动的缓存失效
# ============================================================

# 在 MQTT 消息处理、WebSocket 事件、或数据库事件触发时调用：

# 示例 1：设备状态变化
async def on_device_status_changed(device_id: str, new_status: dict):
    '''处理设备状态变化事件'''
    # 更新数据库
    # ...
    
    # 清除缓存
    CacheInvalidationManager.on_device_update(device_id)
    
    # 广播新通知
    # ...


# 示例 2：任务完成
async def on_task_completed(task_id: str):
    '''处理任务完成事件'''
    # 更新数据库
    # ...
    
    # 清除缓存
    CacheInvalidationManager.on_task_update(task_id, "completed")
    
    # 创建通知
    # ...


# ============================================================
# 9. Redis 配置（docker-compose）
# ============================================================

# version: '3.8'
# services:
#   redis:
#     image: redis:7-alpine
#     ports:
#       - "6379:6379"
#     volumes:
#       - redis-data:/data
#     command: redis-server --appendonly yes --maxmemory 512mb --maxmemory-policy allkeys-lru
#     networks:
#       - ac-fs32-network
#
# volumes:
#   redis-data:
#
# networks:
#   ac-fs32-network:
#     driver: bridge


# ============================================================
# 10. FastAPI 响应头配置
# ============================================================

from fastapi import Response


def set_cache_control_header(response: Response, ttl: int):
    '''在响应上设置 Cache-Control 头'''
    response.headers["Cache-Control"] = f"max-age={ttl}"
    response.headers["X-Cache-TTL"] = str(ttl)


# 在路由中使用：
@router.get("/devices/online-count")
async def get_online_count(response: Response):
    # ...
    set_cache_control_header(response, CACHE_TTL["device_online_count"])
    return ApiResponse(success=True, data={})


# ============================================================
# 11. 缓存监控和调试
# ============================================================

class CacheMonitor:
    '''缓存监控工具'''
    
    @staticmethod
    def get_cache_info() -> dict:
        '''获取 Redis 缓存统计信息'''
        try:
            info = cache_manager.redis_client.info()
            return {
                "used_memory": info.get("used_memory_human"),
                "connected_clients": info.get("connected_clients"),
                "total_keys": cache_manager.redis_client.dbsize(),
                "evicted_keys": info.get("evicted_keys"),
                "hits": info.get("keyspace_hits"),
                "misses": info.get("keyspace_misses"),
            }
        except Exception as e:
            logger.error(f"[CacheMonitor] 获取信息失败: {e}")
            return {}
    
    @staticmethod
    def get_cache_usage_by_pattern(pattern: str) -> dict:
        '''获取特定模式的缓存使用情况'''
        try:
            keys = cache_manager.redis_client.keys(pattern)
            total_size = sum(
                cache_manager.redis_client.memory_usage(key) or 0 
                for key in keys
            )
            return {
                "pattern": pattern,
                "key_count": len(keys),
                "total_size_bytes": total_size,
                "sample_keys": keys[:10],
            }
        except Exception as e:
            logger.error(f"[CacheMonitor] 获取模式使用情况失败: {e}")
            return {}


# 监控端点示例：
@router.get("/admin/cache/info")
async def get_cache_info():
    '''获取缓存信息（仅 admin 可访问）'''
    return ApiResponse(success=True, data=CacheMonitor.get_cache_info())


# ============================================================
# 12. 缓存预热策略（可选）
# ============================================================

class CachWarmer:
    '''缓存预热 - 启动时预加载常访问数据'''
    
    @staticmethod
    async def warm_up():
        '''应用启动时预热缓存'''
        logger.info("[CacheWarmer] 开始缓存预热...")
        
        # 预加载热点数据
        try:
            # 示例：预加载设备列表
            devices = db.query(Device).limit(100).all()
            for device in devices:
                key = f"device:status:{device.id}"
                cache_manager.set(key, {"status": "online"}, CACHE_TTL["device_status"])
            
            logger.info(f"[CacheWarmer] 预热完成，共加载 {len(devices)} 个设备")
        except Exception as e:
            logger.error(f"[CacheWarmer] 预热失败: {e}")


# 在 main.py 的 lifespan 中调用：
# await CacheWarmer.warm_up()


# ============================================================
# 13. 最佳实践总结
# ============================================================

'''
1. 缓存穿透防护
   - 对于空结果也应缓存（TTL 较短，如 60 秒）
   - 使用 Bloom Filter 识别热点 Key

2. 缓存击穿防护（热点 Key 失效）
   - 使用互斥锁，在缓存失效时只让一个线程更新
   - 实现"缓存预热"机制

3. 缓存雪崩防护（大量缓存同时失效）
   - 使用随机 TTL 偏移，避免集体失效
   - 实现降级策略：缓存不可用时直接查询数据库（有限制）

4. 缓存一致性
   - 采用"更新库后清缓存"策略
   - 关键数据使用事件驱动的级联失效
   - 定期数据对账（如每天夜间）

5. 监控告警
   - 监控缓存命中率（目标 > 80%）
   - 监控 Redis 内存占用（超过阈值告警）
   - 监控慢查询日志

6. 性能优化
   - 批量操作减少网络往返
   - 使用 Redis Pipeline 提高吞吐
   - 考虑使用 Redis Cluster 扩展容量
'''

