"""
人脸识别服务 - 处理终端上报的人脸识别结果
"""
import sqlite3
import logging
import json
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

class FaceService:
    """人脸识别服务"""
    
    def __init__(self):
        self._init_db()
        self.current_faces: Dict[str, dict] = {}  # 设备当前识别到的人脸缓存
    
    def _init_db(self):
        """初始化数据库表"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 人脸识别记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS face_recognition (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recognition_id TEXT UNIQUE,
                    device_id TEXT,
                    task_id TEXT,
                    image_id TEXT,
                    student_id TEXT,
                    student_name TEXT,
                    confidence REAL,
                    bbox TEXT,
                    timestamp TIMESTAMP,
                    created_at TIMESTAMP
                )
            """)
            
            # 人脸识别统计表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS face_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT,
                    task_id TEXT,
                    recognition_count INTEGER DEFAULT 0,
                    avg_confidence REAL,
                    first_seen TIMESTAMP,
                    last_seen TIMESTAMP,
                    created_at TIMESTAMP,
                    updated_at TIMESTAMP
                )
            """)
            
            # 视频命名记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS video_naming (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    video_id TEXT,
                    original_name TEXT,
                    generated_name TEXT,
                    student_id TEXT,
                    student_name TEXT,
                    class_name TEXT,
                    exercise_count INTEGER,
                    task_id TEXT,
                    confidence REAL,
                    created_at TIMESTAMP
                )
            """)
            
            # 创建索引
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_face_device ON face_recognition(device_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_face_task ON face_recognition(task_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_face_student ON face_recognition(student_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_face_time ON face_recognition(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_face_stats_student ON face_stats(student_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_video_naming_video ON video_naming(video_id)")
            
            conn.commit()
            conn.close()
            logger.info("✅ 人脸识别表初始化成功")
        except Exception as e:
            logger.error(f"❌ 人脸识别表初始化失败: {e}")
    
    def save_recognition(self, device_id: str, task_id: str, data: dict) -> Optional[str]:
        """保存人脸识别结果"""
        try:
            recognition_id = f"face_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
            
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 获取人脸信息
            faces = data.get('faces', [])
            image_id = data.get('image_id', '')
            timestamp = data.get('timestamp', datetime.now().isoformat())
            
            for face in faces:
                student_id = face.get('student_id', '')
                student_name = face.get('student_name', '')
                confidence = face.get('confidence', 0)
                bbox = json.dumps(face.get('bbox', []))
                
                # 保存识别记录
                cursor.execute("""
                    INSERT INTO face_recognition 
                    (recognition_id, device_id, task_id, image_id, student_id, student_name,
                     confidence, bbox, timestamp, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    f"{recognition_id}_{face.get('index', 0)}",
                    device_id, task_id, image_id, student_id, student_name,
                    confidence, bbox, timestamp, datetime.now().isoformat()
                ))
                
                # 更新统计
                self._update_stats(cursor, student_id, task_id, confidence, timestamp)
                
                # 更新缓存
                self.current_faces[device_id] = {
                    "student_id": student_id,
                    "student_name": student_name,
                    "confidence": confidence,
                    "timestamp": timestamp,
                    "bbox": bbox
                }
            
            conn.commit()
            conn.close()
            
            logger.info(f"✅ 人脸识别记录保存成功: {device_id}, 识别到 {len(faces)} 张脸")
            return recognition_id
        except Exception as e:
            logger.error(f"❌ 保存人脸识别记录失败: {e}")
            return None
    
    def _update_stats(self, cursor, student_id: str, task_id: str, confidence: float, timestamp: str):
        """更新识别统计"""
        if not student_id:
            return
        
        # 检查是否存在统计记录
        cursor.execute("""
            SELECT id, recognition_count, avg_confidence FROM face_stats 
            WHERE student_id = ? AND task_id = ?
        """, (student_id, task_id))
        
        row = cursor.fetchone()
        
        if row:
            # 更新现有记录
            stats_id = row[0]
            count = row[1] + 1
            old_avg = row[2]
            new_avg = (old_avg * (count - 1) + confidence) / count
            
            cursor.execute("""
                UPDATE face_stats 
                SET recognition_count = ?, avg_confidence = ?, last_seen = ?, updated_at = ?
                WHERE id = ?
            """, (count, new_avg, timestamp, datetime.now().isoformat(), stats_id))
        else:
            # 新建统计记录
            cursor.execute("""
                INSERT INTO face_stats 
                (student_id, task_id, recognition_count, avg_confidence, first_seen, last_seen, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (student_id, task_id, 1, confidence, timestamp, timestamp, 
                  datetime.now().isoformat(), datetime.now().isoformat()))
    
    def get_current_face(self, device_id: str) -> Optional[dict]:
        """获取设备当前识别到的人脸"""
        if device_id in self.current_faces:
            face = self.current_faces[device_id]
            # 检查是否过期（10秒内）
            try:
                last_time = datetime.fromisoformat(face['timestamp'])
                if datetime.now() - last_time < timedelta(seconds=10):
                    return face
            except:
                pass
        return None
    
    def get_recognition_history(self, device_id: str = None, task_id: str = None,
                               student_id: str = None, limit: int = 100) -> List[dict]:
        """获取识别历史"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = "SELECT * FROM face_recognition WHERE 1=1"
            params = []
            
            if device_id:
                query += " AND device_id = ?"
                params.append(device_id)
            if task_id:
                query += " AND task_id = ?"
                params.append(task_id)
            if student_id:
                query += " AND student_id = ?"
                params.append(student_id)
            
            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            history = []
            for row in rows:
                record = dict(row)
                record['bbox'] = json.loads(record['bbox']) if record['bbox'] else []
                history.append(record)
            
            conn.close()
            return history
        except Exception as e:
            logger.error(f"❌ 获取识别历史失败: {e}")
            return []
    
    def get_student_stats(self, student_id: str, days: int = 30) -> dict:
        """获取学生识别统计"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 总识别次数
            cursor.execute("""
                SELECT COUNT(*) FROM face_recognition 
                WHERE student_id = ? AND timestamp > ?
            """, (student_id, (datetime.now() - timedelta(days=days)).isoformat()))
            total_count = cursor.fetchone()[0] or 0
            
            # 平均置信度
            cursor.execute("""
                SELECT AVG(confidence) FROM face_recognition 
                WHERE student_id = ?
            """, (student_id,))
            avg_confidence = cursor.fetchone()[0] or 0
            
            # 按任务统计
            cursor.execute("""
                SELECT task_id, COUNT(*) as count, AVG(confidence) as avg_conf
                FROM face_recognition 
                WHERE student_id = ?
                GROUP BY task_id
                ORDER BY timestamp DESC
                LIMIT 10
            """, (student_id,))
            
            tasks = []
            for row in cursor.fetchall():
                tasks.append({
                    "task_id": row[0],
                    "count": row[1],
                    "avg_confidence": round(row[2], 2)
                })
            
            conn.close()
            
            return {
                "student_id": student_id,
                "total_recognition": total_count,
                "avg_confidence": round(avg_confidence, 2),
                "tasks": tasks
            }
        except Exception as e:
            logger.error(f"❌ 获取学生统计失败: {e}")
            return {}
    
    def generate_video_name(self, video_id: str, student_id: str, 
                           exercise_count: int, task_id: str = None) -> str:
        """生成视频名称（班级_姓名_次数）"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 获取学生信息和班级
            cursor.execute("""
                SELECT u.real_name, c.name 
                FROM users u
                LEFT JOIN classes c ON u.class_name = c.name
                WHERE u.user_id = ?
            """, (student_id,))
            
            row = cursor.fetchone()
            student_name = row[0] if row else "未知"
            class_name = row[1] if row and row[1] else "未分班"
            
            # 获取原始视频名称
            cursor.execute("SELECT file_name FROM videos WHERE video_id = ?", (video_id,))
            original_name = cursor.fetchone()
            original_name = original_name[0] if original_name else "unknown.mp4"
            
            # 生成新名称
            import os
            ext = os.path.splitext(original_name)[1]
            generated_name = f"{class_name}_{student_name}_{exercise_count}{ext}"
            
            # 保存命名记录
            cursor.execute("""
                INSERT INTO video_naming 
                (video_id, original_name, generated_name, student_id, student_name,
                 class_name, exercise_count, task_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                video_id, original_name, generated_name, student_id, student_name,
                class_name, exercise_count, task_id, datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            
            logger.info(f"✅ 视频命名成功: {original_name} -> {generated_name}")
            return generated_name
        except Exception as e:
            logger.error(f"❌ 视频命名失败: {e}")
            return f"video_{datetime.now().strftime('%Y%m%d%H%M%S')}.mp4"
    
    def update_video_name_in_db(self, video_id: str, new_name: str) -> bool:
        """更新数据库中的视频名称"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 获取原文件路径
            cursor.execute("SELECT file_path FROM videos WHERE video_id = ?", (video_id,))
            row = cursor.fetchone()
            if not row:
                conn.close()
                return False
            
            old_path = row[0]
            import os
            dir_path = os.path.dirname(old_path)
            new_path = os.path.join(dir_path, new_name)
            
            # 重命名物理文件
            if os.path.exists(old_path):
                os.rename(old_path, new_path)
            
            # 更新数据库
            cursor.execute("""
                UPDATE videos 
                SET file_name = ?, file_path = ? 
                WHERE video_id = ?
            """, (new_name, new_path, video_id))
            
            conn.commit()
            conn.close()
            
            logger.info(f"✅ 视频文件重命名成功: {video_id}")
            return True
        except Exception as e:
            logger.error(f"❌ 视频文件重命名失败: {e}")
            return False

# 创建全局实例
face_service = FaceService()
