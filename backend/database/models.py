'''
:brief ORM 数据模型定义
:desc 包含用户、设备、遥测记录、地图、对话消息等核心数据表。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _gen_uuid() -> str:
    return uuid.uuid4().hex


class User(Base):
    '''用户表：管理后台登录账户'''

    __tablename__ = "users"

    id = Column(String(32), primary_key=True, default=_gen_uuid)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)
    role = Column(String(16), nullable=False, default="viewer")  # admin / operator / viewer
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    messages = relationship("ConversationMessage", back_populates="user", lazy="dynamic")


class Device(Base):
    '''设备表：注册的机器人终端'''

    __tablename__ = "devices"

    id = Column(String(32), primary_key=True, default=_gen_uuid)
    device_id = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(128), nullable=False, default="")
    platform_type = Column(Integer, nullable=False, default=1)  # 1=小车, 2=小狗
    is_online = Column(Boolean, default=False, nullable=False)
    last_heartbeat = Column(DateTime, nullable=True)
    config_json = Column(Text, nullable=True)  # 设备配置 JSON
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    telemetry_records = relationship("TelemetryRecord", back_populates="device", lazy="dynamic")
    maps = relationship("Map", back_populates="device", lazy="dynamic")


class TelemetryRecord(Base):
    '''遥测记录表：设备上报的实时数据'''

    __tablename__ = "telemetry_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(32), ForeignKey("devices.id"), nullable=False, index=True)
    timestamp = Column(DateTime, default=_utcnow, nullable=False, index=True)
    battery_mv = Column(Integer, nullable=True)          # 电池电压 (mV)
    cpu_temp = Column(Float, nullable=True)               # CPU 温度 (°C)
    imu_data = Column(Text, nullable=True)                # IMU 六轴数据 (JSON)
    extras = Column(Text, nullable=True)                  # 扩展字段 (JSON)

    device = relationship("Device", back_populates="telemetry_records")


class Map(Base):
    '''地图表：设备生成的栅格地图'''

    __tablename__ = "maps"

    id = Column(String(32), primary_key=True, default=_gen_uuid)
    device_id = Column(String(32), ForeignKey("devices.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False, default="")
    resolution = Column(Float, nullable=False, default=0.05)  # 米/像素
    width = Column(Integer, nullable=False, default=0)
    height = Column(Integer, nullable=False, default=0)
    grid_data = Column(LargeBinary, nullable=True)             # 栅格二进制
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    device = relationship("Device", back_populates="maps")


class ConversationMessage(Base):
    '''对话消息表：LLM 会话记录'''

    __tablename__ = "conversation_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(32), ForeignKey("users.id"), nullable=False, index=True)
    device_id = Column(String(64), nullable=True, index=True)  # 关联设备（可为空）
    role = Column(String(16), nullable=False)                   # user / assistant / system
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    user = relationship("User", back_populates="messages")


class ExerciseSession(Base):
    '''运动训练会话记录'''

    __tablename__ = "exercise_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(32), ForeignKey("devices.id"), nullable=False, index=True)
    user_id = Column(String(32), ForeignKey("users.id"), nullable=True, index=True)
    class_name = Column(String(128), nullable=True, index=True)
    task_name = Column(String(128), nullable=True)
    exercise_type = Column(String(32), nullable=False, index=True)
    duration_sec = Column(Integer, default=0)
    rep_count = Column(Integer, default=0)
    avg_interval = Column(Float, default=0.0)
    direction = Column(String(16), default="unknown")
    created_at = Column(DateTime, default=_utcnow, nullable=False, index=True)

    device = relationship("Device")
    user = relationship("User")
