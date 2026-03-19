"""
运动工作流API - 完全同步版本
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List
import logging
import sqlite3
from datetime import datetime

from utils.auth import get_current_user, get_current_teacher
from utils.response import success, not_found, server_error, forbidden
from workflow_engine.workout_flow import WorkoutFlow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/workout", tags=["运动工作流"])

# 创建全局工作流实例
workout_flow = WorkoutFlow()

# ========== 请求模型 ==========

class StartWorkoutRequest(BaseModel):
    """开始运动请求"""
    device_id: str
    user_id: str
    task_id: Optional[str] = None
    target_count: int = 30
    duration_limit: int = 60

class CountUpdateRequest(BaseModel):
    """计数更新请求"""
    count: int
    task_id: Optional[str] = None

# ========== 工作流接口 ==========

@router.post("/start")
async def start_workout(
    request: StartWorkoutRequest,
    current_user: dict = Depends(get_current_user)
):
    """开始新的运动任务"""
    try:
        logger.info(f"开始运动任务: device={request.device_id}, user={request.user_id}")
        
        result = workout_flow.start_task(
            device_id=request.device_id,
            user_id=request.user_id,
            task_id=request.task_id,
            target_count=request.target_count,
            duration_limit=request.duration_limit
        )
        
        if result:
            return success(data=result, message="运动任务已开始")
        else:
            return server_error(message="开始运动任务失败")
            
    except Exception as e:
        logger.error(f"开始运动任务失败: {e}")
        return server_error(message=str(e))

@router.post("/count")
async def update_count(
    request: CountUpdateRequest,
    current_user: dict = Depends(get_current_user)
):
    """更新仰卧起坐计数"""
    try:
        logger.info(f"更新计数: {request.count}")
        
        result = workout_flow.update_count(
            count=request.count,
            task_id=request.task_id
        )
        
        if result:
            return success(data=result, message="计数更新成功")
        else:
            return server_error(message="计数更新失败")
            
    except Exception as e:
        logger.error(f"更新计数失败: {e}")
        return server_error(message=str(e))

@router.post("/stop")
async def stop_workout(
    task_id: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """手动停止当前任务"""
    try:
        logger.info(f"停止运动任务: {task_id or 'current'}")
        
        result = workout_flow.stop_task(task_id)
        
        if result:
            return success(message="运动任务已停止")
        else:
            return server_error(message="停止运动任务失败")
            
    except Exception as e:
        logger.error(f"停止运动任务失败: {e}")
        return server_error(message=str(e))

@router.get("/status")
async def get_workout_status(
    task_id: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """获取当前工作流状态"""
    try:
        status = workout_flow.get_status(task_id)
        
        if status:
            return success(data=status)
        else:
            return not_found(message="任务不存在")
            
    except Exception as e:
        logger.error(f"获取工作流状态失败: {e}")
        return server_error(message=str(e))

# ========== 历史记录接口 ==========

@router.get("/records")
async def get_all_records(
    limit: int = 100,
    current_user: dict = Depends(get_current_teacher)
):
    """获取所有成绩记录"""
    try:
        conn = sqlite3.connect('workout_records.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM workout_records 
            ORDER BY created_at DESC 
            LIMIT ?
        """, (limit,))
        
        rows = cursor.fetchall()
        records = [dict(row) for row in rows]
        conn.close()
        
        return success(data={
            "total": len(records),
            "records": records
        })
        
    except Exception as e:
        logger.error(f"获取成绩记录失败: {e}")
        return server_error(message=str(e))

@router.get("/records/user/{user_id}")
async def get_user_records(
    user_id: str,
    limit: int = 50,
    current_user: dict = Depends(get_current_user)
):
    """获取指定用户的成绩记录"""
    try:
        conn = sqlite3.connect('workout_records.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM workout_records 
            WHERE user_id = ? 
            ORDER BY created_at DESC 
            LIMIT ?
        """, (user_id, limit))
        
        rows = cursor.fetchall()
        records = [dict(row) for row in rows]
        conn.close()
        
        return success(data={
            "user_id": user_id,
            "total": len(records),
            "records": records
        })
        
    except Exception as e:
        logger.error(f"获取用户成绩失败: {e}")
        return server_error(message=str(e))

@router.get("/records/latest")
async def get_latest_record(
    current_user: dict = Depends(get_current_user)
):
    """获取最新的一条成绩记录"""
    try:
        conn = sqlite3.connect('workout_records.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM workout_records 
            ORDER BY created_at DESC 
            LIMIT 1
        """)
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return success(data=dict(row))
        else:
            return not_found(message="暂无记录")
            
    except Exception as e:
        logger.error(f"获取最新记录失败: {e}")
        return server_error(message=str(e))

@router.get("/records/stats/{user_id}")
async def get_user_stats(
    user_id: str,
    current_user: dict = Depends(get_current_user)
):
    """获取用户统计信息"""
    try:
        conn = sqlite3.connect('workout_records.db')
        cursor = conn.cursor()
        
        # 总次数
        cursor.execute("SELECT COUNT(*) FROM workout_records WHERE user_id = ?", (user_id,))
        total_count = cursor.fetchone()[0]
        
        # 平均分
        cursor.execute("SELECT AVG(final_count) FROM workout_records WHERE user_id = ?", (user_id,))
        avg_score = cursor.fetchone()[0] or 0
        
        # 最高分
        cursor.execute("SELECT MAX(final_count) FROM workout_records WHERE user_id = ?", (user_id,))
        max_score = cursor.fetchone()[0] or 0
        
        # 最近一次
        cursor.execute("""
            SELECT final_count, created_at FROM workout_records 
            WHERE user_id = ? 
            ORDER BY created_at DESC 
            LIMIT 1
        """, (user_id,))
        last_row = cursor.fetchone()
        
        conn.close()
        
        return success(data={
            "user_id": user_id,
            "total_workouts": total_count,
            "avg_score": round(avg_score, 1),
            "max_score": max_score,
            "last_score": last_row[0] if last_row else 0,
            "last_date": last_row[1] if last_row else None
        })
        
    except Exception as e:
        logger.error(f"获取用户统计失败: {e}")
        return server_error(message=str(e))
