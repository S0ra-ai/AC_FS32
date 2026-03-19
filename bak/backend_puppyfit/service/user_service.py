"""
用户服务 - 管理用户信息（完全同步版本）
彻底移除所有异步操作，解决数据库循环崩溃问题
"""
import sqlite3
import hashlib
import logging
from typing import Optional, List, Dict
from datetime import datetime

logger = logging.getLogger(__name__)

class UserService:
    """用户服务类 - 完全同步版本"""
    
    def __init__(self, db_path='puppy.db'):
        self.db_path = db_path
    
    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def get_user(self, user_id: str) -> Optional[Dict]:
        """获取用户信息"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            conn.close()
            return dict(row) if row else None
        except Exception as e:
            logger.error(f"获取用户失败: {e}")
            return None
    
    def get_user_by_username(self, username: str) -> Optional[Dict]:
        """通过用户名获取用户"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
            row = cursor.fetchone()
            conn.close()
            return dict(row) if row else None
        except Exception as e:
            logger.error(f"获取用户失败: {e}")
            return None
    
    def authenticate(self, username: str, password: str) -> Optional[Dict]:
        """用户认证 - 使用SHA256哈希"""
        try:
            user = self.get_user_by_username(username)
            if not user:
                logger.warning(f"用户不存在: {username}")
                return None
            
            # 计算密码哈希
            password_hash = hashlib.sha256(password.encode()).hexdigest()
            
            # 调试信息
            logger.debug(f"认证 - 用户名: {username}")
            logger.debug(f"数据库哈希: {user.get('password_hash')}")
            logger.debug(f"计算哈希: {password_hash}")
            
            if user.get('password_hash') == password_hash:
                return user
            
            logger.warning(f"密码错误: {username}")
            return None
        except Exception as e:
            logger.error(f"认证失败: {e}")
            return None
    
    def create_user(self, user_id: str, username: str, password: str,
                   role: str, real_name: str = "", class_name: str = "",
                   parent_name: str = "", parent_phone: str = "") -> Optional[Dict]:
        """创建新用户"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            password_hash = hashlib.sha256(password.encode()).hexdigest()
            now = datetime.now().isoformat()
            
            # 检查表结构，动态插入字段
            cursor.execute("PRAGMA table_info(users)")
            columns = [col[1] for col in cursor.fetchall()]
            
            # 基础字段
            base_fields = ['user_id', 'username', 'password_hash', 'role', 'real_name', 'class_name', 'created_at']
            base_values = [user_id, username, password_hash, role, real_name, class_name, now]
            
            # 额外字段
            extra_fields = []
            extra_values = []
            
            if 'parent_name' in columns and parent_name:
                extra_fields.append('parent_name')
                extra_values.append(parent_name)
            
            if 'parent_phone' in columns and parent_phone:
                extra_fields.append('parent_phone')
                extra_values.append(parent_phone)
            
            if 'status' in columns:
                extra_fields.append('status')
                extra_values.append('active')
            
            # 构建SQL
            all_fields = base_fields + extra_fields
            placeholders = ','.join(['?' for _ in all_fields])
            field_names = ','.join(all_fields)
            
            cursor.execute(f"""
                INSERT INTO users ({field_names})
                VALUES ({placeholders})
            """, base_values + extra_values)
            
            conn.commit()
            conn.close()
            logger.info(f"创建新用户: {username}, role={role}")
            return self.get_user(user_id)
        except Exception as e:
            logger.error(f"创建用户失败: {e}")
            return None
    
    def get_students(self, class_name: Optional[str] = None) -> List[Dict]:
        """获取所有学生"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            query = "SELECT * FROM users WHERE role='student'"
            params = []
            if class_name:
                query += " AND class_name = ?"
                params.append(class_name)
            
            query += " ORDER BY real_name"
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取学生列表失败: {e}")
            return []
    
    def get_teachers(self) -> List[Dict]:
        """获取所有教师"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM users WHERE role='teacher' ORDER BY real_name")
            rows = cursor.fetchall()
            conn.close()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取教师列表失败: {e}")
            return []
    
    def update_user_info(self, user_id: str, **kwargs) -> Optional[Dict]:
        """更新用户信息"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # 获取现有字段
            cursor.execute("PRAGMA table_info(users)")
            columns = [col[1] for col in cursor.fetchall()]
            
            # 构建更新语句
            fields = []
            values = []
            for key, value in kwargs.items():
                if key in columns and value is not None:
                    fields.append(f"{key} = ?")
                    values.append(value)
            
            if not fields:
                conn.close()
                return self.get_user(user_id)
            
            values.append(user_id)
            cursor.execute(f"""
                UPDATE users SET {', '.join(fields)} WHERE user_id = ?
            """, values)
            
            conn.commit()
            conn.close()
            logger.info(f"更新用户信息: {user_id}")
            return self.get_user(user_id)
        except Exception as e:
            logger.error(f"更新用户失败: {e}")
            return None
    
    def update_last_active(self, user_id: str) -> bool:
        """更新最后活动时间"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                UPDATE users SET last_active = ? WHERE user_id = ?
            """, (datetime.now().isoformat(), user_id))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"更新最后活动时间失败: {e}")
            return False
    
    def toggle_ban(self, user_id: str) -> Optional[str]:
        """切换用户封禁状态"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # 获取当前状态
            cursor.execute("SELECT status FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            if not row:
                conn.close()
                return None
            
            current_status = row[0] or 'active'
            new_status = 'banned' if current_status == 'active' else 'active'
            
            cursor.execute("UPDATE users SET status = ? WHERE user_id = ?", (new_status, user_id))
            conn.commit()
            conn.close()
            
            return new_status
        except Exception as e:
            logger.error(f"切换封禁状态失败: {e}")
            return None
    
    def get_users_by_class(self, class_name: str) -> List[Dict]:
        """获取班级所有用户"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM users WHERE class_name = ? ORDER BY real_name
            """, (class_name,))
            
            rows = cursor.fetchall()
            conn.close()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取班级用户失败: {e}")
            return []
    
    def search_users(self, keyword: str, role: Optional[str] = None) -> List[Dict]:
        """搜索用户"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            query = """
                SELECT * FROM users 
                WHERE (username LIKE ? OR real_name LIKE ? OR user_id LIKE ?)
            """
            params = [f'%{keyword}%', f'%{keyword}%', f'%{keyword}%']
            
            if role:
                query += " AND role = ?"
                params.append(role)
            
            query += " ORDER BY real_name LIMIT 50"
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"搜索用户失败: {e}")
            return []
    
    def get_user_count(self, role: Optional[str] = None) -> int:
        """获取用户数量"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            if role:
                cursor.execute("SELECT COUNT(*) FROM users WHERE role = ?", (role,))
            else:
                cursor.execute("SELECT COUNT(*) FROM users")
            
            count = cursor.fetchone()[0]
            conn.close()
            return count
        except Exception as e:
            logger.error(f"获取用户数量失败: {e}")
            return 0
    
    def get_active_users_count(self, days: int = 7) -> int:
        """获取最近活跃用户数"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cutoff = (datetime.now() - timedelta(days=days)).isoformat()
            cursor.execute("""
                SELECT COUNT(DISTINCT user_id) FROM users 
                WHERE last_active > ?
            """, (cutoff,))
            
            count = cursor.fetchone()[0]
            conn.close()
            return count
        except Exception as e:
            logger.error(f"获取活跃用户数失败: {e}")
            return 0
    
    def delete_user(self, user_id: str) -> bool:
        """删除用户（物理删除，谨慎使用）"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
            affected = cursor.rowcount
            conn.commit()
            conn.close()
            
            if affected > 0:
                logger.info(f"删除用户: {user_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"删除用户失败: {e}")
            return False

# 创建全局实例
user_service = UserService()

# 便捷函数
def get_user_service():
    """获取用户服务实例"""
    return user_service
