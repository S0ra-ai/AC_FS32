"""
配置文件 - PuppyFit 后端配置
包含：数据库、MQTT、SFTP、文件传输等所有配置
"""

import os
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional

# ========== 基础路径配置 ==========
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
VIDEO_DIR = STATIC_DIR / "videos"
THUMBNAIL_DIR = STATIC_DIR / "thumbnails"
TEMP_DIR = BASE_DIR / "temp_uploads"

# 创建必要的目录
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(VIDEO_DIR, exist_ok=True)
os.makedirs(THUMBNAIL_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

# ========== Pydantic Settings 类 ==========
class Settings(BaseSettings):
    """应用配置类"""
    
    # 调试模式
    DEBUG: bool = False
    
    # 服务器配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # MQTT配置
    MQTT_BROKER: str = "122.51.12.83"  # 服务器IP
    MQTT_PORT: int = 8883
    MQTT_KEEPALIVE: int = 60
    MQTT_USE_TLS: bool = True
    MQTT_USERNAME: str = "699c66127f2e6c302f56f83c_39cfbc84b336bdee"
    MQTT_PASSWORD: str = "e38f73f27e497136756e6836073099ab1268ce4c4d09904e7a4fb749e5bbfa2e"
    MQTT_CLIENT_ID: str = "699c66127f2e6c302f56f83c_39cfbc84b336bdee_0_0_2026022320"
    
    # MQTT主题前缀
    MQTT_TOPIC_PREFIX: str = "puppy"
    
    # 数据库配置
    DATABASE_URL: str = "sqlite+aiosqlite:///./puppy.db"
    
    # JWT配置
    SECRET_KEY: str = "puppy-backend-secret-key-2026"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # SFTP配置
    SFTP_HOST: str = "localhost"
    SFTP_PORT: int = 22
    SFTP_USERNAME: str = "puppy_sftp"
    SFTP_PASSWORD: str = "Puppy@2026"
    SFTP_REMOTE_PATH: str = "/uploads"
    SFTP_LOCAL_PATH: str = str(VIDEO_DIR)
    
    # 文件传输配置
    FILE_TRANSFER_MAX_RETRY: int = 3
    FILE_TRANSFER_RETRY_DELAY: int = 5
    FILE_TRANSFER_WORKER_INTERVAL: int = 5
    FILE_TRANSFER_MAX_CONCURRENT: int = 5
    FILE_TRANSFER_CHUNK_SIZE: int = 8192
    FILE_TRANSFER_MAX_FILE_SIZE: int = 500 * 1024 * 1024  # 500MB
    
    # 视频配置
    VIDEO_ALLOWED_EXTENSIONS: list = [".mp4", ".mov", ".avi", ".mkv", ".webm"]
    VIDEO_THUMBNAIL_SIZE: str = "320x240"
    VIDEO_THUMBNAIL_TIME: int = 5
    
    # 监控配置
    MONITOR_DATA_RETENTION_DAYS: int = 30
    MONITOR_MAX_ACTIVE_SESSIONS: int = 100
    MONITOR_HEARTBEAT_TIMEOUT: int = 10
    MONITOR_WEBSOCKET_PING_INTERVAL: int = 30
    
    # 分页配置
    PAGINATION_DEFAULT_LIMIT: int = 20
    PAGINATION_MAX_LIMIT: int = 100
    
    # CORS配置
    CORS_ORIGINS: list = [
        "http://localhost:3000",
        "http://localhost:8080",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8080",
    ]
    
    class Config:
        env_file = ".env"
        case_sensitive = False

# 创建全局设置实例
settings = Settings()

# ========== 数据库配置 ==========
DATABASES = {
    "puppy": "puppy.db",
    "audit": "audit_logs.db",
    "workout": "workout_records.db"
}

# ========== JWT配置（兼容旧代码）==========
JWT_SECRET_KEY = settings.SECRET_KEY
JWT_ALGORITHM = settings.ALGORITHM
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES

# ========== MQTT配置（兼容旧代码）==========
MQTT_BROKER = settings.MQTT_BROKER
MQTT_PORT = settings.MQTT_PORT
MQTT_KEEPALIVE = settings.MQTT_KEEPALIVE
MQTT_TOPIC_PREFIX = settings.MQTT_TOPIC_PREFIX

# MQTT主题定义
MQTT_TOPICS = {
    "control": f"{MQTT_TOPIC_PREFIX}/control/{{device_id}}",
    "data": f"{MQTT_TOPIC_PREFIX}/data/{{device_id}}",
    "event": f"{MQTT_TOPIC_PREFIX}/event/{{device_id}}",
    "file_notify": f"{MQTT_TOPIC_PREFIX}/file/notify/{{device_id}}",
    "file_status": f"{MQTT_TOPIC_PREFIX}/file/status/{{device_id}}",
    "log": f"{MQTT_TOPIC_PREFIX}/log/{{device_id}}",
}

# ========== SFTP配置（兼容旧代码）==========
SFTP_CONFIG = {
    "host": settings.SFTP_HOST,
    "port": settings.SFTP_PORT,
    "username": settings.SFTP_USERNAME,
    "password": settings.SFTP_PASSWORD,
    "remote_path": settings.SFTP_REMOTE_PATH,
    "local_path": settings.SFTP_LOCAL_PATH,
    "timeout": 30,
}

# ========== 文件传输配置（兼容旧代码）==========
FILE_TRANSFER_CONFIG = {
    "max_retry": settings.FILE_TRANSFER_MAX_RETRY,
    "retry_delay": settings.FILE_TRANSFER_RETRY_DELAY,
    "worker_interval": settings.FILE_TRANSFER_WORKER_INTERVAL,
    "max_concurrent": settings.FILE_TRANSFER_MAX_CONCURRENT,
    "chunk_size": settings.FILE_TRANSFER_CHUNK_SIZE,
    "max_file_size": settings.FILE_TRANSFER_MAX_FILE_SIZE,
    "allowed_extensions": settings.VIDEO_ALLOWED_EXTENSIONS,
}

# ========== 视频配置 ==========
VIDEO_CONFIG = {
    "storage_path": str(VIDEO_DIR),
    "thumbnail_path": str(THUMBNAIL_DIR),
    "temp_path": str(TEMP_DIR),
    "max_size": settings.FILE_TRANSFER_MAX_FILE_SIZE,
    "allowed_extensions": settings.VIDEO_ALLOWED_EXTENSIONS,
    "thumbnail_size": settings.VIDEO_THUMBNAIL_SIZE,
    "thumbnail_time": settings.VIDEO_THUMBNAIL_TIME,
}

# ========== 监控配置 ==========
MONITOR_CONFIG = {
    "data_retention_days": settings.MONITOR_DATA_RETENTION_DAYS,
    "max_active_sessions": settings.MONITOR_MAX_ACTIVE_SESSIONS,
    "heartbeat_timeout": settings.MONITOR_HEARTBEAT_TIMEOUT,
    "websocket_ping_interval": settings.MONITOR_WEBSOCKET_PING_INTERVAL,
}

# ========== 分页配置 ==========
PAGINATION = {
    "default_limit": settings.PAGINATION_DEFAULT_LIMIT,
    "max_limit": settings.PAGINATION_MAX_LIMIT,
}

# ========== CORS配置 ==========
CORS_ORIGINS = settings.CORS_ORIGINS

# ========== 运动类型映射 ==========
EXERCISE_TYPE_MAP = {
    "sit_up": "仰卧起坐",
    "pull_up": "引体向上",
    "push_up": "俯卧撑",
    "run": "跑步",
    "jump_rope": "跳绳",
    "squat": "深蹲",
    "plank": "平板支撑",
}

# ========== 角色映射 ==========
ROLE_MAP = {
    "parent": "student",
    "teacher": "teacher",
    "admin": "admin",
}

# ========== 语音配置 ==========
VOICE_CONFIG = {
    "commands": [
        "打个招呼",
        "鼓励我一下",
        "开始训练",
        "停止训练",
        "查询成绩",
        "播放音乐",
        "暂停",
        "继续"
    ],
    "tts_enabled": False,
    "tts_engine": "espeak",
    "tts_language": "zh",
}

# ========== 运动默认值 ==========
WORKOUT_DEFAULTS = {
    "target_count": 30,
    "duration_limit": 60,
    "rest_time": 30,
}

# ========== 日志配置 ==========
LOG_CONFIG = {
    "level": "DEBUG" if settings.DEBUG else "INFO",
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S",
    "file": "app.log",
    "max_size": 10 * 1024 * 1024,
    "backup_count": 5,
}

# ========== 速率限制 ==========
RATE_LIMIT = {
    "enabled": False,
    "times": 100,
    "seconds": 60,
}

# ========== 配置验证 ==========
def validate_config():
    """验证配置是否有效"""
    errors = []
    
    # 检查必要目录是否存在
    for dir_path in [VIDEO_DIR, THUMBNAIL_DIR, TEMP_DIR]:
        if not os.path.exists(dir_path):
            os.makedirs(dir_path, exist_ok=True)
            print(f"创建目录: {dir_path}")
    
    # 检查SFTP配置
    if not SFTP_CONFIG["username"] or not SFTP_CONFIG["password"]:
        errors.append("SFTP用户名或密码未配置")
    
    # 检查JWT密钥
    if settings.SECRET_KEY == "your-secret-key-change-in-production" and not settings.DEBUG:
        errors.append("生产环境请修改SECRET_KEY")
    
    # 检查MQTT配置
    if not settings.MQTT_USERNAME or not settings.MQTT_PASSWORD:
        errors.append("MQTT用户名或密码未配置")
    
    if errors:
        print("配置错误:")
        for error in errors:
            print(f"  - {error}")
        if not settings.DEBUG:
            raise Exception("配置错误，请检查")
    
    return True

# 执行配置验证
validate_config()

# 打印配置摘要（调试用）
if settings.DEBUG:
    print("=" * 50)
    print("PuppyFit 配置摘要")
    print("=" * 50)
    print(f"调试模式: {settings.DEBUG}")
    print(f"数据库: {settings.DATABASE_URL}")
    print(f"视频存储: {VIDEO_CONFIG['storage_path']}")
    print(f"MQTT服务器: {settings.MQTT_BROKER}:{settings.MQTT_PORT}")
    print(f"MQTT用户: {settings.MQTT_USERNAME}")
    print(f"SFTP用户: {settings.SFTP_USERNAME}")
    print(f"JWT过期时间: {settings.ACCESS_TOKEN_EXPIRE_MINUTES}分钟")
    print("=" * 50)
