"""
目标追踪服务 - 接收终端位姿数据，管理轨迹
"""
import sqlite3
import logging
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import math

logger = logging.getLogger(__name__)

class TrackingService:
    """目标追踪服务"""
    
    def __init__(self):
        self._init_db()
        self.current_positions: Dict[str, dict] = {}  # 设备当前位姿缓存
    
    def _init_db(self):
        """初始化数据库表"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 目标追踪数据表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tracking_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT,
                    task_id TEXT,
                    timestamp TIMESTAMP,
                    position_x REAL,
                    position_y REAL,
                    position_z REAL,
                    roll REAL,
                    pitch REAL,
                    yaw REAL,
                    velocity REAL,
                    status TEXT,
                    created_at TIMESTAMP
                )
            """)
            
            # 轨迹记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tracking_trajectory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT,
                    task_id TEXT,
                    start_time TIMESTAMP,
                    end_time TIMESTAMP,
                    duration INTEGER,
                    distance REAL,
                    avg_velocity REAL,
                    max_velocity REAL,
                    path_points TEXT,
                    created_at TIMESTAMP
                )
            """)
            
            # 创建索引
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tracking_device ON tracking_data(device_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tracking_task ON tracking_data(task_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tracking_time ON tracking_data(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_trajectory_device ON tracking_trajectory(device_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_trajectory_task ON tracking_trajectory(task_id)")
            
            conn.commit()
            conn.close()
            logger.info("✅ 目标追踪表初始化成功")
        except Exception as e:
            logger.error(f"❌ 目标追踪表初始化失败: {e}")
    
    def save_pose(self, device_id: str, task_id: str, data: dict) -> bool:
        """保存位姿数据"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            timestamp = data.get('timestamp', datetime.now().isoformat())
            position = data.get('position', {})
            orientation = data.get('orientation', {})
            
            cursor.execute("""
                INSERT INTO tracking_data 
                (device_id, task_id, timestamp, position_x, position_y, position_z,
                 roll, pitch, yaw, velocity, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                device_id,
                task_id,
                timestamp,
                position.get('x', 0),
                position.get('y', 0),
                position.get('z', 0),
                orientation.get('roll', 0),
                orientation.get('pitch', 0),
                orientation.get('yaw', 0),
                data.get('velocity', 0),
                data.get('status', 'tracking'),
                datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            
            # 更新缓存
            self.current_positions[device_id] = {
                "device_id": device_id,
                "task_id": task_id,
                "timestamp": timestamp,
                "position": position,
                "orientation": orientation,
                "velocity": data.get('velocity', 0),
                "status": data.get('status', 'tracking')
            }
            
            return True
        except Exception as e:
            logger.error(f"❌ 保存位姿数据失败: {e}")
            return False
    
    def get_current_position(self, device_id: str) -> Optional[dict]:
        """获取设备当前位置"""
        # 先从缓存获取
        if device_id in self.current_positions:
            pos = self.current_positions[device_id]
            # 检查是否过期（10秒内）
            try:
                last_time = datetime.fromisoformat(pos['timestamp'])
                if datetime.now() - last_time < timedelta(seconds=10):
                    return pos
            except:
                pass
        
        # 从数据库获取最新数据
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM tracking_data 
                WHERE device_id = ? 
                ORDER BY timestamp DESC 
                LIMIT 1
            """, (device_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                data = dict(row)
                return {
                    "device_id": data['device_id'],
                    "task_id": data['task_id'],
                    "timestamp": data['timestamp'],
                    "position": {
                        "x": data['position_x'],
                        "y": data['position_y'],
                        "z": data['position_z']
                    },
                    "orientation": {
                        "roll": data['roll'],
                        "pitch": data['pitch'],
                        "yaw": data['yaw']
                    },
                    "velocity": data['velocity'],
                    "status": data['status']
                }
            return None
        except Exception as e:
            logger.error(f"❌ 获取当前位置失败: {e}")
            return None
    
    def get_trajectory(self, device_id: str = None, task_id: str = None,
                      start_time: str = None, end_time: str = None,
                      limit: int = 1000) -> List[dict]:
        """获取轨迹数据"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = "SELECT * FROM tracking_data WHERE 1=1"
            params = []
            
            if device_id:
                query += " AND device_id = ?"
                params.append(device_id)
            if task_id:
                query += " AND task_id = ?"
                params.append(task_id)
            if start_time:
                query += " AND timestamp >= ?"
                params.append(start_time)
            if end_time:
                query += " AND timestamp <= ?"
                params.append(end_time)
            
            query += " ORDER BY timestamp ASC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            trajectory = []
            for row in rows:
                data = dict(row)
                trajectory.append({
                    "timestamp": data['timestamp'],
                    "position": {
                        "x": data['position_x'],
                        "y": data['position_y'],
                        "z": data['position_z']
                    },
                    "orientation": {
                        "roll": data['roll'],
                        "pitch": data['pitch'],
                        "yaw": data['yaw']
                    },
                    "velocity": data['velocity'],
                    "status": data['status']
                })
            
            conn.close()
            return trajectory
        except Exception as e:
            logger.error(f"❌ 获取轨迹失败: {e}")
            return []
    
    def calculate_distance(self, points: List[dict]) -> float:
        """计算轨迹总距离"""
        if len(points) < 2:
            return 0
        
        total = 0
        for i in range(1, len(points)):
            p1 = points[i-1]['position']
            p2 = points[i]['position']
            dist = math.sqrt(
                (p2['x'] - p1['x'])**2 +
                (p2['y'] - p1['y'])**2 +
                (p2['z'] - p1['z'])**2
            )
            total += dist
        return total
    
    def save_trajectory(self, device_id: str, task_id: str) -> bool:
        """保存完整轨迹（任务结束时调用）"""
        try:
            # 获取该任务的所有轨迹点
            points = self.get_trajectory(device_id=device_id, task_id=task_id)
            if len(points) < 2:
                return False
            
            # 计算统计信息
            start_time = points[0]['timestamp']
            end_time = points[-1]['timestamp']
            
            # 计算时长（秒）
            try:
                start = datetime.fromisoformat(start_time)
                end = datetime.fromisoformat(end_time)
                duration = int((end - start).total_seconds())
            except:
                duration = 0
            
            # 计算总距离
            distance = self.calculate_distance(points)
            
            # 计算平均速度和最大速度
            velocities = [p['velocity'] for p in points if p['velocity'] > 0]
            avg_velocity = sum(velocities) / len(velocities) if velocities else 0
            max_velocity = max(velocities) if velocities else 0
            
            # 保存轨迹点（JSON格式）
            path_points = json.dumps(points)
            
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO tracking_trajectory 
                (device_id, task_id, start_time, end_time, duration, distance,
                 avg_velocity, max_velocity, path_points, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                device_id, task_id, start_time, end_time, duration, distance,
                avg_velocity, max_velocity, path_points, datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            
            logger.info(f"✅ 轨迹保存成功: {device_id} - {task_id}, 距离: {distance:.2f}m")
            return True
        except Exception as e:
            logger.error(f"❌ 保存轨迹失败: {e}")
            return False
    
    def get_trajectory_summary(self, device_id: str = None, task_id: str = None,
                              days: int = 7) -> List[dict]:
        """获取轨迹统计摘要"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = "SELECT * FROM tracking_trajectory WHERE 1=1"
            params = []
            
            if device_id:
                query += " AND device_id = ?"
                params.append(device_id)
            if task_id:
                query += " AND task_id = ?"
                params.append(task_id)
            if days:
                cutoff = (datetime.now() - timedelta(days=days)).isoformat()
                query += " AND created_at >= ?"
                params.append(cutoff)
            
            query += " ORDER BY created_at DESC"
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            summaries = [dict(row) for row in rows]
            conn.close()
            return summaries
        except Exception as e:
            logger.error(f"❌ 获取轨迹摘要失败: {e}")
            return []

# 创建全局实例
tracking_service = TrackingService()
