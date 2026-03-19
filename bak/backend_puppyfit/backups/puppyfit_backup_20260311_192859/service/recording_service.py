"""
录像服务 - 管理录像任务
"""
import sqlite3
import logging
import os
from datetime import datetime
from typing import Optional, Dict, List
import uuid

from config import VIDEO_CONFIG

logger = logging.getLogger(__name__)

class RecordingService:
    """录像服务"""
    
    def __init__(self):
        self._init_db()
        self.active_recordings: Dict[str, dict] = {}
    
    def _init_db(self):
        """初始化数据库表"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 录像记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS recordings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recording_id TEXT UNIQUE,
                    user_id TEXT,
                    user_name TEXT,
                    device_id TEXT,
                    command TEXT,
                    video_name TEXT,
                    video_path TEXT,
                    status TEXT DEFAULT 'pending',
                    start_time TIMESTAMP,
                    end_time TIMESTAMP,
                    file_size INTEGER,
                    duration INTEGER,
                    created_at TIMESTAMP,
                    completed_at TIMESTAMP
                )
            """)
            
            # 创建索引
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_recordings_user ON recordings(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_recordings_status ON recordings(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_recordings_start ON recordings(start_time)")
            
            conn.commit()
            conn.close()
            logger.info("✅ 录像表初始化成功")
        except Exception as e:
            logger.error(f"❌ 录像表初始化失败: {e}")
    
    def start_recording(self, user_id: str, device_id: str, video_name: str = None, command: dict = None) -> str:
        """开始录像"""
        recording_id = f"rec_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
        
        if not video_name:
            video_name = f"record_{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        video_path = f"{VIDEO_CONFIG['storage_path']}/{video_name}.mp4"
        
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO recordings 
            (recording_id, user_id, user_name, device_id, command, video_name, video_path, 
             status, start_time, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            recording_id,
            user_id,
            self._get_user_name(user_id),
            device_id,
            str(command),
            video_name,
            video_path,
            'recording',
            datetime.now().isoformat(),
            datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
        
        # 记录到活跃录像
        self.active_recordings[recording_id] = {
            "recording_id": recording_id,
            "user_id": user_id,
            "device_id": device_id,
            "video_name": video_name,
            "video_path": video_path,
            "start_time": datetime.now().isoformat(),
            "status": "recording"
        }
        
        logger.info(f"📹 开始录像: {recording_id}, 用户: {user_id}, 设备: {device_id}")
        return recording_id
    
    def stop_recording(self, recording_id: str = None, user_id: str = None, device_id: str = None) -> bool:
        """停止录像"""
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 查找正在进行的录像
        query = "SELECT recording_id FROM recordings WHERE status = 'recording'"
        params = []
        
        if recording_id:
            query += " AND recording_id = ?"
            params.append(recording_id)
        elif user_id:
            query += " AND user_id = ?"
            params.append(user_id)
        elif device_id:
            query += " AND device_id = ?"
            params.append(device_id)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        if not rows:
            conn.close()
            return False
        
        for row in rows:
            rid = row[0]
            cursor.execute("""
                UPDATE recordings 
                SET status = 'completed', end_time = ?, completed_at = ?
                WHERE recording_id = ?
            """, (datetime.now().isoformat(), datetime.now().isoformat(), rid))
            
            if rid in self.active_recordings:
                del self.active_recordings[rid]
            
            logger.info(f"📹 停止录像: {rid}")
        
        conn.commit()
        conn.close()
        return True
    
    def update_recording_file(self, recording_id: str, file_size: int, duration: int):
        """更新录像文件信息"""
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE recordings 
            SET file_size = ?, duration = ?, status = 'completed'
            WHERE recording_id = ?
        """, (file_size, duration, recording_id))
        
        conn.commit()
        conn.close()
        
        if recording_id in self.active_recordings:
            del self.active_recordings[recording_id]
        
        logger.info(f"📹 录像完成: {recording_id}, 大小: {file_size}, 时长: {duration}")
    
    def get_user_recordings(self, user_id: str, limit: int = 20) -> List[dict]:
        """获取用户的录像记录"""
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM recordings 
            WHERE user_id = ? 
            ORDER BY start_time DESC 
            LIMIT ?
        """, (user_id, limit))
        
        rows = cursor.fetchall()
        recordings = [dict(row) for row in rows]
        conn.close()
        
        return recordings
    
    def get_active_recording(self, user_id: str = None, device_id: str = None) -> Optional[dict]:
        """获取当前活跃的录像"""
        if user_id:
            for rid, rec in self.active_recordings.items():
                if rec["user_id"] == user_id:
                    return rec
        elif device_id:
            for rid, rec in self.active_recordings.items():
                if rec["device_id"] == device_id:
                    return rec
        return None
    
    def _get_user_name(self, user_id: str) -> str:
        """获取用户姓名"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            cursor.execute("SELECT real_name FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            conn.close()
            return row[0] if row else "未知"
        except:
            return "未知"

# 创建全局实例
recording_service = RecordingService()
