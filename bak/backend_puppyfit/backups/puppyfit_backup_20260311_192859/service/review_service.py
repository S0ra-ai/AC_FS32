"""
成绩审核服务 - 教师修改成绩、保留原始数据、记录修改日志
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime
import logging
from typing import Optional, Dict, Any, List
import json
import sqlite3

from database_models import db_manager
from log_manager.audit_logger import audit_logger

logger = logging.getLogger(__name__)

class ReviewService:
    """成绩审核服务类"""
    
    def __init__(self, db: AsyncSession = None):
        self.db = db
    
    def _get_db_connection(self):
        """获取数据库连接"""
        return sqlite3.connect('workout_records.db')
    
    async def modify_score(
        self, 
        record_id: int, 
        new_count: int, 
        teacher_id: str, 
        teacher_name: str = "",
        reason: str = "",
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        修改学生成绩
        - 保留原始数据
        - 记录修改日志
        - 更新成绩
        - 写入审计日志
        """
        try:
            # 1. 直接从数据库查询原始成绩记录
            conn = self._get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, user_id, final_count, target_count, elapsed_time, status, created_at FROM workout_records WHERE id = ?",
                (record_id,)
            )
            row = cursor.fetchone()
            
            if not row:
                conn.close()
                return {
                    "success": False,
                    "error": f"记录不存在: record_id={record_id}"
                }
            
            # 解析查询结果
            db_id, user_id, old_count, target_count, elapsed_time, status, created_at = row
            
            logger.info(f"✏️ 成绩修改: 记录 {record_id} 从 {old_count} 改为 {new_count}, 教师: {teacher_id}, 原因: {reason}")
            
            # 2. 更新数据库中的成绩
            cursor.execute(
                "UPDATE workout_records SET final_count = ? WHERE id = ?",
                (new_count, record_id)
            )
            conn.commit()
            
            # 3. 获取更新后的记录
            cursor.execute(
                "SELECT final_count FROM workout_records WHERE id = ?",
                (record_id,)
            )
            updated_row = cursor.fetchone()
            updated_count = updated_row[0] if updated_row else new_count
            conn.close()
            
            # 4. 记录审计日志
            audit_logger.log(
                operator_id=teacher_id,
                operator_role="teacher",
                operator_name=teacher_name or teacher_id,
                action_type="modify_score",
                target_type="workout_record",
                target_id=str(record_id),
                old_value={"final_count": old_count, "user_id": user_id},
                new_value={"final_count": new_count, "user_id": user_id},
                reason=reason,
                ip_address=ip_address,
                user_agent=user_agent
            )
            
            return {
                "success": True,
                "record_id": record_id,
                "user_id": user_id,
                "old_count": old_count,
                "new_count": updated_count,
                "modified_by": teacher_id,
                "modified_by_name": teacher_name,
                "reason": reason,
                "modified_at": datetime.utcnow().isoformat(),
                "message": "成绩修改成功"
            }
            
        except sqlite3.Error as e:
            logger.error(f"❌ 数据库错误: {e}")
            return {
                "success": False,
                "error": f"数据库错误: {str(e)}"
            }
        except Exception as e:
            logger.error(f"❌ 修改成绩失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def batch_modify_scores(
        self,
        modifications: List[Dict[str, Any]],
        teacher_id: str,
        teacher_name: str = "",
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        批量修改成绩
        - modifications: [{"record_id": 1, "new_count": 30, "reason": "..."}, ...]
        """
        try:
            results = []
            success_count = 0
            
            for mod in modifications:
                result = await self.modify_score(
                    record_id=mod['record_id'],
                    new_count=mod['new_count'],
                    teacher_id=teacher_id,
                    teacher_name=teacher_name,
                    reason=mod.get('reason', ''),
                    ip_address=ip_address,
                    user_agent=user_agent
                )
                results.append(result)
                if result.get('success'):
                    success_count += 1
            
            return {
                "success": True,
                "total": len(modifications),
                "success_count": success_count,
                "failed_count": len(modifications) - success_count,
                "results": results
            }
        except Exception as e:
            logger.error(f"❌ 批量修改失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def get_modify_history(self, record_id: int) -> Dict[str, Any]:
        """
        获取成绩的修改历史
        从审计日志中查询
        """
        try:
            # 从审计日志查询修改历史
            logs = audit_logger.query(
                target_type="workout_record",
                target_id=str(record_id),
                action_type="modify_score",
                limit=50
            )
            
            # 格式化历史记录
            history = []
            for log in logs:
                old_val = log.get('old_value', {})
                new_val = log.get('new_value', {})
                history.append({
                    "old_count": old_val.get('final_count') if isinstance(old_val, dict) else None,
                    "new_count": new_val.get('final_count') if isinstance(new_val, dict) else None,
                    "modified_by": log.get('operator_id'),
                    "modified_by_name": log.get('operator_name'),
                    "reason": log.get('reason'),
                    "modified_at": log.get('created_at')
                })
            
            # 获取当前记录信息
            conn = self._get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT user_id, final_count FROM workout_records WHERE id = ?",
                (record_id,)
            )
            current = cursor.fetchone()
            conn.close()
            
            current_count = current[1] if current else None
            user_id = current[0] if current else None
            
            return {
                "record_id": record_id,
                "user_id": user_id,
                "current_count": current_count,
                "total_modifications": len(history),
                "history": history
            }
        except Exception as e:
            logger.error(f"❌ 查询修改历史失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "record_id": record_id,
                "history": []
            }
    
    async def get_pending_reviews(self, class_name: Optional[str] = None) -> Dict[str, Any]:
        """
        获取待审核的成绩
        - 计数异常的成绩
        - 需要教师确认的成绩
        """
        try:
            # 从数据库查询所有记录
            conn = self._get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, user_id, final_count, target_count, elapsed_time, status, created_at FROM workout_records ORDER BY created_at DESC"
            )
            rows = cursor.fetchall()
            conn.close()
            
            pending = []
            for row in rows:
                record_id, user_id, final_count, target_count, elapsed_time, status, created_at = row
                
                # 判断是否需要审核的规则：
                flags = []
                
                # 规则1: 计数与目标差距太大（少于一半）
                if final_count < target_count * 0.5:
                    flags.append("计数偏低")
                
                # 规则2: 用时过短但计数很高（可疑）
                if elapsed_time < 10 and final_count > 20:
                    flags.append("用时过短")
                
                # 规则3: 超时未完成
                if status == 'timeout':
                    flags.append("超时未完成")
                
                # 规则4: 计数超过目标（可能多计）
                if final_count > target_count:
                    flags.append("超过目标")
                
                if flags:
                    # 获取学生姓名（模拟数据）
                    user_name = f"学生{user_id}"
                    if user_id == '123456':
                        user_name = "张三"
                    elif user_id == '123457':
                        user_name = "李四"
                    elif user_id == '123458':
                        user_name = "王五"
                    
                    # 班级（模拟）
                    user_class = "一年级一班"
                    if user_id in ['123456', '123457']:
                        user_class = "一年级一班"
                    elif user_id == '123458':
                        user_class = "一年级二班"
                    
                    pending.append({
                        "record_id": record_id,
                        "user_id": user_id,
                        "user_name": user_name,
                        "class_name": user_class,
                        "date": created_at[:10] if created_at else "",
                        "count": final_count,
                        "target": target_count,
                        "time": elapsed_time,
                        "status": status,
                        "flags": flags
                    })
            
            # 按班级筛选
            if class_name:
                pending = [p for p in pending if p['class_name'] == class_name]
            
            return {
                "total": len(pending),
                "pending_reviews": pending
            }
        except Exception as e:
            logger.error(f"❌ 查询待审核成绩失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "total": 0,
                "pending_reviews": []
            }
    
    async def get_modify_statistics(self, days: int = 30) -> Dict[str, Any]:
        """
        获取修改统计信息
        - 最近多少天的修改记录统计
        """
        try:
            from datetime import datetime, timedelta
            start_date = (datetime.utcnow() - timedelta(days=days)).strftime('%Y-%m-%d')
            
            # 查询修改日志
            logs = audit_logger.query(
                action_type="modify_score",
                start_date=start_date,
                limit=1000
            )
            
            # 按教师统计
            teacher_stats = {}
            for log in logs:
                teacher = log.get('operator_name', '未知')
                if teacher not in teacher_stats:
                    teacher_stats[teacher] = {
                        "count": 0,
                        "records": []
                    }
                teacher_stats[teacher]["count"] += 1
                
                old_val = log.get('old_value', {})
                new_val = log.get('new_value', {})
                teacher_stats[teacher]["records"].append({
                    "record_id": log.get('target_id'),
                    "old_count": old_val.get('final_count') if isinstance(old_val, dict) else None,
                    "new_count": new_val.get('final_count') if isinstance(new_val, dict) else None,
                    "reason": log.get('reason'),
                    "time": log.get('created_at')
                })
            
            # 按日期统计
            daily_stats = {}
            for log in logs:
                date = log.get('created_at', '')[:10]
                if date:
                    daily_stats[date] = daily_stats.get(date, 0) + 1
            
            return {
                "days": days,
                "total_modifications": len(logs),
                "teacher_stats": teacher_stats,
                "daily_stats": daily_stats
            }
        except Exception as e:
            logger.error(f"❌ 获取修改统计失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def undo_last_modification(self, record_id: int, teacher_id: str) -> Dict[str, Any]:
        """
        撤销最后一次修改
        """
        try:
            # 查询该记录的最后一次修改
            logs = audit_logger.query(
                target_type="workout_record",
                target_id=str(record_id),
                action_type="modify_score",
                limit=1
            )
            
            if not logs:
                return {
                    "success": False,
                    "error": "没有找到修改记录"
                }
            
            last_mod = logs[0]
            old_val = last_mod.get('old_value', {})
            old_count = old_val.get('final_count') if isinstance(old_val, dict) else None
            
            if old_count is None:
                return {
                    "success": False,
                    "error": "无法获取原始成绩"
                }
            
            # 恢复到上一次的值
            result = await self.modify_score(
                record_id=record_id,
                new_count=old_count,
                teacher_id=teacher_id,
                teacher_name="系统",
                reason=f"撤销修改: {last_mod.get('reason', '')}"
            )
            
            return result
        except Exception as e:
            logger.error(f"❌ 撤销修改失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
