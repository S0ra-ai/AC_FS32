"""
审计日志模块 - 记录所有管理员操作
适配实际表结构
"""
import sqlite3
import logging
import json
from datetime import datetime
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class AuditLogger:
    """审计日志记录器 - 适配实际表结构"""

    def __init__(self, db_path='audit_logs.db'):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """检查数据库连接，不修改表结构"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.close()
            logger.info("审计日志数据库连接成功")
        except Exception as e:
            logger.error(f"审计日志数据库连接失败: {e}")

    def log(self,
            operator_name: str,
            action_type: str,
            target_type: str,
            target_id: str = None,
            reason: str = None,
            operator_id: str = None,
            operator_role: str = None,
            old_value: dict = None,
            new_value: dict = None,
            ip_address: str = None,
            user_agent: str = None):
        """记录审计日志 - 适配实际表结构"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 将字典转为JSON字符串
            old_value_str = json.dumps(old_value, ensure_ascii=False) if old_value else None
            new_value_str = json.dumps(new_value, ensure_ascii=False) if new_value else None
            
            cursor.execute("""
                INSERT INTO audit_logs
                (operator_name, operator_id, operator_role, action_type,
                 target_type, target_id, old_value, new_value, reason,
                 ip_address, user_agent, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                operator_name,
                operator_id,
                operator_role,
                action_type,
                target_type,
                target_id,
                old_value_str,
                new_value_str,
                reason,
                ip_address,
                user_agent,
                datetime.now().isoformat()
            ))
            conn.commit()
            conn.close()
            logger.info(f"审计日志记录成功: {action_type} - {target_type}")
        except Exception as e:
            logger.error(f"审计日志记录失败: {e}")
            import traceback
            traceback.print_exc()

    def log_admin_action(self,
                        admin_name: str,
                        action: str,
                        target: str,
                        target_id: str = None,
                        details: str = None,
                        old_value: dict = None,
                        new_value: dict = None):
        """记录管理员操作（简化版）"""
        self.log(
            operator_name=admin_name,
            action_type=action,
            target_type=target,
            target_id=target_id,
            reason=details,
            old_value=old_value,
            new_value=new_value,
            operator_role="admin"
        )

    def log_modify_score(self,
                        teacher_name: str,
                        teacher_id: str,
                        record_id: str,
                        old_count: int,
                        new_count: int,
                        reason: str,
                        ip_address: str = None,
                        user_agent: str = None):
        """专门记录修改成绩的操作"""
        self.log(
            operator_name=teacher_name,
            operator_id=teacher_id,
            operator_role="teacher",
            action_type="modify_score",
            target_type="workout_record",
            target_id=record_id,
            old_value={"final_count": old_count},
            new_value={"final_count": new_count},
            reason=reason,
            ip_address=ip_address,
            user_agent=user_agent
        )

# 创建全局实例
audit_logger = AuditLogger()

# 便捷函数
def log_admin_action(admin_name: str, action: str, target: str, target_id: str = None, details: str = None):
    """记录管理员操作的便捷函数"""
    audit_logger.log_admin_action(admin_name, action, target, target_id, details)

def log_modify_score(teacher_name: str, teacher_id: str, record_id: str, old_count: int, new_count: int, reason: str, ip_address: str = None, user_agent: str = None):
    """记录修改成绩的操作"""
    audit_logger.log_modify_score(teacher_name, teacher_id, record_id, old_count, new_count, reason, ip_address, user_agent)
