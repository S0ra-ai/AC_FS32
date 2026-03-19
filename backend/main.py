"""
PuppyFit 后端主入口
集成所有API模块和配置
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import logging
import os
import atexit
import signal
import sys
from datetime import datetime

# 导入配置
from config import settings, STATIC_DIR, VIDEO_DIR, THUMBNAIL_DIR, CORS_ORIGINS, LOG_CONFIG

# 导入API路由 - 注意：所有模块已经在自己的文件中定义了prefix
from api import (
    auth_api, 
    student_api, 
    teacher_api, 
    parent_api, 
    admin_api,
    device_api, 
    file_api, 
    ws_api, 
    analysis_api, 
    voice_api,
    class_api, 
    exercise_api, 
    workout_api, 
    video_api, 
    monitor_api,
    file_transfer_api,
    tracking_api,
    face_api,
    analysis_enhanced_api,
    monitor_ws
    )

# 导入服务
from service.file_transfer_service import file_transfer_service
from mqtt_bridge import mqtt_client
from log_manager.audit_logger import audit_logger

# ========== 配置日志 ==========
import logging.config

# 确保日志目录存在
os.makedirs('logs', exist_ok=True)

LOGGING_CONFIG = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'default': {
            'format': LOG_CONFIG['format'],
            'datefmt': LOG_CONFIG['date_format'],
        },
        'detailed': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
            'datefmt': LOG_CONFIG['date_format'],
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'default',
            'level': 'DEBUG' if settings.DEBUG else 'INFO',
        },
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': 'logs/app.log',
            'maxBytes': LOG_CONFIG['max_size'],
            'backupCount': LOG_CONFIG['backup_count'],
            'formatter': 'detailed',
            'level': 'INFO',
        },
        'error_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': 'logs/error.log',
            'maxBytes': LOG_CONFIG['max_size'],
            'backupCount': LOG_CONFIG['backup_count'],
            'formatter': 'detailed',
            'level': 'ERROR',
        },
    },
    'root': {
        'level': 'DEBUG' if settings.DEBUG else 'INFO',
        'handlers': ['console', 'file', 'error_file'],
    },
    'loggers': {
        'uvicorn': {
            'level': 'INFO',
            'handlers': ['console'],
            'propagate': False,
        },
        'sqlalchemy': {
            'level': 'WARNING',
            'handlers': ['console'],
            'propagate': False,
        },
        'paramiko': {
            'level': 'WARNING',
            'handlers': ['console', 'file'],
            'propagate': False,
        },
    }
}

logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)

# ========== 打印启动信息 ==========
logger.info("=" * 60)
logger.info("🚀 PuppyFit 后端服务启动中...")
logger.info(f"📅 启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
logger.info(f"🔧 调试模式: {settings.DEBUG}")
logger.info(f"🌐 服务器地址: {settings.HOST}:{settings.PORT}")
logger.info(f"📁 视频存储目录: {VIDEO_DIR}")
logger.info("=" * 60)

# ========== 创建FastAPI应用 ==========
app = FastAPI(
    title="PuppyFit API",
    description="机器狗运动健康后端服务",
    version="3.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)

# ========== CORS配置 ==========
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ========== 注册所有路由 ==========
# 注意：所有路由模块已经在自己的文件中定义了prefix
# 例如：video_api.py 中定义了 router = APIRouter(prefix="/api/video")
# 所以这里不需要再加 prefix="/api"

# 基础API
app.include_router(auth_api.router)                    # 认证 - /api/auth
app.include_router(student_api.router)                  # 学生端 - /api/student
app.include_router(teacher_api.router)                  # 教师端 - /api/teacher
app.include_router(parent_api.router)                   # 家长端 - /api/parent
app.include_router(admin_api.router)                    # 管理员 - /api/admin

# 设备和工作流
app.include_router(device_api.router)                   # 设备管理 - /api/device
app.include_router(workout_api.router)                  # 运动工作流 - /api/workout
app.include_router(ws_api.router)                       # WebSocket - /ws

# 阶段二新增模块
app.include_router(video_api.router)                    # 视频管理 - /api/video
app.include_router(monitor_api.router)                  # 实时监控 - /api/monitor
app.include_router(file_transfer_api.router)            # 文件传输 - /api/file

# 其他模块
app.include_router(file_api.router)                     # 文件接口 - /api/file
app.include_router(analysis_api.router)                 # 数据分析 - /api/analysis
app.include_router(voice_api.router)                    # 语音 - /api/voice
app.include_router(class_api.router)                    # 班级管理 - /api/class
app.include_router(exercise_api.router)                 # 运动项目 - /api/exercise
app.include_router(tracking_api.router)  # 目标追踪
app.include_router(face_api.router)  # 人脸识别
app.include_router(analysis_enhanced_api.router)  # 数据分析增
app.include_router(monitor_ws.router)  # 监控WebSocket
logger.info(f"✅ 已注册 {len(app.routes)} 个路由")

# ========== 静态文件服务 ==========
# 确保静态文件目录存在
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(VIDEO_DIR, exist_ok=True)
os.makedirs(THUMBNAIL_DIR, exist_ok=True)

# 挂载静态文件
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
logger.info(f"✅ 静态文件服务已挂载: {STATIC_DIR}")

# ========== 启动事件 ==========
@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    logger.info("🔄 执行启动任务...")
    
    # 连接MQTT
    if mqtt_client.connect():
        logger.info("✅ MQTT客户端连接成功")
    else:
        logger.warning("⚠️ MQTT客户端连接失败，将在后台重试")
    
    # 检查文件传输服务
    pending_count = file_transfer_service.get_pending_count()
    if pending_count > 0:
        logger.info(f"📦 有待处理的文件传输任务: {pending_count}个")
    
    # 检查数据库连接
    try:
        import sqlite3
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        conn.close()
        logger.info(f"✅ 数据库连接成功，用户数: {user_count}")
    except Exception as e:
        logger.error(f"❌ 数据库连接失败: {e}")
    
    logger.info("✅ 启动任务完成")

@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行"""
    logger.info("🔄 执行清理任务...")
    
    # 断开MQTT连接
    mqtt_client.disconnect()
    logger.info("✅ MQTT客户端已断开")
    
    # 等待正在进行的文件传输完成
    pending = file_transfer_service.get_pending_count()
    if pending > 0:
        logger.info(f"⏳ 等待 {pending} 个文件传输任务完成...")
    
    logger.info("✅ 清理任务完成")

# ========== 根路由 ==========
@app.get("/")
async def root():
    """根路由，返回API信息"""
    return {
        "name": "PuppyFit API",
        "version": "3.0.0",
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "docs": "/docs" if settings.DEBUG else "请在生产环境关闭文档",
        "endpoints": {
            "total": len(app.routes),
            "auth": "/api/auth/login",
            "teacher": "/api/teacher/students",
            "parent": "/api/parent/tasks",
            "admin": "/api/admin/dashboard",
            "video": "/api/video/list",
            "monitor": "/api/monitor/active",
            "file": "/api/file/stats",
        }
    }

# ========== 健康检查 ==========
@app.get("/health")
async def health_check():
    """健康检查接口"""
    import time
    
    health_status = {
        "status": "healthy",
        "timestamp": time.time(),
        "services": {
            "api": "ok",
            "database": "unknown",
            "mqtt": "disconnected"
        }
    }
    
    # 检查数据库
    try:
        import sqlite3
        conn = sqlite3.connect('puppy.db')
        conn.cursor().execute("SELECT 1").fetchone()
        conn.close()
        health_status["services"]["database"] = "ok"
    except Exception as e:
        health_status["services"]["database"] = f"error: {str(e)}"
        health_status["status"] = "degraded"
    
    # 检查MQTT
    if hasattr(mqtt_client, 'connected') and mqtt_client.connected:
        health_status["services"]["mqtt"] = "connected"
    else:
        health_status["services"]["mqtt"] = "disconnected"
        health_status["status"] = "degraded"
    
    return health_status

# ========== 信号处理 ==========
def signal_handler(sig, frame):
    """处理退出信号"""
    logger.info("接收到退出信号，正在关闭服务...")
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# ========== 注册退出处理 ==========
@atexit.register
def cleanup():
    """程序退出时清理"""
    logger.info("🔄 程序退出，执行清理...")
    if hasattr(mqtt_client, 'disconnect'):
        mqtt_client.disconnect()
    logger.info("✅ 清理完成")

# ========== 启动日志 ==========
logger.info("=" * 60)
logger.info("✅ PuppyFit 后端服务启动完成")
logger.info(f"📡 监听地址: {settings.HOST}:{settings.PORT}")
if settings.DEBUG:
    logger.info(f"📚 API文档: http://localhost:{settings.PORT}/docs")
else:
    logger.info("📚 API文档: 生产环境已禁用")
logger.info("=" * 60)

# ========== 如果直接运行此文件 ==========
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="debug" if settings.DEBUG else "info"
    )
