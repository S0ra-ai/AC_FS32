"""
数据分析模块 - 误报率统计、修改频率分析
"""
import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from collections import defaultdict

from log_manager.audit_logger import audit_logger
from database_models import db_manager

logger = logging.getLogger(__name__)

class StatisticsAnalyzer:
    """统计分析器"""
    
    def __init__(self):
        self.workout_db = 'workout_records.db'
        self.audit_db = 'audit_logs.db'
    
    def _get_workout_connection(self):
        """获取运动记录数据库连接"""
        return sqlite3.connect(self.workout_db)
    
    def _get_audit_connection(self):
        """获取审计日志数据库连接"""
        return sqlite3.connect(self.audit_db)
    
    # ========== 误报率统计 ==========
    
    def calculate_false_positive_rate(self, days: int = 30) -> Dict[str, Any]:
        """
        计算误报率
        - 算法计数 vs 人工审核的差异
        - 返回误报率、准确率等指标
        """
        try:
            # 获取所有修改记录
            logs = audit_logger.query(
                action_type="modify_score",
                limit=1000
            )
            
            total_modifications = len(logs)
            if total_modifications == 0:
                return {
                    "days": days,
                    "total_workouts": 0,
                    "total_modifications": 0,
                    "false_positive_rate": 0,
                    "accuracy_rate": 100,
                    "message": "暂无修改记录"
                }
            
            # 获取总运动次数
            conn = self._get_workout_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM workout_records")
            total_workouts = cursor.fetchone()[0]
            conn.close()
            
            # 计算误报率 = 修改次数 / 总运动次数 * 100%
            false_positive_rate = (total_modifications / total_workouts * 100) if total_workouts > 0 else 0
            accuracy_rate = 100 - false_positive_rate
            
            # 按天统计
            daily_stats = defaultdict(lambda: {"modifications": 0, "workouts": 0})
            
            # 获取每天的修改次数
            for log in logs:
                date = log.get('created_at', '')[:10]
                if date:
                    daily_stats[date]["modifications"] += 1
            
            # 获取每天的运动次数
            conn = self._get_workout_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DATE(created_at) as date, COUNT(*) 
                FROM workout_records 
                GROUP BY DATE(created_at)
            """)
            for date, count in cursor.fetchall():
                if date in daily_stats:
                    daily_stats[date]["workouts"] = count
            conn.close()
            
            # 计算每天误报率
            daily_rates = []
            for date, stats in daily_stats.items():
                if stats["workouts"] > 0:
                    rate = (stats["modifications"] / stats["workouts"] * 100)
                    daily_rates.append({
                        "date": date,
                        "workouts": stats["workouts"],
                        "modifications": stats["modifications"],
                        "false_positive_rate": round(rate, 2)
                    })
            
            # 按日期排序
            daily_rates.sort(key=lambda x: x["date"])
            
            return {
                "days": days,
                "total_workouts": total_workouts,
                "total_modifications": total_modifications,
                "false_positive_rate": round(false_positive_rate, 2),
                "accuracy_rate": round(accuracy_rate, 2),
                "daily_stats": daily_rates[-days:] if daily_rates else []
            }
            
        except Exception as e:
            logger.error(f"❌ 计算误报率失败: {e}")
            return {"error": str(e)}
    
    def analyze_modification_patterns(self, days: int = 30) -> Dict[str, Any]:
        """
        分析修改模式
        - 哪些教师修改最多
        - 哪些学生被修改最多
        - 修改原因统计
        """
        try:
            logs = audit_logger.query(
                action_type="modify_score",
                limit=1000
            )
            
            if not logs:
                return {"message": "暂无修改记录"}
            
            # 按教师统计
            teacher_stats = defaultdict(lambda: {"count": 0, "total_change": 0, "reasons": []})
            # 按学生统计
            student_stats = defaultdict(lambda: {"count": 0, "total_change": 0})
            # 按原因统计
            reason_stats = defaultdict(int)
            # 按修改幅度统计
            change_magnitude = []
            
            for log in logs:
                teacher = log.get('operator_name', log.get('operator_id', 'unknown'))
                target_id = log.get('target_id', 'unknown')
                reason = log.get('reason', 'unknown')
                
                old_val = log.get('old_value', {})
                new_val = log.get('new_value', {})
                old_count = old_val.get('final_count', 0) if isinstance(old_val, dict) else 0
                new_count = new_val.get('final_count', 0) if isinstance(new_val, dict) else 0
                
                change = new_count - old_count
                
                # 教师统计
                teacher_stats[teacher]["count"] += 1
                teacher_stats[teacher]["total_change"] += change
                if reason not in teacher_stats[teacher]["reasons"]:
                    teacher_stats[teacher]["reasons"].append(reason)
                
                # 学生统计
                student_stats[target_id]["count"] += 1
                student_stats[target_id]["total_change"] += change
                
                # 原因统计
                reason_stats[reason] += 1
                
                # 修改幅度
                change_magnitude.append(abs(change))
            
            # 计算平均修改幅度
            avg_change = sum(change_magnitude) / len(change_magnitude) if change_magnitude else 0
            
            # 格式化教师统计
            teachers = []
            for teacher, stats in teacher_stats.items():
                teachers.append({
                    "teacher": teacher,
                    "modification_count": stats["count"],
                    "total_change": stats["total_change"],
                    "avg_change": round(stats["total_change"] / stats["count"], 1) if stats["count"] > 0 else 0,
                    "reasons": stats["reasons"]
                })
            
            # 按修改次数排序
            teachers.sort(key=lambda x: x["modification_count"], reverse=True)
            
            # 格式化学生统计
            students = []
            for student_id, stats in student_stats.items():
                students.append({
                    "student_id": student_id,
                    "modification_count": stats["count"],
                    "total_change": stats["total_change"],
                    "avg_change": round(stats["total_change"] / stats["count"], 1) if stats["count"] > 0 else 0
                })
            
            students.sort(key=lambda x: x["modification_count"], reverse=True)
            
            return {
                "total_modifications": len(logs),
                "avg_change_magnitude": round(avg_change, 1),
                "teacher_stats": teachers[:10],  # 前10名
                "student_stats": students[:10],  # 前10名
                "reason_stats": dict(reason_stats)
            }
            
        except Exception as e:
            logger.error(f"❌ 分析修改模式失败: {e}")
            return {"error": str(e)}
    
    # ========== 成绩趋势分析 ==========
    
    def analyze_score_trends(self, class_name: Optional[str] = None, days: int = 30) -> Dict[str, Any]:
        """
        分析成绩趋势
        - 班级平均分趋势
        - 个人成绩趋势
        - 完成率统计
        """
        try:
            conn = self._get_workout_connection()
            cursor = conn.cursor()
            
            # 获取所有记录
            cursor.execute("""
                SELECT id, user_id, final_count, target_count, elapsed_time, status, created_at 
                FROM workout_records 
                ORDER BY created_at DESC
                LIMIT 1000
            """)
            records = cursor.fetchall()
            conn.close()
            
            if not records:
                return {"message": "暂无成绩记录"}
            
            # 按日期统计
            daily_avg = defaultdict(lambda: {"total": 0, "count": 0, "completed": 0})
            # 按用户统计
            user_stats = defaultdict(lambda: {"total": 0, "count": 0, "best": 0})
            
            for record in records:
                record_id, user_id, final_count, target_count, elapsed_time, status, created_at = record
                date = created_at[:10] if created_at else ""
                
                # 按日期统计
                daily_avg[date]["total"] += final_count
                daily_avg[date]["count"] += 1
                if status == 'completed':
                    daily_avg[date]["completed"] += 1
                
                # 按用户统计
                user_stats[user_id]["total"] += final_count
                user_stats[user_id]["count"] += 1
                if final_count > user_stats[user_id]["best"]:
                    user_stats[user_id]["best"] = final_count
            
            # 计算每日平均
            daily_trend = []
            for date, stats in daily_avg.items():
                if stats["count"] > 0:
                    daily_trend.append({
                        "date": date,
                        "avg_score": round(stats["total"] / stats["count"], 1),
                        "total_workouts": stats["count"],
                        "completed_count": stats["completed"],
                        "completion_rate": round(stats["completed"] / stats["count"] * 100, 1) if stats["count"] > 0 else 0
                    })
            
            # 按日期排序
            daily_trend.sort(key=lambda x: x["date"])
            
            # 计算整体统计
            total_workouts = len(records)
            total_completed = len([r for r in records if r[5] == 'completed'])
            total_counts = sum(r[2] for r in records)
            avg_score = total_counts / total_workouts if total_workouts > 0 else 0
            
            # 用户排名
            user_ranking = []
            for user_id, stats in user_stats.items():
                user_ranking.append({
                    "user_id": user_id,
                    "workout_count": stats["count"],
                    "avg_score": round(stats["total"] / stats["count"], 1),
                    "best_score": stats["best"]
                })
            
            user_ranking.sort(key=lambda x: x["avg_score"], reverse=True)
            
            return {
                "overall": {
                    "total_workouts": total_workouts,
                    "total_completed": total_completed,
                    "completion_rate": round(total_completed / total_workouts * 100, 1) if total_workouts > 0 else 0,
                    "total_counts": total_counts,
                    "avg_score": round(avg_score, 1)
                },
                "daily_trend": daily_trend[-days:],
                "user_ranking": user_ranking[:20]  # 前20名
            }
            
        except Exception as e:
            logger.error(f"❌ 分析成绩趋势失败: {e}")
            return {"error": str(e)}
    
    # ========== 异常检测 ==========
    
    def detect_anomalies(self) -> List[Dict[str, Any]]:
        """
        检测异常数据
        - 成绩异常偏高/偏低
        - 用时异常
        - 频繁修改的记录
        """
        try:
            conn = self._get_workout_connection()
            cursor = conn.cursor()
            
            # 获取所有记录
            cursor.execute("""
                SELECT id, user_id, final_count, target_count, elapsed_time, status, created_at 
                FROM workout_records 
                ORDER BY created_at DESC
            """)
            records = cursor.fetchall()
            conn.close()
            
            if len(records) < 10:
                return []
            
            # 计算平均值和标准差
            counts = [r[2] for r in records]
            times = [r[4] for r in records if r[4] > 0]
            
            avg_count = sum(counts) / len(counts)
            std_count = (sum((c - avg_count) ** 2 for c in counts) / len(counts)) ** 0.5
            
            avg_time = sum(times) / len(times) if times else 0
            std_time = (sum((t - avg_time) ** 2 for t in times) / len(times)) ** 0.5 if times else 0
            
            # 获取修改记录
            logs = audit_logger.query(action_type="modify_score", limit=1000)
            modified_records = set(log.get('target_id') for log in logs)
            
            anomalies = []
            
            for record in records:
                record_id, user_id, final_count, target_count, elapsed_time, status, created_at = record
                flags = []
                
                # 成绩异常（超过3个标准差）
                if abs(final_count - avg_count) > 3 * std_count:
                    flags.append(f"成绩异常: {final_count} (平均{round(avg_count,1)})")
                
                # 用时异常
                if elapsed_time > 0 and abs(elapsed_time - avg_time) > 3 * std_time:
                    flags.append(f"用时异常: {elapsed_time}秒 (平均{round(avg_time,1)}秒)")
                
                # 频繁修改
                if str(record_id) in modified_records:
                    mod_count = len([l for l in logs if l.get('target_id') == str(record_id)])
                    if mod_count > 1:
                        flags.append(f"被修改{mod_count}次")
                
                # 目标完成率异常
                if target_count > 0:
                    completion_rate = final_count / target_count * 100
                    if completion_rate > 150:
                        flags.append(f"超额完成: {round(completion_rate,1)}%")
                    elif completion_rate < 30 and status == 'completed':
                        flags.append(f"完成率过低: {round(completion_rate,1)}%")
                
                if flags:
                    anomalies.append({
                        "record_id": record_id,
                        "user_id": user_id,
                        "final_count": final_count,
                        "target_count": target_count,
                        "elapsed_time": elapsed_time,
                        "status": status,
                        "created_at": created_at,
                        "flags": flags
                    })
            
            return anomalies
            
        except Exception as e:
            logger.error(f"❌ 异常检测失败: {e}")
            return []
