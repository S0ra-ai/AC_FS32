"""
数据分析服务 - 误报率统计、修改频率分析
"""
import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import json

logger = logging.getLogger(__name__)

class AnalysisService:
    """数据分析服务"""
    
    def __init__(self):
        pass
    
    def get_misreport_rate(self, start_date: str = None, end_date: str = None) -> Dict:
        """计算误报率"""
        try:
            conn = sqlite3.connect('audit_logs.db')
            cursor = conn.cursor()
            
            # 构建时间条件
            time_condition = ""
            params = []
            if start_date and end_date:
                time_condition = "AND date(created_at) BETWEEN ? AND ?"
                params = [start_date, end_date]
            
            # 查询所有修改成绩的记录
            cursor.execute(f"""
                SELECT 
                    COUNT(*) as total_modifications,
                    COUNT(DISTINCT operator_id) as teacher_count,
                    COUNT(DISTINCT target_id) as affected_records
                FROM audit_logs 
                WHERE (action_type = 'modify_score' OR action_type LIKE '%修改成绩%')
                {time_condition}
            """, params)
            
            row = cursor.fetchone()
            total_modifications = row[0] or 0
            teacher_count = row[1] or 0
            affected_records = row[2] or 0
            
            # 查询总运动记录数
            conn2 = sqlite3.connect('workout_records.db')
            cursor2 = conn2.cursor()
            
            total_records_query = "SELECT COUNT(*) FROM workout_records"
            if start_date and end_date:
                total_records_query += f" WHERE date(created_at) BETWEEN '{start_date}' AND '{end_date}'"
            
            cursor2.execute(total_records_query)
            total_records = cursor2.fetchone()[0] or 1  # 避免除零
            
            # 按运动类型统计修改情况
            cursor.execute(f"""
                SELECT 
                    target_id,
                    COUNT(*) as modify_count
                FROM audit_logs 
                WHERE (action_type = 'modify_score' OR action_type LIKE '%修改成绩%')
                {time_condition}
                GROUP BY target_id
            """, params)
            
            modify_stats = cursor.fetchall()
            
            # 按教师统计
            cursor.execute(f"""
                SELECT 
                    operator_id,
                    operator_name,
                    COUNT(*) as modify_count
                FROM audit_logs 
                WHERE (action_type = 'modify_score' OR action_type LIKE '%修改成绩%')
                {time_condition}
                GROUP BY operator_id
                ORDER BY modify_count DESC
            """, params)
            
            teacher_stats = []
            for row in cursor.fetchall():
                teacher_stats.append({
                    "teacher_id": row[0],
                    "teacher_name": row[1],
                    "modify_count": row[2]
                })
            
            conn.close()
            conn2.close()
            
            # 计算误报率
            misreport_rate = (total_modifications / total_records) * 100 if total_records > 0 else 0
            
            # 按日期统计趋势
            conn = sqlite3.connect('audit_logs.db')
            cursor = conn.cursor()
            
            date_range = 7
            trend = []
            for i in range(date_range - 1, -1, -1):
                date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
                cursor.execute("""
                    SELECT COUNT(*) FROM audit_logs 
                    WHERE (action_type = 'modify_score' OR action_type LIKE '%修改成绩%')
                    AND date(created_at) = ?
                """, (date,))
                count = cursor.fetchone()[0] or 0
                trend.append({"date": date, "count": count})
            
            conn.close()
            
            return {
                "total_records": total_records,
                "total_modifications": total_modifications,
                "misreport_rate": round(misreport_rate, 2),
                "misreport_rate_str": f"{round(misreport_rate, 2)}%",
                "affected_records": affected_records,
                "teacher_count": teacher_count,
                "teacher_stats": teacher_stats,
                "trend": trend
            }
            
        except Exception as e:
            logger.error(f"计算误报率失败: {e}")
            return {
                "total_records": 0,
                "total_modifications": 0,
                "misreport_rate": 0,
                "misreport_rate_str": "0%",
                "affected_records": 0,
                "teacher_count": 0,
                "teacher_stats": [],
                "trend": []
            }
    
    def get_modify_frequency(self, start_date: str = None, end_date: str = None) -> Dict:
        """获取修改频率分析"""
        try:
            conn = sqlite3.connect('audit_logs.db')
            cursor = conn.cursor()
            
            # 构建时间条件
            time_condition = ""
            params = []
            if start_date and end_date:
                time_condition = "AND date(created_at) BETWEEN ? AND ?"
                params = [start_date, end_date]
            
            # 按教师统计修改次数
            cursor.execute(f"""
                SELECT 
                    operator_id,
                    operator_name,
                    COUNT(*) as modify_count,
                    COUNT(DISTINCT target_id) as affected_records
                FROM audit_logs 
                WHERE (action_type = 'modify_score' OR action_type LIKE '%修改成绩%')
                {time_condition}
                GROUP BY operator_id
                ORDER BY modify_count DESC
            """, params)
            
            by_teacher = []
            for row in cursor.fetchall():
                by_teacher.append({
                    "teacher_id": row[0],
                    "teacher_name": row[1],
                    "modify_count": row[2],
                    "affected_records": row[3]
                })
            
            # 按日期统计
            cursor.execute(f"""
                SELECT 
                    date(created_at) as day,
                    COUNT(*) as count
                FROM audit_logs 
                WHERE (action_type = 'modify_score' OR action_type LIKE '%修改成绩%')
                {time_condition}
                GROUP BY date(created_at)
                ORDER BY day DESC
                LIMIT 30
            """, params)
            
            by_date = []
            for row in cursor.fetchall():
                by_date.append({
                    "date": row[0],
                    "count": row[1]
                })
            
            conn.close()
            
            return {
                "by_teacher": by_teacher,
                "by_date": by_date
            }
            
        except Exception as e:
            logger.error(f"获取修改频率失败: {e}")
            return {
                "by_teacher": [],
                "by_date": []
            }
    
    def get_student_trend(self, student_id: str, days: int = 30) -> Dict:
        """获取学生成绩趋势"""
        try:
            conn = sqlite3.connect('workout_records.db')
            cursor = conn.cursor()
            
            # 查询学生最近的运动记录
            cursor.execute("""
                SELECT 
                    final_count,
                    created_at
                FROM workout_records 
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (student_id, days))
            
            records = []
            for row in cursor.fetchall():
                records.append({
                    "score": row[0],
                    "date": row[1][:10]
                })
            
            # 计算平均值
            cursor.execute("""
                SELECT 
                    AVG(final_count) as avg_score,
                    MAX(final_count) as max_score,
                    MIN(final_count) as min_score,
                    COUNT(*) as total_count
                FROM workout_records 
                WHERE user_id = ?
            """, (student_id,))
            
            row = cursor.fetchone()
            stats = {
                "avg_score": round(row[0], 1) if row[0] else 0,
                "max_score": row[1] or 0,
                "min_score": row[2] or 0,
                "total_count": row[3] or 0
            }
            
            conn.close()
            
            return {
                "student_id": student_id,
                "records": records,
                "stats": stats
            }
            
        except Exception as e:
            logger.error(f"获取学生趋势失败: {e}")
            return {
                "student_id": student_id,
                "records": [],
                "stats": {
                    "avg_score": 0,
                    "max_score": 0,
                    "min_score": 0,
                    "total_count": 0
                }
            }
    
    def get_class_performance(self, class_id: int) -> Dict:
        """获取班级整体表现"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 获取班级名称
            cursor.execute("SELECT name FROM classes WHERE id = ?", (class_id,))
            class_row = cursor.fetchone()
            if not class_row:
                return {"error": "班级不存在"}
            
            class_name = class_row[0]
            
            # 获取班级学生
            cursor.execute("SELECT user_id, real_name FROM users WHERE class_name = ? AND role='student'", (class_name,))
            students = cursor.fetchall()
            
            conn.close()
            
            # 获取每个学生的成绩
            conn2 = sqlite3.connect('workout_records.db')
            cursor2 = conn2.cursor()
            
            student_scores = []
            total_score = 0
            student_count = 0
            
            for student_id, student_name in students:
                cursor2.execute("""
                    SELECT AVG(final_count) FROM workout_records 
                    WHERE user_id = ?
                """, (student_id,))
                avg = cursor2.fetchone()[0]
                if avg:
                    student_scores.append({
                        "student_id": student_id,
                        "student_name": student_name,
                        "avg_score": round(avg, 1)
                    })
                    total_score += avg
                    student_count += 1
            
            conn2.close()
            
            class_avg = total_score / student_count if student_count > 0 else 0
            
            return {
                "class_id": class_id,
                "class_name": class_name,
                "student_count": len(students),
                "active_student_count": student_count,
                "class_avg_score": round(class_avg, 1),
                "student_scores": sorted(student_scores, key=lambda x: x["avg_score"], reverse=True)
            }
            
        except Exception as e:
            logger.error(f"获取班级表现失败: {e}")
            return {"error": str(e)}

# 创建全局实例
analysis_service = AnalysisService()
