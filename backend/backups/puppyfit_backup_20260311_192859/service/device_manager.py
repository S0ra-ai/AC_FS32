"""
设备管理服务 - 多设备绑定、状态监控
适配现有数据库表结构
"""
import sqlite3
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import json

logger = logging.getLogger(__name__)

class DeviceManager:
    """设备管理服务"""
    
    def __init__(self):
        self._init_db()
        self.online_devices: Dict[str, dict] = {}  # 在线设备缓存
    
    def _init_db(self):
        """初始化数据库 - 检查现有表结构"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 检查 devices 表是否存在，如果不存在则创建（使用旧结构）
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS devices (
                    device_id VARCHAR NOT NULL,
                    device_name VARCHAR NOT NULL,
                    usrid VARCHAR NOT NULL,
                    firmware_version VARCHAR,
                    ip VARCHAR,
                    battery INTEGER,
                    status VARCHAR,
                    last_heartbeat DATETIME,
                    created_at DATETIME,
                    PRIMARY KEY (device_id)
                )
            """)
            
            # 检查 device_bindings 表是否存在
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS device_bindings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT,
                    user_id TEXT,
                    relation_type TEXT DEFAULT 'owner',
                    bind_status TEXT DEFAULT 'active',
                    bind_time TIMESTAMP,
                    unbind_time TIMESTAMP,
                    created_at TIMESTAMP,
                    updated_at TIMESTAMP
                )
            """)
            
            # 检查 device_logs 表是否存在
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS device_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT,
                    user_id TEXT,
                    action TEXT,
                    details TEXT,
                    ip_address TEXT,
                    created_at TIMESTAMP
                )
            """)
            
            # 创建索引
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_device_bindings_device ON device_bindings(device_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_device_bindings_user ON device_bindings(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_device_logs_device ON device_logs(device_id)")
            
            conn.commit()
            conn.close()
            logger.info("✅ 设备管理表检查完成")
        except Exception as e:
            logger.error(f"❌ 设备管理表初始化失败: {e}")
    
    def register_device(self, device_id: str, device_name: str = None, 
                       device_type: str = "puppy", firmware: str = None) -> bool:
        """注册新设备 - 适配旧表结构"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            if not device_name:
                device_name = f"小狗_{device_id[-4:]}"
            
            # 检查设备是否已存在
            cursor.execute("SELECT device_id FROM devices WHERE device_id = ?", (device_id,))
            existing = cursor.fetchone()
            
            if existing:
                # 更新现有设备
                cursor.execute("""
                    UPDATE devices 
                    SET device_name = ?, firmware_version = ?, last_heartbeat = ?
                    WHERE device_id = ?
                """, (device_name, firmware, datetime.now().isoformat(), device_id))
                logger.info(f"🔄 设备已存在，更新信息: {device_id}")
            else:
                # 插入新设备（使用旧表结构）
                cursor.execute("""
                    INSERT INTO devices 
                    (device_id, device_name, usrid, firmware_version, status, created_at, last_heartbeat)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    device_id, 
                    device_name, 
                    '',  # usrid 默认为空
                    firmware, 
                    'offline', 
                    datetime.now().isoformat(),
                    datetime.now().isoformat()
                ))
                logger.info(f"✅ 新设备注册: {device_id}")
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"❌ 设备注册失败: {e}")
            return False
    
    def bind_device(self, device_id: str, user_id: str, relation_type: str = "owner") -> bool:
        """绑定设备到用户"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 检查设备是否存在
            cursor.execute("SELECT device_id FROM devices WHERE device_id = ?", (device_id,))
            if not cursor.fetchone():
                # 设备不存在，自动注册
                self.register_device(device_id)
            
            # 检查是否已绑定
            cursor.execute("""
                SELECT id FROM device_bindings 
                WHERE device_id = ? AND user_id = ? AND relation_type = ? AND bind_status = 'active'
            """, (device_id, user_id, relation_type))
            
            if cursor.fetchone():
                conn.close()
                logger.info(f"ℹ️ 设备已绑定: {device_id} -> {user_id}")
                return True
            
            # 先解绑其他相同关系的绑定（可选）
            if relation_type == "owner":
                cursor.execute("""
                    UPDATE device_bindings 
                    SET bind_status = 'inactive', unbind_time = ?, updated_at = ?
                    WHERE device_id = ? AND relation_type = 'owner' AND bind_status = 'active'
                """, (datetime.now().isoformat(), datetime.now().isoformat(), device_id))
            
            # 绑定设备
            cursor.execute("""
                INSERT INTO device_bindings 
                (device_id, user_id, relation_type, bind_status, bind_time, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                device_id, 
                user_id, 
                relation_type, 
                'active', 
                datetime.now().isoformat(), 
                datetime.now().isoformat(), 
                datetime.now().isoformat()
            ))
            
            # 记录日志
            cursor.execute("""
                INSERT INTO device_logs (device_id, user_id, action, details, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                device_id, 
                user_id, 
                'bind', 
                f'绑定为{relation_type}', 
                datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            logger.info(f"✅ 设备绑定成功: {device_id} -> {user_id} ({relation_type})")
            return True
        except Exception as e:
            logger.error(f"❌ 设备绑定失败: {e}")
            return False
    
    def unbind_device(self, device_id: str, user_id: str) -> bool:
        """解绑设备"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            cursor.execute("""
                UPDATE device_bindings 
                SET bind_status = 'inactive', unbind_time = ?, updated_at = ?
                WHERE device_id = ? AND user_id = ? AND bind_status = 'active'
            """, (datetime.now().isoformat(), datetime.now().isoformat(), device_id, user_id))
            
            affected = cursor.rowcount
            
            # 记录日志
            if affected > 0:
                cursor.execute("""
                    INSERT INTO device_logs (device_id, user_id, action, details, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (device_id, user_id, 'unbind', '解绑设备', datetime.now().isoformat()))
            
            conn.commit()
            conn.close()
            
            if affected > 0:
                logger.info(f"✅ 设备解绑成功: {device_id} -> {user_id}")
                return True
            else:
                logger.warning(f"⚠️ 未找到绑定关系: {device_id} -> {user_id}")
                return False
        except Exception as e:
            logger.error(f"❌ 设备解绑失败: {e}")
            return False
    
    def get_user_devices(self, user_id: str, include_inactive: bool = False) -> List[dict]:
        """获取用户绑定的所有设备"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = """
                SELECT d.*, b.relation_type, b.bind_time, b.bind_status
                FROM devices d
                JOIN device_bindings b ON d.device_id = b.device_id
                WHERE b.user_id = ?
            """
            if not include_inactive:
                query += " AND b.bind_status = 'active'"
            
            query += " ORDER BY b.bind_time DESC"
            
            cursor.execute(query, (user_id,))
            rows = cursor.fetchall()
            
            devices = []
            for row in rows:
                device = dict(row)
                # 计算在线状态（5分钟内有心跳为在线）
                last_heartbeat = device.get('last_heartbeat')
                if last_heartbeat:
                    try:
                        last_time = datetime.fromisoformat(last_heartbeat)
                        if datetime.now() - last_time < timedelta(minutes=5):
                            device['online_status'] = 'online'
                        else:
                            device['online_status'] = 'offline'
                    except:
                        device['online_status'] = 'unknown'
                else:
                    device['online_status'] = 'offline'
                
                devices.append(device)
            
            conn.close()
            return devices
        except Exception as e:
            logger.error(f"❌ 获取用户设备失败: {e}")
            return []
    
    def get_device_users(self, device_id: str) -> List[dict]:
        """获取设备绑定的所有用户"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT u.user_id, u.real_name, u.username, u.role,
                       b.relation_type, b.bind_time
                FROM device_bindings b
                JOIN users u ON b.user_id = u.user_id
                WHERE b.device_id = ? AND b.bind_status = 'active'
                ORDER BY 
                    CASE b.relation_type 
                        WHEN 'owner' THEN 1
                        WHEN 'parent' THEN 2
                        WHEN 'teacher' THEN 3
                        ELSE 4
                    END
            """, (device_id,))
            
            rows = cursor.fetchall()
            users = [dict(row) for row in rows]
            conn.close()
            return users
        except Exception as e:
            logger.error(f"❌ 获取设备用户失败: {e}")
            return []
    
    def update_device_status(self, device_id: str, status: dict) -> bool:
        """更新设备状态 - 适配旧表结构"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 先检查设备是否存在
            cursor.execute("SELECT device_id FROM devices WHERE device_id = ?", (device_id,))
            if not cursor.fetchone():
                # 设备不存在，自动注册
                self.register_device(device_id, device_name=status.get('device_name'))
            
            # 更新设备表（使用旧字段名）
            cursor.execute("""
                UPDATE devices 
                SET ip = ?, battery = ?, firmware_version = ?, 
                    last_heartbeat = ?, status = ?
                WHERE device_id = ?
            """, (
                status.get('ip'),
                status.get('battery'),
                status.get('firmware'),
                datetime.now().isoformat(),
                status.get('status', 'online'),
                device_id
            ))
            
            conn.commit()
            conn.close()
            
            # 更新缓存
            self.online_devices[device_id] = {
                "device_id": device_id,
                "status": status.get('status', 'online'),
                "last_seen": datetime.now().isoformat(),
                "battery": status.get('battery'),
                "ip": status.get('ip')
            }
            
            return True
        except Exception as e:
            logger.error(f"❌ 更新设备状态失败: {e}")
            return False
    
    def get_online_devices(self) -> List[dict]:
        """获取所有在线设备"""
        try:
            # 从数据库查询最近5分钟有更新的设备
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            five_minutes_ago = (datetime.now() - timedelta(minutes=5)).isoformat()
            
            cursor.execute("""
                SELECT * FROM devices 
                WHERE last_heartbeat > ? AND status = 'online'
                ORDER BY last_heartbeat DESC
            """, (five_minutes_ago,))
            
            rows = cursor.fetchall()
            devices = [dict(row) for row in rows]
            conn.close()
            
            return devices
        except Exception as e:
            logger.error(f"❌ 获取在线设备失败: {e}")
            return []
    
    def get_device_by_id(self, device_id: str) -> Optional[dict]:
        """获取设备详情"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,))
            row = cursor.fetchone()
            conn.close()
            
            return dict(row) if row else None
        except Exception as e:
            logger.error(f"❌ 获取设备详情失败: {e}")
            return None
    
    def get_all_devices(self, limit: int = 100) -> List[dict]:
        """获取所有设备列表"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM devices 
                ORDER BY last_heartbeat DESC 
                LIMIT ?
            """, (limit,))
            
            rows = cursor.fetchall()
            devices = [dict(row) for row in rows]
            conn.close()
            return devices
        except Exception as e:
            logger.error(f"❌ 获取设备列表失败: {e}")
            return []
    
    def get_device_logs(self, device_id: str, limit: int = 100) -> List[dict]:
        """获取设备操作日志"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM device_logs 
                WHERE device_id = ? 
                ORDER BY created_at DESC 
                LIMIT ?
            """, (device_id, limit))
            
            rows = cursor.fetchall()
            logs = [dict(row) for row in rows]
            conn.close()
            return logs
        except Exception as e:
            logger.error(f"❌ 获取设备日志失败: {e}")
            return []
    
    def transfer_ownership(self, device_id: str, from_user_id: str, to_user_id: str) -> bool:
        """转移设备所有权"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 解绑原主人
            cursor.execute("""
                UPDATE device_bindings 
                SET bind_status = 'inactive', unbind_time = ?, updated_at = ?
                WHERE device_id = ? AND user_id = ? AND relation_type = 'owner' AND bind_status = 'active'
            """, (datetime.now().isoformat(), datetime.now().isoformat(), device_id, from_user_id))
            
            # 绑定新主人
            cursor.execute("""
                INSERT INTO device_bindings 
                (device_id, user_id, relation_type, bind_status, bind_time, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                device_id, 
                to_user_id, 
                'owner', 
                'active', 
                datetime.now().isoformat(), 
                datetime.now().isoformat(), 
                datetime.now().isoformat()
            ))
            
            # 记录日志
            cursor.execute("""
                INSERT INTO device_logs (device_id, user_id, action, details, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                device_id, 
                from_user_id, 
                'transfer', 
                f'转移所有权给 {to_user_id}', 
                datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            logger.info(f"✅ 设备所有权转移: {device_id} -> {to_user_id}")
            return True
        except Exception as e:
            logger.error(f"❌ 设备所有权转移失败: {e}")
            return False

# 创建全局实例
device_manager = DeviceManager()
