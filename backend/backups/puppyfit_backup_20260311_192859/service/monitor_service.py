"""
实时监控服务 - 管理运动监控会话和数据
"""
import asyncio
import json
import logging
import sqlite3
from datetime import datetime
from typing import Dict, Optional, List
from fastapi import WebSocket

logger = logging.getLogger(__name__)

class MonitorService:
    """实时监控服务"""
    
    def __init__(self):
        self.active_sessions: Dict[str, dict] = {}  # session_id -> session info
        self.websocket_connections: Dict[str, List[WebSocket]] = {}  # student_id -> [websockets]
        self._init_db()
    
    def _init_db(self):
        """初始化数据库"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 创建监控会话表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS monitor_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT UNIQUE,
                    student_id TEXT,
                    teacher_id TEXT,
                    device_id TEXT,
                    status TEXT DEFAULT 'active',
                    start_time TIMESTAMP,
                    end_time TIMESTAMP,
                    created_at TIMESTAMP
                )
            """)
            
            # 创建监控数据表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS monitor_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    student_id TEXT,
                    timestamp TIMESTAMP,
                    count INTEGER DEFAULT 0,
                    pose_state TEXT,
                    confidence REAL,
                    heart_rate INTEGER,
                    calories REAL,
                    duration INTEGER,
                    target_count INTEGER,
                    progress REAL
                )
            """)
            
            conn.commit()
            conn.close()
            logger.info("监控数据库表初始化成功")
        except Exception as e:
            logger.error(f"监控数据库表初始化失败: {e}")
    
    async def start_session(self, student_id: str, teacher_id: str, device_id: str = None) -> str:
        """开始监控会话"""
        import uuid
        session_id = f"mon_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
        
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO monitor_sessions 
            (session_id, student_id, teacher_id, device_id, status, start_time, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session_id, student_id, teacher_id, device_id, 'active',
            datetime.now().isoformat(), datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
        
        # 保存到内存
        self.active_sessions[session_id] = {
            "session_id": session_id,
            "student_id": student_id,
            "teacher_id": teacher_id,
            "device_id": device_id,
            "start_time": datetime.now().isoformat(),
            "status": "active"
        }
        
        logger.info(f"开始监控会话: {session_id}, 学生: {student_id}, 教师: {teacher_id}")
        return session_id
    
    async def end_session(self, session_id: str):
        """结束监控会话"""
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE monitor_sessions 
            SET status = 'ended', end_time = ? 
            WHERE session_id = ?
        """, (datetime.now().isoformat(), session_id))
        
        conn.commit()
        conn.close()
        
        # 从内存中移除
        if session_id in self.active_sessions:
            self.active_sessions[session_id]["status"] = "ended"
            self.active_sessions[session_id]["end_time"] = datetime.now().isoformat()
        
        logger.info(f"结束监控会话: {session_id}")
    
    async def save_monitor_data(self, session_id: str, data: dict):
        """保存监控数据点"""
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 获取学生ID
        student_id = None
        if session_id in self.active_sessions:
            student_id = self.active_sessions[session_id].get("student_id")
        
        if not student_id:
            cursor.execute("SELECT student_id FROM monitor_sessions WHERE session_id = ?", (session_id,))
            row = cursor.fetchone()
            student_id = row[0] if row else None
        
        cursor.execute("""
            INSERT INTO monitor_data 
            (session_id, student_id, timestamp, count, pose_state, confidence, 
             heart_rate, calories, duration, target_count, progress)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session_id,
            student_id,
            data.get("timestamp", datetime.now().isoformat()),
            data.get("count", 0),
            data.get("pose_state"),
            data.get("confidence"),
            data.get("heart_rate"),
            data.get("calories"),
            data.get("duration", 0),
            data.get("target_count"),
            data.get("progress")
        ))
        
        conn.commit()
        conn.close()
        
        # 推送实时数据到WebSocket
        await self.broadcast_to_student(student_id, {
            "type": "monitor_data",
            "session_id": session_id,
            "data": data
        })
    
    async def register_websocket(self, student_id: str, websocket: WebSocket):
        """注册WebSocket连接"""
        if student_id not in self.websocket_connections:
            self.websocket_connections[student_id] = []
        self.websocket_connections[student_id].append(websocket)
        logger.info(f"WebSocket注册: 学生 {student_id}, 当前连接数: {len(self.websocket_connections[student_id])}")
    
    async def unregister_websocket(self, student_id: str, websocket: WebSocket):
        """注销WebSocket连接"""
        if student_id in self.websocket_connections:
            if websocket in self.websocket_connections[student_id]:
                self.websocket_connections[student_id].remove(websocket)
            if not self.websocket_connections[student_id]:
                del self.websocket_connections[student_id]
        logger.info(f"WebSocket注销: 学生 {student_id}")
    
    async def broadcast_to_student(self, student_id: str, message: dict):
        """向特定学生的所有连接广播消息"""
        if student_id not in self.websocket_connections:
            return
        
        disconnected = []
        for websocket in self.websocket_connections[student_id]:
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"WebSocket发送失败: {e}")
                disconnected.append(websocket)
        
        # 清理断开的连接
        for websocket in disconnected:
            await self.unregister_websocket(student_id, websocket)
    
    async def get_active_sessions(self, teacher_id: str = None, student_id: str = None) -> List[dict]:
        """获取活跃的监控会话"""
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = "SELECT * FROM monitor_sessions WHERE status = 'active'"
        params = []
        
        if teacher_id:
            query += " AND teacher_id = ?"
            params.append(teacher_id)
        if student_id:
            query += " AND student_id = ?"
            params.append(student_id)
        
        query += " ORDER BY start_time DESC"
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        sessions = [dict(row) for row in rows]
        conn.close()
        return sessions
    
    async def get_session_history(self, student_id: str, limit: int = 50) -> List[dict]:
        """获取学生的监控历史"""
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM monitor_sessions 
            WHERE student_id = ? 
            ORDER BY start_time DESC 
            LIMIT ?
        """, (student_id, limit))
        
        rows = cursor.fetchall()
        sessions = [dict(row) for row in rows]
        conn.close()
        return sessions
    
    async def get_session_data(self, session_id: str, limit: int = 1000) -> List[dict]:
        """获取监控会话的详细数据"""
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM monitor_data 
            WHERE session_id = ? 
            ORDER BY timestamp ASC 
            LIMIT ?
        """, (session_id, limit))
        
        rows = cursor.fetchall()
        data = [dict(row) for row in rows]
        conn.close()
        return data

# 创建全局实例
monitor_service = MonitorService()
