"""
数据分析增强服务 - 教师行为分析、学生趋势预测、班级排名、报表导出
"""
import sqlite3
import logging
import csv
import json
import os
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
from collections import defaultdict
import statistics

logger = logging.getLogger(__name__)

class AnalysisEnhancedService:
    """数据分析增强服务"""
    
    def __init__(self):
        self._init_db()
        self.report_dir = "reports"
        os.makedirs(self.report_dir, exist_ok=True)
    
    def _init_db(self):
        """初始化数据库表"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 教师行为分析表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS teacher_behavior (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    teacher_id TEXT,
                    teacher_name TEXT,
                    action_type TEXT,
                    target_type TEXT,
                    target_id TEXT,
                    action_count INTEGER DEFAULT 0,
                    action_date DATE,
                    hour_of_day INTEGER,
                    day_of_week INTEGER,
                    created_at TIMESTAMP,
                    updated_at TIMESTAMP
                )
            """)
            
            # 学生进步趋势表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS student_trend (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT,
                    student_name TEXT,
                    class_id INTEGER,
                    class_name TEXT,
                    record_date DATE,
                    exercise_type TEXT,
                    score INTEGER,
                    target_count INTEGER,
                    completion_rate REAL,
                    previous_score INTEGER,
                    improvement REAL,
                    moving_avg_7 REAL,
                    moving_avg_30 REAL,
                    created_at TIMESTAMP
                )
            """)
            
            # 班级成绩排名表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS class_ranking (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    class_id INTEGER,
                    class_name TEXT,
                    rank_date DATE,
                    avg_score REAL,
                    max_score REAL,
                    min_score REAL,
                    student_count INTEGER,
                    ranking INTEGER,
                    previous_ranking INTEGER,
                    trend TEXT,
                    created_at TIMESTAMP
                )
            """)
            
            # 报表生成记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS report_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    report_id TEXT UNIQUE,
                    report_type TEXT,
                    report_format TEXT,
                    generated_by TEXT,
                    generated_at TIMESTAMP,
                    start_date DATE,
                    end_date DATE,
                    file_path TEXT,
                    file_size INTEGER,
                    download_count INTEGER DEFAULT 0,
                    created_at TIMESTAMP
                )
            """)
            
            # 创建索引
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_teacher_behavior_teacher ON teacher_behavior(teacher_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_teacher_behavior_date ON teacher_behavior(action_date)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_student_trend_student ON student_trend(student_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_student_trend_date ON student_trend(record_date)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_class_ranking_date ON class_ranking(rank_date)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_report_history_type ON report_history(report_type)")
            
            conn.commit()
            conn.close()
            logger.info("✅ 数据分析增强表初始化成功")
        except Exception as e:
            logger.error(f"❌ 数据分析增强表初始化失败: {e}")
    
    # ========== 教师行为分析 ==========
    
    def analyze_teacher_behavior(self, teacher_id: str = None, days: int = 30) -> Dict:
        """分析教师行为"""
        try:
            conn = sqlite3.connect('audit_logs.db')
            cursor = conn.cursor()
            
            # 构建查询条件
            date_limit = (datetime.now() - timedelta(days=days)).isoformat()
            query = """
                SELECT 
                    operator_id,
                    operator_name,
                    action_type,
                    COUNT(*) as action_count,
                    DATE(created_at) as action_date,
                    strftime('%H', created_at) as hour,
                    strftime('%w', created_at) as day
                FROM audit_logs 
                WHERE created_at > ? AND operator_role = 'teacher'
            """
            params = [date_limit]
            
            if teacher_id:
                query += " AND operator_id = ?"
                params.append(teacher_id)
            
            query += " GROUP BY operator_id, action_type, DATE(created_at)"
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            # 分析结果
            result = {
                "total_actions": 0,
                "by_teacher": {},
                "by_action_type": defaultdict(int),
                "by_hour": defaultdict(int),
                "by_day": defaultdict(int),
                "daily_trend": []
            }
            
            for row in rows:
                teacher = row[0]
                teacher_name = row[1]
                action = row[2]
                count = row[3]
                date = row[4]
                hour = row[5]
                day = row[6]
                
                result["total_actions"] += count
                
                # 按教师统计
                if teacher not in result["by_teacher"]:
                    result["by_teacher"][teacher] = {
                        "teacher_name": teacher_name,
                        "total": 0,
                        "actions": defaultdict(int)
                    }
                result["by_teacher"][teacher]["total"] += count
                result["by_teacher"][teacher]["actions"][action] += count
                
                # 按操作类型统计
                result["by_action_type"][action] += count
                
                # 按小时统计
                result["by_hour"][hour] += count
                
                # 按星期统计
                day_names = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"]
                day_name = day_names[int(day)] if day.isdigit() else "未知"
                result["by_day"][day_name] += count
                
                # 每日趋势
                result["daily_trend"].append({
                    "date": date,
                    "teacher": teacher,
                    "teacher_name": teacher_name,
                    "action": action,
                    "count": count
                })
            
            # 排序
            result["by_hour"] = dict(sorted(result["by_hour"].items()))
            result["by_day"] = dict(sorted(result["by_day"].items()))
            
            conn.close()
            return result
        except Exception as e:
            logger.error(f"❌ 分析教师行为失败: {e}")
            return {}
    
    def get_teacher_heatmap(self, teacher_id: str = None, days: int = 30) -> Dict:
        """获取教师行为热力图（按小时和星期）"""
        try:
            conn = sqlite3.connect('audit_logs.db')
            cursor = conn.cursor()
            
            date_limit = (datetime.now() - timedelta(days=days)).isoformat()
            query = """
                SELECT 
                    strftime('%w', created_at) as day,
                    strftime('%H', created_at) as hour,
                    COUNT(*) as count
                FROM audit_logs 
                WHERE created_at > ? AND operator_role = 'teacher'
            """
            params = [date_limit]
            
            if teacher_id:
                query += " AND operator_id = ?"
                params.append(teacher_id)
            
            query += " GROUP BY day, hour ORDER BY day, hour"
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            # 创建7x24的热力图矩阵
            heatmap = [[0 for _ in range(24)] for _ in range(7)]
            
            for row in rows:
                day = int(row[0]) if row[0].isdigit() else 0
                hour = int(row[1]) if row[1].isdigit() else 0
                count = row[2]
                heatmap[day][hour] = count
            
            conn.close()
            
            return {
                "days": ["周日", "周一", "周二", "周三", "周四", "周五", "周六"],
                "hours": [f"{h:02d}:00" for h in range(24)],
                "heatmap": heatmap
            }
        except Exception as e:
            logger.error(f"❌ 获取热力图失败: {e}")
            return {"days": [], "hours": [], "heatmap": []}
    
    # ========== 学生趋势预测 ==========
    
    def analyze_student_trend(self, student_id: str, days: int = 90) -> Dict:
        """分析学生成绩趋势"""
        try:
            conn = sqlite3.connect('workout_records.db')
            cursor = conn.cursor()
            
            date_limit = (datetime.now() - timedelta(days=days)).isoformat()
            
            # 获取学生历史成绩
            cursor.execute("""
                SELECT 
                    DATE(created_at) as record_date,
                    final_count as score,
                    target_count
                FROM workout_records 
                WHERE user_id = ? AND created_at > ?
                ORDER BY created_at ASC
            """, (student_id, date_limit))
            
            records = cursor.fetchall()
            
            if not records:
                conn.close()
                return {"student_id": student_id, "records": []}
            
            # 计算各项指标
            scores = [r[1] for r in records]
            dates = [r[0] for r in records]
            
            # 移动平均
            moving_avg_7 = self._moving_average(scores, 7)
            moving_avg_30 = self._moving_average(scores, 30)
            
            # 线性回归预测
            trend_line = self._linear_regression(list(range(len(scores))), scores)
            
            # 预测未来5次成绩
            future_predictions = []
            for i in range(1, 6):
                next_x = len(scores) + i
                pred = trend_line["slope"] * next_x + trend_line["intercept"]
                future_predictions.append(max(0, int(pred)))
            
            # 计算进步幅度
            first_score = scores[0] if scores else 0
            last_score = scores[-1] if scores else 0
            improvement = last_score - first_score
            improvement_rate = (improvement / first_score * 100) if first_score > 0 else 0
            
            # 稳定性分析
            mean_score = statistics.mean(scores)
            std_dev = statistics.stdev(scores) if len(scores) > 1 else 0
            cv = (std_dev / mean_score * 100) if mean_score > 0 else 0  # 变异系数
            
            conn.close()
            
            # 获取学生信息
            student_info = self._get_student_info(student_id)
            
            return {
                "student_id": student_id,
                "student_name": student_info.get("name", "未知"),
                "class_name": student_info.get("class_name", "未知"),
                "total_records": len(records),
                "first_record": dates[0] if dates else None,
                "last_record": dates[-1] if dates else None,
                "first_score": first_score,
                "last_score": last_score,
                "improvement": improvement,
                "improvement_rate": round(improvement_rate, 2),
                "mean_score": round(mean_score, 1),
                "max_score": max(scores) if scores else 0,
                "min_score": min(scores) if scores else 0,
                "std_dev": round(std_dev, 2),
                "cv": round(cv, 2),  # 变异系数越小越稳定
                "trend": {
                    "slope": round(trend_line["slope"], 2),
                    "intercept": round(trend_line["intercept"], 2),
                    "direction": "上升" if trend_line["slope"] > 0 else "下降" if trend_line["slope"] < 0 else "平稳"
                },
                "future_predictions": future_predictions,
                "records": [
                    {
                        "date": dates[i],
                        "score": scores[i],
                        "moving_avg_7": moving_avg_7[i] if i < len(moving_avg_7) else None,
                        "moving_avg_30": moving_avg_30[i] if i < len(moving_avg_30) else None
                    }
                    for i in range(len(records))
                ]
            }
        except Exception as e:
            logger.error(f"❌ 分析学生趋势失败: {e}")
            return {}
    
    def _moving_average(self, data: List[float], window: int) -> List[float]:
        """计算移动平均"""
        if len(data) < window:
            return data
        result = []
        for i in range(len(data)):
            if i < window - 1:
                # 数据不足时用已有数据的平均值
                avg = sum(data[:i+1]) / (i+1)
            else:
                avg = sum(data[i-window+1:i+1]) / window
            result.append(round(avg, 1))
        return result
    
    def _linear_regression(self, x: List[int], y: List[float]) -> Dict:
        """简单线性回归"""
        n = len(x)
        if n < 2:
            return {"slope": 0, "intercept": y[0] if y else 0}
        
        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(x[i] * y[i] for i in range(n))
        sum_xx = sum(x[i] * x[i] for i in range(n))
        
        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_xx - sum_x * sum_x)
        intercept = (sum_y - slope * sum_x) / n
        
        return {"slope": slope, "intercept": intercept}
    
    def _get_student_info(self, student_id: str) -> Dict:
        """获取学生信息"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            cursor.execute("""
                SELECT u.real_name, u.class_name, c.id 
                FROM users u
                LEFT JOIN classes c ON u.class_name = c.name
                WHERE u.user_id = ?
            """, (student_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    "name": row[0] or "未知",
                    "class_name": row[1] or "未知",
                    "class_id": row[2]
                }
            return {}
        except:
            return {}
    
    # ========== 班级排名 ==========
    
    def get_class_ranking(self, date: str = None) -> List[Dict]:
        """获取班级排名"""
        try:
            if not date:
                date = datetime.now().strftime('%Y-%m-%d')
            
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 获取所有班级
            cursor.execute("SELECT id, name FROM classes")
            classes = cursor.fetchall()
            
            rankings = []
            for class_id, class_name in classes:
                # 获取班级学生
                cursor.execute("""
                    SELECT user_id FROM users 
                    WHERE class_name = ? AND role = 'student'
                """, (class_name,))
                students = cursor.fetchall()
                student_ids = [s[0] for s in students]
                
                if not student_ids:
                    continue
                
                # 获取学生成绩
                conn2 = sqlite3.connect('workout_records.db')
                cursor2 = conn2.cursor()
                
                placeholders = ','.join(['?'] * len(student_ids))
                cursor2.execute(f"""
                    SELECT AVG(final_count) as avg_score,
                           MAX(final_count) as max_score,
                           MIN(final_count) as min_score,
                           COUNT(*) as record_count
                    FROM workout_records 
                    WHERE user_id IN ({placeholders}) AND DATE(created_at) = ?
                """, student_ids + [date])
                
                row = cursor2.fetchone()
                conn2.close()
                
                if row and row[0]:
                    rankings.append({
                        "class_id": class_id,
                        "class_name": class_name,
                        "avg_score": round(row[0], 1),
                        "max_score": row[1],
                        "min_score": row[2],
                        "record_count": row[3],
                        "student_count": len(students),
                        "participation_rate": round(row[3] / len(students) * 100, 1) if len(students) > 0 else 0
                    })
            
            conn.close()
            
            # 按平均分排序
            rankings.sort(key=lambda x: x["avg_score"], reverse=True)
            
            # 添加排名
            for i, r in enumerate(rankings):
                r["ranking"] = i + 1
                r["date"] = date
            
            return rankings
        except Exception as e:
            logger.error(f"❌ 获取班级排名失败: {e}")
            return []
    
    def get_class_trend(self, class_id: int, days: int = 30) -> Dict:
        """获取班级成绩趋势"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 获取班级信息
            cursor.execute("SELECT name FROM classes WHERE id = ?", (class_id,))
            class_row = cursor.fetchone()
            if not class_row:
                return {}
            
            class_name = class_row[0]
            
            # 获取班级学生
            cursor.execute("SELECT user_id FROM users WHERE class_name = ? AND role = 'student'", (class_name,))
            students = cursor.fetchall()
            student_ids = [s[0] for s in students]
            
            conn.close()
            
            if not student_ids:
                return {"class_id": class_id, "class_name": class_name, "trend": []}
            
            # 获取最近几天的平均成绩
            conn2 = sqlite3.connect('workout_records.db')
            cursor2 = conn2.cursor()
            
            date_limit = (datetime.now() - timedelta(days=days)).isoformat()
            placeholders = ','.join(['?'] * len(student_ids))
            
            cursor2.execute(f"""
                SELECT 
                    DATE(created_at) as record_date,
                    AVG(final_count) as avg_score,
                    COUNT(*) as record_count
                FROM workout_records 
                WHERE user_id IN ({placeholders}) AND created_at > ?
                GROUP BY DATE(created_at)
                ORDER BY record_date ASC
            """, student_ids + [date_limit])
            
            trend = []
            for row in cursor2.fetchall():
                trend.append({
                    "date": row[0],
                    "avg_score": round(row[1], 1),
                    "record_count": row[2]
                })
            
            conn2.close()
            
            return {
                "class_id": class_id,
                "class_name": class_name,
                "days": days,
                "trend": trend
            }
        except Exception as e:
            logger.error(f"❌ 获取班级趋势失败: {e}")
            return {}
    
    # ========== 报表导出 ==========
    
    def export_to_csv(self, data: List[Dict], filename: str, fields: List[str]) -> str:
        """导出数据到CSV"""
        try:
            filepath = os.path.join(self.report_dir, filename)
            
            with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                for row in data:
                    # 只保留指定字段
                    filtered_row = {k: row.get(k, '') for k in fields}
                    writer.writerow(filtered_row)
            
            logger.info(f"✅ CSV导出成功: {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"❌ CSV导出失败: {e}")
            return ""
    
    def export_student_report(self, student_id: str, format: str = "csv") -> Dict:
        """导出学生报告"""
        try:
            trend_data = self.analyze_student_trend(student_id)
            
            if format == "csv":
                # 导出成绩记录
                records_data = trend_data.get("records", [])
                filename = f"student_{student_id}_{datetime.now().strftime('%Y%m%d')}.csv"
                filepath = self.export_to_csv(
                    records_data, 
                    filename,
                    ["date", "score", "moving_avg_7", "moving_avg_30"]
                )
                
                if filepath:
                    report_id = f"report_{datetime.now().strftime('%Y%m%d%H%M%S')}"
                    self._save_report_history(
                        report_id=report_id,
                        report_type="student",
                        report_format=format,
                        generated_by="system",
                        start_date=trend_data.get("first_record"),
                        end_date=trend_data.get("last_record"),
                        file_path=filepath,
                        file_size=os.path.getsize(filepath)
                    )
                    
                    return {
                        "report_id": report_id,
                        "student_id": student_id,
                        "student_name": trend_data.get("student_name"),
                        "file_path": filepath,
                        "download_url": f"/reports/{os.path.basename(filepath)}",
                        "summary": {
                            "total_records": trend_data.get("total_records"),
                            "mean_score": trend_data.get("mean_score"),
                            "improvement": trend_data.get("improvement"),
                            "trend": trend_data.get("trend")
                        }
                    }
            
            return {}
        except Exception as e:
            logger.error(f"❌ 导出学生报告失败: {e}")
            return {}
    
    def export_class_report(self, class_id: int, format: str = "csv") -> Dict:
        """导出班级报告"""
        try:
            # 获取班级排名
            rankings = self.get_class_ranking()
            class_rank = next((r for r in rankings if r["class_id"] == class_id), {})
            
            # 获取班级趋势
            trend = self.get_class_trend(class_id)
            
            if format == "csv":
                # 导出班级趋势
                filename = f"class_{class_id}_{datetime.now().strftime('%Y%m%d')}.csv"
                filepath = self.export_to_csv(
                    trend.get("trend", []),
                    filename,
                    ["date", "avg_score", "record_count"]
                )
                
                if filepath:
                    report_id = f"report_{datetime.now().strftime('%Y%m%d%H%M%S')}"
                    self._save_report_history(
                        report_id=report_id,
                        report_type="class",
                        report_format=format,
                        generated_by="system",
                        start_date=None,
                        end_date=None,
                        file_path=filepath,
                        file_size=os.path.getsize(filepath)
                    )
                    
                    return {
                        "report_id": report_id,
                        "class_id": class_id,
                        "class_name": class_rank.get("class_name"),
                        "ranking": class_rank.get("ranking"),
                        "avg_score": class_rank.get("avg_score"),
                        "file_path": filepath,
                        "download_url": f"/reports/{os.path.basename(filepath)}"
                    }
            
            return {}
        except Exception as e:
            logger.error(f"❌ 导出班级报告失败: {e}")
            return {}
    
    def _save_report_history(self, report_id: str, report_type: str, report_format: str,
                            generated_by: str, start_date: str, end_date: str,
                            file_path: str, file_size: int):
        """保存报表生成历史"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO report_history 
                (report_id, report_type, report_format, generated_by, generated_at,
                 start_date, end_date, file_path, file_size, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                report_id, report_type, report_format, generated_by, datetime.now().isoformat(),
                start_date, end_date, file_path, file_size, datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"❌ 保存报表历史失败: {e}")
    
    def get_report_history(self, report_type: str = None, limit: int = 20) -> List[Dict]:
        """获取报表生成历史"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = "SELECT * FROM report_history"
            params = []
            
            if report_type:
                query += " WHERE report_type = ?"
                params.append(report_type)
            
            query += " ORDER BY created_at DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            history = [dict(row) for row in rows]
            conn.close()
            return history
        except Exception as e:
            logger.error(f"❌ 获取报表历史失败: {e}")
            return []

# 创建全局实例
analysis_enhanced = AnalysisEnhancedService()
