"""
设备管理服务 - 多设备绑定、状态监控
修复字段持久化和500错误问题，统一使用 online_status
"""
import sqlite3
import logging
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import uuid

logger = logging.getLogger(__name__)

class DeviceManager:
    """设备管理服务"""
    
    def __init__(self):
        self._init_db()
        self.online_devices: Dict[str, dict] = {}  # 在线设备缓存
    
    def _init_db(self):
        """初始化数据库表"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 设备表 - 支持完整信息
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS devices (
                    device_id TEXT PRIMARY KEY,
                    device_name TEXT,
                    device_type TEXT DEFAULT 'puppy',
                    usrid TEXT,
                    firmware_version TEXT,
                    ip TEXT,
                    battery INTEGER DEFAULT 100,
                    status TEXT DEFAULT 'offline',
                    last_heartbeat TIMESTAMP,
                    created_at TIMESTAMP
                )
            """)
            
            # 设备绑定关系表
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
                    updated_at TIMESTAMP,
                    FOREIGN KEY (device_id) REFERENCES devices(device_id),
                    FOREIGN KEY (user_id) REFERENCES users(user_id),
                    UNIQUE(device_id, user_id, relation_type)
                )
            """)
            
            # 设备状态历史表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS device_status_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT,
                    status TEXT,
                    battery INTEGER,
                    ip TEXT,
                    firmware_version TEXT,
                    recorded_at TIMESTAMP
                )
            """)
            
            # 设备日志表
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
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_device_status_device ON device_status_history(device_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_device_logs_device ON device_logs(device_id)")
            
            conn.commit()
            conn.close()
            logger.info("✅ 设备管理表初始化成功")
        except Exception as e:
            logger.error(f"❌ 设备管理表初始化失败: {e}")
    
    def register_device(self, device_id: str, device_name: str = None, 
                       device_type: str = "puppy", firmware_version: str = None,
                       battery: int = 100, ip: str = None, status: str = "offline") -> bool:
        """注册新设备 - 修复字段持久化"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            if not device_name:
                device_name = f"小狗_{device_id[-4:]}"
            
            now = datetime.now().isoformat()
            
            # 检查设备是否已存在
            cursor.execute("SELECT device_id FROM devices WHERE device_id = ?", (device_id,))
            existing = cursor.fetchone()
            
            logger.info(f"注册设备数据: device_id={device_id}, device_name={device_name}, "
                       f"firmware={firmware_version}, battery={battery}, ip={ip}, status={status}")
            
            if existing:
                # 更新现有设备 - 确保所有字段都更新
                cursor.execute("""
                    UPDATE devices 
                    SET device_name = ?, device_type = ?, firmware_version = ?, 
                        battery = ?, ip = ?, status = ?, last_heartbeat = ?
                    WHERE device_id = ?
                """, (device_name, device_type, firmware_version, battery, ip, status, now, device_id))
                logger.info(f"🔄 设备已存在，更新信息: {device_id}")
            else:
                # 插入新设备 - 确保所有字段都插入
                cursor.execute("""
                    INSERT INTO devices 
                    (device_id, device_name, device_type, usrid, firmware_version, ip, battery, status, last_heartbeat, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    device_id, device_name, device_type, '', firmware_version, ip, battery, status, now, now
                ))
                logger.info(f"✅ 新设备注册: {device_id}")
            
            conn.commit()
            
            # 立即验证数据是否写入
            cursor.execute("SELECT firmware_version, ip, battery FROM devices WHERE device_id = ?", (device_id,))
            saved = cursor.fetchone()
            if saved:
                logger.info(f"✅ 数据验证成功: firmware={saved[0]}, ip={saved[1]}, battery={saved[2]}")
            else:
                logger.error(f"❌ 数据验证失败: 设备未找到")
            
            conn.close()
            return True
        except Exception as e:
            logger.error(f"❌ 设备注册失败: {e}")
            import traceback
            traceback.print_exc()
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
            
            now = datetime.now().isoformat()
            
            # 绑定设备
            cursor.execute("""
                INSERT INTO device_bindings 
                (device_id, user_id, relation_type, bind_status, bind_time, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                device_id, user_id, relation_type, 'active', now, now, now
            ))
            
            # 记录日志
            cursor.execute("""
                INSERT INTO device_logs (device_id, user_id, action, details, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (device_id, user_id, 'bind', f'绑定为{relation_type}', now))
            
            conn.commit()
            conn.close()
            logger.info(f"✅ 设备绑定成功: {device_id} -> {user_id} ({relation_type})")
            return True
            
        except Exception as e:
            logger.error(f"❌ 设备绑定失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def unbind_device(self, device_id: str, user_id: str) -> bool:
        """解绑设备"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            now = datetime.now().isoformat()
            
            cursor.execute("""
                UPDATE device_bindings 
                SET bind_status = 'inactive', unbind_time = ?, updated_at = ?
                WHERE device_id = ? AND user_id = ? AND bind_status = 'active'
            """, (now, now, device_id, user_id))
            
            affected = cursor.rowcount
            
            # 记录日志
            if affected > 0:
                cursor.execute("""
                    INSERT INTO device_logs (device_id, user_id, action, details, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (device_id, user_id, 'unbind', '解绑设备', now))
            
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
    
    def get_device_by_id(self, device_id: str) -> Optional[dict]:
        """获取设备详情 - 返回完整字段，包含online_status"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,))
            row = cursor.fetchone()
            
            if not row:
                conn.close()
                return None
            
            device = dict(row)
            
            # 计算在线状态（基于心跳）
            last_heartbeat = device.get('last_heartbeat')
            if last_heartbeat:
                try:
                    last_time = datetime.fromisoformat(last_heartbeat)
                    if (datetime.now() - last_time).total_seconds() < 300:  # 5分钟
                        device['online_status'] = 'online'
                    else:
                        device['online_status'] = 'offline'
                except:
                    device['online_status'] = 'offline'
            else:
                device['online_status'] = 'offline'
            
            # 获取设备绑定的用户数量
            cursor.execute("SELECT COUNT(*) FROM device_bindings WHERE device_id = ? AND bind_status = 'active'", (device_id,))
            device['bound_count'] = cursor.fetchone()[0]
            
            conn.close()
            
            # 记录返回的数据，用于调试
            logger.info(f"设备详情返回: device_id={device_id}, firmware={device.get('firmware_version')}, "
                       f"battery={device.get('battery')}, ip={device.get('ip')}, online_status={device.get('online_status')}")
            
            return device
        except Exception as e:
            logger.error(f"❌ 获取设备详情失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_user_devices(self, user_id: str, include_inactive: bool = False) -> List[dict]:
        """获取用户绑定的所有设备 - 统一使用 online_status"""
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
                
                # 计算真实的在线状态（基于心跳）
                last_heartbeat = device.get('last_heartbeat')
                if last_heartbeat:
                    try:
                        last_time = datetime.fromisoformat(last_heartbeat)
                        if (datetime.now() - last_time).total_seconds() < 300:  # 5分钟
                            device['online_status'] = 'online'
                        else:
                            device['online_status'] = 'offline'
                    except:
                        device['online_status'] = 'offline'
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
        """更新设备状态"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            now = datetime.now().isoformat()
            
            # 先检查设备是否存在
            cursor.execute("SELECT device_id FROM devices WHERE device_id = ?", (device_id,))
            if not cursor.fetchone():
                # 设备不存在，自动注册
                self.register_device(device_id, device_name=f"设备_{device_id[-4:]}")
            
            # 更新设备表
            cursor.execute("""
                UPDATE devices 
                SET status = ?, battery = ?, ip = ?, 
                    firmware_version = ?, last_heartbeat = ?
                WHERE device_id = ?
            """, (
                status.get('status', 'online'),
                status.get('battery'),
                status.get('ip'),
                status.get('firmware_version'),
                now,
                device_id
            ))
            
            # 记录状态历史
            cursor.execute("""
                INSERT INTO device_status_history 
                (device_id, status, battery, ip, firmware_version, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                device_id,
                status.get('status', 'online'),
                status.get('battery'),
                status.get('ip'),
                status.get('firmware_version'),
                now
            ))
            
            conn.commit()
            conn.close()
            
            # 更新缓存
            self.online_devices[device_id] = {
                "device_id": device_id,
                "status": status.get('status', 'online'),
                "last_seen": now,
                "battery": status.get('battery'),
                "ip": status.get('ip'),
                "firmware_version": status.get('firmware_version')
            }
            
            logger.info(f"📊 设备状态更新: {device_id} -> {status.get('status')}, 电量: {status.get('battery')}%")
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
            
            # 重新计算online_status
            for device in devices:
                last_heartbeat = device.get('last_heartbeat')
                if last_heartbeat:
                    try:
                        last_time = datetime.fromisoformat(last_heartbeat)
                        device['online_status'] = 'online' if (datetime.now() - last_time).total_seconds() < 300 else 'offline'
                    except:
                        device['online_status'] = 'offline'
                else:
                    device['online_status'] = 'offline'
            
            return devices
        except Exception as e:
            logger.error(f"❌ 获取在线设备失败: {e}")
            return []
    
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
            
            # 重新计算online_status
            for device in devices:
                last_heartbeat = device.get('last_heartbeat')
                if last_heartbeat:
                    try:
                        last_time = datetime.fromisoformat(last_heartbeat)
                        device['online_status'] = 'online' if (datetime.now() - last_time).total_seconds() < 300 else 'offline'
                    except:
                        device['online_status'] = 'offline'
                else:
                    device['online_status'] = 'offline'
            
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
            
            now = datetime.now().isoformat()
            
            # 解绑原主人
            cursor.execute("""
                UPDATE device_bindings 
                SET bind_status = 'inactive', unbind_time = ?, updated_at = ?
                WHERE device_id = ? AND user_id = ? AND relation_type = 'owner' AND bind_status = 'active'
            """, (now, now, device_id, from_user_id))
            
            # 绑定新主人
            cursor.execute("""
                INSERT INTO device_bindings 
                (device_id, user_id, relation_type, bind_status, bind_time, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                device_id, to_user_id, 'owner', 'active', now, now, now
            ))
            
            # 记录日志
            cursor.execute("""
                INSERT INTO device_logs (device_id, user_id, action, details, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                device_id, from_user_id, 'transfer', f'转移所有权给 {to_user_id}', now
            ))
            
            conn.commit()
            conn.close()
            logger.info(f"✅ 设备所有权转移: {device_id} -> {to_user_id}")
            return True
        except Exception as e:
            logger.error(f"❌ 设备所有权转移失败: {e}")
            return False
    
    def share_device(self, device_id: str, owner_id: str, share_with_id: str, 
                    share_type: str = "temporary", expire_hours: int = 24, 
                    permissions: list = None) -> bool:
        """分享设备给其他用户"""
        try:
            if not permissions:
                permissions = ["view", "control"]
            
            expire_time = None
            if share_type == "temporary":
                expire_time = (datetime.now() + timedelta(hours=expire_hours)).isoformat()
            
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            now = datetime.now().isoformat()
            
            # 绑定设备为分享关系
            cursor.execute("""
                INSERT INTO device_bindings 
                (device_id, user_id, relation_type, bind_status, bind_time, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (device_id, share_with_id, 'shared', 'active', now, now, now))
            
            conn.commit()
            conn.close()
            logger.info(f"✅ 设备分享成功: {device_id} -> {share_with_id}")
            return True
        except Exception as e:
            logger.error(f"❌ 设备分享失败: {e}")
            return False

# 创建全局实例
device_manager = DeviceManager()

# 便捷函数
def get_device_manager():
    """获取设备管理器实例"""
    return device_manager
