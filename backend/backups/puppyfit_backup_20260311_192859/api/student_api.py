"""
学生端/家长端 API - 查看成绩
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from datetime import datetime

from database_models import db_manager

router = APIRouter(prefix="/api/student", tags=["学生/家长端"])

@router.get("/records/{user_id}")
async def get_student_records(
    user_id: str,
    limit: int = 20
):
    """
    家长查看孩子的成绩记录
    - user_id: 孩子ID（如学号）
    - limit: 返回记录数量，默认20条
    """
    try:
        # 从数据库获取成绩记录
        records = db_manager.get_user_records(user_id, limit)
        
        if not records:
            return {
                "user_id": user_id,
                "total": 0,
                "records": [],
                "message": "暂无成绩记录"
            }
        
        # 格式化返回数据
        formatted_records = []
        for r in records:
            formatted_records.append({
                "id": r['id'],
                "date": r['created_at'],
                "count": r['final_count'],
                "target": r['target_count'],
                "time": r['elapsed_time'],
                "status": "完成" if r['status'] == 'completed' else "未完成",
                "device": r['device_id']
            })
        
        # 计算统计信息
        total_counts = sum(r['final_count'] for r in records)
        avg_count = total_counts / len(records) if records else 0
        completed = len([r for r in records if r['status'] == 'completed'])
        
        return {
            "user_id": user_id,
            "total": len(records),
            "total_counts": total_counts,
            "avg_count": round(avg_count, 1),
            "completed_count": completed,
            "records": formatted_records
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")

@router.get("/records/{user_id}/latest")
async def get_latest_record(user_id: str):
    """
    获取孩子的最新一条成绩
    """
    try:
        records = db_manager.get_user_records(user_id, 1)
        
        if not records:
            return {
                "user_id": user_id,
                "has_record": False,
                "message": "暂无成绩记录"
            }
        
        r = records[0]
        return {
            "user_id": user_id,
            "has_record": True,
            "record": {
                "id": r['id'],
                "date": r['created_at'],
                "count": r['final_count'],
                "target": r['target_count'],
                "time": r['elapsed_time'],
                "status": "完成" if r['status'] == 'completed' else "未完成",
                "device": r['device_id']
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")

@router.get("/records/{user_id}/stats")
async def get_student_stats(user_id: str):
    """
    获取孩子的统计数据
    """
    try:
        records = db_manager.get_user_records(user_id, 1000)
        
        if not records:
            return {
                "user_id": user_id,
                "has_data": False,
                "message": "暂无统计数据"
            }
        
        total = len(records)
        completed = len([r for r in records if r['status'] == 'completed'])
        total_counts = sum(r['final_count'] for r in records)
        avg_count = total_counts / total if total > 0 else 0
        best_count = max((r['final_count'] for r in records), default=0)
        
        # 按月份统计
        monthly_stats = {}
        for r in records:
            month = r['created_at'][:7]  # 取 YYYY-MM
            if month not in monthly_stats:
                monthly_stats[month] = {
                    "count": 0,
                    "total": 0,
                    "avg": 0
                }
            monthly_stats[month]["count"] += 1
            monthly_stats[month]["total"] += r['final_count']
        
        for month in monthly_stats:
            monthly_stats[month]["avg"] = round(
                monthly_stats[month]["total"] / monthly_stats[month]["count"], 1
            )
        
        return {
            "user_id": user_id,
            "has_data": True,
            "total_workouts": total,
            "completed_workouts": completed,
            "total_counts": total_counts,
            "average_count": round(avg_count, 1),
            "best_count": best_count,
            "monthly_stats": monthly_stats
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"统计失败: {str(e)}")
