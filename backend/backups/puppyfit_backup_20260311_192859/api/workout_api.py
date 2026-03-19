"""
运动工作流 API
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import uuid

from workflow_engine.workout_flow import WorkoutFlow
from utils.response import success, server_error, not_found

router = APIRouter(prefix="/api/workout", tags=["运动工作流"])

# 全局工作流实例
workout_flow = WorkoutFlow()

class StartTaskRequest(BaseModel):
    device_id: str
    user_id: str
    duration_limit: int = 60
    target_count: int = 30

class UpdateCountRequest(BaseModel):
    count: int

@router.post("/start")
async def start_task(
    device_id: str = "puppy_001",
    user_id: str = "123456",
    duration_limit: int = 60,
    target_count: int = 30
):
    """开始新任务"""
    try:
        # 如果任务已经结束，自动重置
        if workout_flow.state_machine.current_state.value in ["finished", "aborted"]:
            workout_flow.state_machine.reset()
            workout_flow.timer.reset()
        
        task_id = f"task_{datetime.utcnow().timestamp()}"
        
        result = await workout_flow.start_task(
            task_id=task_id,
            device_id=device_id,
            user_id=user_id,
            duration_limit=duration_limit,
            target_count=target_count
        )
        
        return success(data=result, message="任务开始成功")
    except Exception as e:
        return server_error(message=str(e))

@router.post("/count")
async def update_count(count: int):
    """更新计数"""
    try:
        result = await workout_flow.update_count(count)
        return success(data=result, message="计数更新成功")
    except Exception as e:
        return server_error(message=str(e))

@router.post("/stop")
async def finish_task(reason: Optional[str] = "手动停止"):
    """结束任务"""
    try:
        result = await workout_flow.finish_task(reason)
        return success(data=result, message="任务已停止")
    except Exception as e:
        return server_error(message=str(e))

@router.get("/status")
async def get_status():
    """获取当前状态"""
    try:
        return success(data=workout_flow.get_status())
    except Exception as e:
        return server_error(message=str(e))

@router.post("/reset")
async def reset_workout():
    """重置工作流"""
    try:
        await workout_flow.reset()
        return success(message="工作流已重置")
    except Exception as e:
        return server_error(message=str(e))

@router.get("/summary")
async def get_workout_summary():
    """获取运动摘要"""
    try:
        return success(data=workout_flow.get_workout_summary())
    except Exception as e:
        return server_error(message=str(e))
