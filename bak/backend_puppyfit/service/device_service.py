"""
设备服务 - 同步版本
"""
import sqlite3
import logging
from datetime import datetime
from typing import Optional, List, Dict

logger = logging.getLogger(__name__)

class DeviceService:
    """设备服务类 - 同步版本"""
    
    def __init__(self):
        self.db_path = 'puppy.db'
    
    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def bind_device(self, device_id: str, user_id: str, device_name: str = None) -> bool:
        """绑定设备到用户"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # 检查设备是否存在
            cursor.execute("SELECT device_id FROM devices WHERE device_id = ?", (device_id,))
            if not cursor.fetchone():
                # 插入新设备
                cursor.execute("""
                    INSERT INTO devices (device_id, device_name, created_at)
                    VALUES (?, ?, ?)
                """, (device_id, device_name or f"设备_{device_id[-4:]}", datetime.now().isoformat()))
            
            # 检查是否已绑定
            cursor.execute("""
                SELECT id FROM device_bindings 
                WHERE device_id = ? AND user_id = ? AND bind_status = 'active'
            """, (device_id, user_id))
            
            if cursor.fetchone():
                conn.close()
                return True
            
            # 绑定设备
            cursor.execute("""
                INSERT INTO device_bindings 
                (device_id, user_id, bind_status, bind_time, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (device_id, user_id, 'active', datetime.now().isoformat(), datetime.now().isoformat()))
            
            conn.commit()
            conn.close()
            logger.info(f"设备绑定成功: {device_id} -> {user_id}")
            return True
        except Exception as e:
            logger.error(f"设备绑定失败: {e}")
            return False
    
    def update_heartbeat(self, device_id: str) -> bool:
        """更新设备心跳"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                UPDATE devices SET last_heartbeat = ?, status = 'online'
                WHERE device_id = ?
            """, (datetime.now().isoformat(), device_id))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"更新心跳失败: {e}")
            return False
    
    def get_device(self, device_id: str) -> Optional[Dict]:
        """获取设备信息"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,))
            row = cursor.fetchone()
            conn.close()
            return dict(row) if row else None
        except Exception as e:
            logger.error(f"获取设备失败: {e}")
            return None
    
    def get_user_devices(self, user_id: str) -> List[Dict]:
        """获取用户绑定的设备"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT d.* FROM devices d
                JOIN device_bindings b ON d.device_id = b.device_id
                WHERE b.user_id = ? AND b.bind_status = 'active'
                ORDER BY b.bind_time DESC
            """, (user_id,))
            
            rows = cursor.fetchall()
            conn.close()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取用户设备失败: {e}")
            return []

# 创建全局实例
device_service = DeviceService()
