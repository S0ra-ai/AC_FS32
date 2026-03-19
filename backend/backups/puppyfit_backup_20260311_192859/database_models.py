"""
数据库模型 - 保存仰卧起坐成绩
"""
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os

Base = declarative_base()

class WorkoutRecord(Base):
    """仰卧起坐成绩记录表"""
    __tablename__ = 'workout_records'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(50), unique=True, index=True)  # 任务ID
    device_id = Column(String(50), index=True)             # 设备ID
    user_id = Column(String(50), index=True)               # 用户ID
    final_count = Column(Integer)                           # 最终完成个数
    target_count = Column(Integer)                          # 目标个数
    elapsed_time = Column(Integer)                          # 用时（秒）
    status = Column(String(20))                             # 完成状态：completed/timeout/manual
    created_at = Column(DateTime, default=datetime.utcnow)  # 创建时间
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'task_id': self.task_id,
            'device_id': self.device_id,
            'user_id': self.user_id,
            'final_count': self.final_count,
            'target_count': self.target_count,
            'elapsed_time': self.elapsed_time,
            'status': self.status,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

class DatabaseManager:
    """数据库管理器"""
    
    def __init__(self, db_path='workout_records.db'):
        self.db_path = db_path
        self.engine = create_engine(f'sqlite:///{db_path}', echo=False)
        self.Session = sessionmaker(bind=self.engine)
        
        # 创建表
        Base.metadata.create_all(self.engine)
        print(f"✅ 数据库初始化完成: {db_path}")
    
    def save_workout(self, task_id, device_id, user_id, final_count, 
                    target_count, elapsed_time, status):
        """保存运动成绩"""
        session = self.Session()
        try:
            record = WorkoutRecord(
                task_id=task_id,
                device_id=device_id,
                user_id=user_id,
                final_count=final_count,
                target_count=target_count,
                elapsed_time=elapsed_time,
                status=status
            )
            session.add(record)
            session.commit()
            print(f"✅ 成绩已保存: {final_count}/{target_count} 个, 用时 {elapsed_time}秒")
            return record
        except Exception as e:
            session.rollback()
            print(f"❌ 保存失败: {e}")
            return None
        finally:
            session.close()
    
    def get_all_records(self, limit=100):
        """获取所有成绩记录"""
        session = self.Session()
        try:
            records = session.query(WorkoutRecord).order_by(
                WorkoutRecord.created_at.desc()
            ).limit(limit).all()
            return [r.to_dict() for r in records]
        finally:
            session.close()
    
    def get_user_records(self, user_id, limit=50):
        """获取指定用户的所有成绩"""
        session = self.Session()
        try:
            records = session.query(WorkoutRecord).filter(
                WorkoutRecord.user_id == user_id
            ).order_by(
                WorkoutRecord.created_at.desc()
            ).limit(limit).all()
            return [r.to_dict() for r in records]
        finally:
            session.close()

# 创建全局数据库管理器
db_manager = DatabaseManager()
# ========== 阶段二：视频管理表 ==========

class Video(Base):
    """视频记录表"""
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(String(50), unique=True, index=True, nullable=False)
    task_id = Column(String(50), index=True)
    student_id = Column(String(50), index=True, nullable=False)
    device_id = Column(String(50))
    file_name = Column(String(200), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer)  # 字节
    duration = Column(Integer)  # 秒
    thumbnail_path = Column(String(500))
    checksum = Column(String(100))
    status = Column(String(20), default='active')  # active/deleted
    exercise_type = Column(String(50))  # 运动类型
    exercise_count = Column(Integer)  # 完成个数
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "video_id": self.video_id,
            "task_id": self.task_id,
            "student_id": self.student_id,
            "device_id": self.device_id,
            "file_name": self.file_name,
            "file_size": self.file_size,
            "duration": self.duration,
            "status": self.status,
            "exercise_type": self.exercise_type,
            "exercise_count": self.exercise_count,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
