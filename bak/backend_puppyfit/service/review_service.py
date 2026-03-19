"""
成绩审核服务 - 同步版本
"""
import sqlite3
import logging
import json
from datetime import datetime
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)

class ReviewService:
    """成绩审核服务类 - 同步版本"""
    
    def __init__(self, db_path='puppy.db'):
        self.db_path = db_path
    
    def _get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def modify_score(self, record_id: int, new_score: int, teacher_id: str, 
                    teacher_name: str, reason: str = "") -> Dict[str, Any]:
        """修改成绩"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # 获取原记录
            cursor.execute("SELECT * FROM workout_records WHERE id = ?", (record_id,))
            record = cursor.fetchone()
            if not record:
                conn.close()
                return {"success": False, "error": "记录不存在"}
            
            old_score = record['final_count'] if 'final_count' in record.keys() else 0
            
            # 更新成绩
            cursor.execute("""
                UPDATE workout_records SET final_count = ? WHERE id = ?
            """, (new_score, record_id))
            
            conn.commit()
            conn.close()
            
            # 记录审计日志
            self._log_audit(teacher_id, teacher_name, record_id, old_score, new_score, reason)
            
            return {"success": True, "old_score": old_score, "new_score": new_score}
        except Exception as e:
            logger.error(f"修改成绩失败: {e}")
            return {"success": False, "error": str(e)}
    
    def _log_audit(self, teacher_id: str, teacher_name: str, record_id: int,
                  old_score: int, new_score: int, reason: str):
        """记录审计日志"""
        try:
            conn = sqlite3.connect('audit_logs.db')
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO audit_logs 
                (operator_id, operator_name, action_type, target_type, target_id, 
                 old_value, new_value, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                teacher_id, teacher_name, 'modify_score', 'workout_record', str(record_id),
                json.dumps({"final_count": old_score}), json.dumps({"final_count": new_score}),
                reason, datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"记录审计日志失败: {e}")
    
    def get_modify_history(self, record_id: int) -> List[Dict]:
        """获取修改历史"""
        try:
            conn = sqlite3.connect('audit_logs.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM audit_logs 
                WHERE target_type = 'workout_record' AND target_id = ?
                ORDER BY created_at DESC
            """, (str(record_id),))
            
            rows = cursor.fetchall()
            conn.close()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取修改历史失败: {e}")
            return []
    
    def get_pending_reviews(self, class_name: Optional[str] = None) -> List[Dict]:
        """获取待审核记录"""
        try:
            conn = sqlite3.connect('workout_records.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = "SELECT * FROM workout_records WHERE status = 'pending' OR status = 'manual'"
            params = []
            
            if class_name:
                query += " AND class_name = ?"
                params.append(class_name)
            
            query += " ORDER BY created_at DESC"
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取待审核记录失败: {e}")
            return []

# 创建全局实例
review_service = ReviewService()
