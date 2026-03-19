from sqlalchemy import (
    Column, Integer, String, Float, 
    DateTime, ForeignKey, Text, JSON
)
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()

class Device(Base):
    __tablename__ = "devices"
    
    device_id = Column(String, primary_key=True)
    device_name = Column(String, nullable=False)
    usrid = Column(String, nullable=False)  # 绑定的用户ID
    firmware_version = Column(String)
    ip = Column(String)
    battery = Column(Integer, default=100)
    status = Column(String, default="offline")  # online/offline
    last_heartbeat = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

class User(Base):
    __tablename__ = "users"
    
    user_id = Column(String, primary_key=True)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False)  # student/teacher/admin
    real_name = Column(String)
    class_name = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

class Log(Base):
    __tablename__ = "logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String)
    level = Column(String)  # info/warning/error
    type = Column(String)
    message = Column(Text)
    meta = Column(JSON)
    timestamp = Column(DateTime, default=datetime.utcnow)