'''
:brief ORM 数据模型定义
:desc 包含用户、设备、遥测记录、地图、对话消息、教师、学生、班级、
     运动项目、管理日志、成就、任务等核心数据表。

:author AC_FS32
:date 2026/03/19
:version 1.2.0
:history
    1.2.0 - 2026/03/21
        :brief ConversationMessage 新增 conversation_id 字段
    1.1.0 - 2026/03/21
        :brief 新增 Teacher, Student, Class, ExerciseType, AdminLog, Achievement, Task 模型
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
    teacher_profile = relationship("Teacher", back_populates="user", uselist=False)
    student_profile = relationship("Student", back_populates="user", uselist=False)
    achievements = relationship("Achievement", back_populates="user", lazy="dynamic")
    admin_logs = relationship("AdminLog", back_populates="operator", lazy="dynamic")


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
    device_id = Column(String(64), nullable=True, index=True)       # 关联设备（可为空）
    conversation_id = Column(String(32), nullable=False, index=True) # 会话 ID（多轮对话分组）
    role = Column(String(16), nullable=False)                        # user / assistant / system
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


class Teacher(Base):
    '''教师表'''

    __tablename__ = "teachers"

    id = Column(String(32), primary_key=True, default=_gen_uuid)
    user_id = Column(String(32), ForeignKey("users.id"), nullable=True, unique=True)
    name = Column(String(64), nullable=False)
    employee_id = Column(String(32), unique=True, nullable=False)
    phone = Column(String(20), nullable=True)
    status = Column(String(16), nullable=False, default="active")
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    user = relationship("User", back_populates="teacher_profile")
    classes = relationship("Class", back_populates="head_teacher", lazy="dynamic")
    tasks = relationship("Task", back_populates="teacher", lazy="dynamic")


class Class(Base):
    '''班级表'''

    __tablename__ = "classes"

    id = Column(String(32), primary_key=True, default=_gen_uuid)
    name = Column(String(64), nullable=False, unique=True)
    grade = Column(Integer, nullable=False, default=1)
    head_teacher_id = Column(String(32), ForeignKey("teachers.id"), nullable=True)
    student_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    head_teacher = relationship("Teacher", back_populates="classes")
    students = relationship("Student", back_populates="class_ref", lazy="dynamic")


class Student(Base):
    '''学生表'''

    __tablename__ = "students"

    id = Column(String(32), primary_key=True, default=_gen_uuid)
    user_id = Column(String(32), ForeignKey("users.id"), nullable=True, unique=True)
    name = Column(String(64), nullable=False)
    student_id = Column(String(32), unique=True, nullable=False)
    class_id = Column(String(32), ForeignKey("classes.id"), nullable=True, index=True)
    parent_name = Column(String(64), nullable=True)
    parent_phone = Column(String(20), nullable=True)
    status = Column(String(16), nullable=False, default="active")
    last_active = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    user = relationship("User", back_populates="student_profile")
    class_ref = relationship("Class", back_populates="students")
    tasks = relationship("Task", back_populates="student", lazy="dynamic")


class ExerciseType(Base):
    '''运动项目表'''

    __tablename__ = "exercise_types"

    id = Column(String(32), primary_key=True, default=_gen_uuid)
    name = Column(String(64), nullable=False, unique=True)
    unit = Column(String(16), nullable=False, default="个")
    description = Column(Text, nullable=True)
    status = Column(String(16), nullable=False, default="active")
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class AdminLog(Base):
    '''管理操作日志表'''

    __tablename__ = "admin_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    operator_id = Column(String(32), ForeignKey("users.id"), nullable=False, index=True)
    operator_name = Column(String(64), nullable=False)
    action_type = Column(String(32), nullable=False, index=True)
    target = Column(String(128), nullable=False)
    detail = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False, index=True)

    operator = relationship("User", back_populates="admin_logs")


class Achievement(Base):
    '''成就/勋章表'''

    __tablename__ = "achievements"

    id = Column(String(32), primary_key=True, default=_gen_uuid)
    user_id = Column(String(32), ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String(32), nullable=False, index=True)
    title = Column(String(64), nullable=False)
    description = Column(Text, nullable=True)
    icon = Column(String(16), nullable=False, default="🏅")
    earned_at = Column(DateTime, default=_utcnow, nullable=False)

    user = relationship("User", back_populates="achievements")


class Task(Base):
    '''任务表：教师布置的运动任务'''

    __tablename__ = "tasks"

    id = Column(String(32), primary_key=True, default=_gen_uuid)
    title = Column(String(128), nullable=False)
    teacher_id = Column(String(32), ForeignKey("teachers.id"), nullable=False, index=True)
    student_id = Column(String(32), ForeignKey("students.id"), nullable=True, index=True)
    device_id = Column(String(32), ForeignKey("devices.id"), nullable=True)
    exercise_type = Column(String(32), nullable=False)
    target_count = Column(Integer, nullable=False)
    unit = Column(String(16), nullable=False, default="个")
    weight = Column(Float, nullable=False, default=1.0)
    deadline = Column(DateTime, nullable=True)
    status = Column(String(16), nullable=False, default="pending")
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    teacher = relationship("Teacher", back_populates="tasks")
    student = relationship("Student", back_populates="tasks")
    device = relationship("Device")
