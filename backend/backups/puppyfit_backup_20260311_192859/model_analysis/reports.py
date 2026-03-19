"""
报表导出模块 - 生成分析报告
"""
import json
import csv
import sqlite3
from datetime import datetime
from typing import Dict, Any, List
import logging
import os

from .statistics import StatisticsAnalyzer

logger = logging.getLogger(__name__)

class ReportGenerator:
    """报表生成器"""
    
    def __init__(self):
        self.analyzer = StatisticsAnalyzer()
        self.report_dir = "reports"
        
        # 确保报表目录存在
        os.makedirs(self.report_dir, exist_ok=True)
    
    def generate_class_report(self, class_name: str, days: int = 30) -> Dict[str, Any]:
        """
        生成班级成绩报表
        """
        try:
            # 获取统计数据
            trends = self.analyzer.analyze_score_trends(class_name, days)
            anomalies = self.analyzer.detect_anomalies()
            
            # 过滤班级异常
            class_anomalies = [a for a in anomalies if a.get('class_name') == class_name]
            
            # 生成报表
            report = {
                "report_type": "class_performance",
                "class_name": class_name,
                "generated_at": datetime.now().isoformat(),
                "days": days,
                "overall_stats": trends.get("overall", {}),
                "daily_trend": trends.get("daily_trend", []),
                "user_ranking": trends.get("user_ranking", [])[:10],
                "anomalies": class_anomalies[:5],
                "recommendations": self._generate_recommendations(trends, class_anomalies)
            }
            
            # 保存报表
            filename = f"{self.report_dir}/class_{class_name}_{datetime.now().strftime('%Y%m%d')}.json"
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ 班级报表已生成: {filename}")
            return report
            
        except Exception as e:
            logger.error(f"❌ 生成班级报表失败: {e}")
            return {"error": str(e)}
    
    def generate_teacher_report(self, teacher_id: str, days: int = 30) -> Dict[str, Any]:
        """
        生成教师工作报表
        - 修改记录统计
        - 审核效率
        """
        try:
            patterns = self.analyzer.analyze_modification_patterns(days)
            
            # 查找该教师的统计
            teacher_stats = None
            for t in patterns.get("teacher_stats", []):
                if t["teacher"] == teacher_id:
                    teacher_stats = t
                    break
            
            report = {
                "report_type": "teacher_performance",
                "teacher_id": teacher_id,
                "generated_at": datetime.now().isoformat(),
                "days": days,
                "teacher_stats": teacher_stats,
                "total_modifications": patterns.get("total_modifications", 0),
                "avg_change_magnitude": patterns.get("avg_change_magnitude", 0),
                "reason_stats": patterns.get("reason_stats", {})
            }
            
            # 保存报表
            filename = f"{self.report_dir}/teacher_{teacher_id}_{datetime.now().strftime('%Y%m%d')}.json"
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ 教师报表已生成: {filename}")
            return report
            
        except Exception as e:
            logger.error(f"❌ 生成教师报表失败: {e}")
            return {"error": str(e)}
    
    def generate_false_positive_report(self, days: int = 30) -> Dict[str, Any]:
        """
        生成误报率分析报告
        """
        try:
            fp_stats = self.analyzer.calculate_false_positive_rate(days)
            patterns = self.analyzer.analyze_modification_patterns(days)
            
            report = {
                "report_type": "false_positive_analysis",
                "generated_at": datetime.now().isoformat(),
                "days": days,
                "false_positive_stats": fp_stats,
                "modification_patterns": {
                    "teacher_stats": patterns.get("teacher_stats", [])[:5],
                    "student_stats": patterns.get("student_stats", [])[:5],
                    "reason_stats": patterns.get("reason_stats", {})
                },
                "recommendations": self._generate_fp_recommendations(fp_stats)
            }
            
            # 保存报表
            filename = f"{self.report_dir}/false_positive_{datetime.now().strftime('%Y%m%d')}.json"
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ 误报率报表已生成: {filename}")
            return report
            
        except Exception as e:
            logger.error(f"❌ 生成误报率报表失败: {e}")
            return {"error": str(e)}
    
    def export_to_csv(self, report_data: Dict[str, Any], filename: str) -> str:
        """
        导出报表为CSV格式
        """
        try:
            csv_path = f"{self.report_dir}/{filename}.csv"
            
            with open(csv_path, 'w', newline='', encoding='utf-8-sig') as csvfile:
                writer = csv.writer(csvfile)
                
                # 写入标题
                writer.writerow([f"报表类型: {report_data.get('report_type')}"])
                writer.writerow([f"生成时间: {report_data.get('generated_at')}"])
                writer.writerow([])
                
                if 'daily_trend' in report_data:
                    writer.writerow(["日期", "平均成绩", "运动次数", "完成率%"])
                    for day in report_data['daily_trend']:
                        writer.writerow([
                            day.get('date'),
                            day.get('avg_score'),
                            day.get('total_workouts'),
                            day.get('completion_rate')
                        ])
                
                if 'user_ranking' in report_data:
                    writer.writerow([])
                    writer.writerow(["排名", "学生ID", "平均成绩", "最好成绩", "运动次数"])
                    for i, user in enumerate(report_data['user_ranking'][:20], 1):
                        writer.writerow([
                            i,
                            user.get('user_id'),
                            user.get('avg_score'),
                            user.get('best_score'),
                            user.get('workout_count')
                        ])
            
            logger.info(f"✅ CSV报表已导出: {csv_path}")
            return csv_path
            
        except Exception as e:
            logger.error(f"❌ 导出CSV失败: {e}")
            return ""
    
    def _generate_recommendations(self, trends: Dict, anomalies: List) -> List[str]:
        """生成改进建议"""
        recommendations = []
        
        overall = trends.get("overall", {})
        completion_rate = overall.get("completion_rate", 0)
        avg_score = overall.get("avg_score", 0)
        
        if completion_rate < 60:
            recommendations.append("完成率偏低，建议增加训练强度或调整目标")
        elif completion_rate > 90:
            recommendations.append("完成率很高，可以考虑提高目标个数")
        
        if avg_score < 20:
            recommendations.append("平均成绩较低，建议加强基础训练")
        
        if len(anomalies) > 5:
            recommendations.append(f"发现{len(anomalies)}条异常数据，建议复核")
        
        return recommendations
    
    def _generate_fp_recommendations(self, fp_stats: Dict) -> List[str]:
        """生成误报率改进建议"""
        recommendations = []
        
        fp_rate = fp_stats.get("false_positive_rate", 0)
        
        if fp_rate > 20:
            recommendations.append("误报率过高，建议优化计数算法")
        elif fp_rate > 10:
            recommendations.append("误报率中等，可以调整算法参数")
        elif fp_rate < 5:
            recommendations.append("误报率较低，算法表现良好")
        
        return recommendations
