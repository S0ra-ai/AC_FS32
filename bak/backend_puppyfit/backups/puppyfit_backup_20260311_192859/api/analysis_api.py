"""
数据分析API - 误报率统计、修改频率分析
"""
from fastapi import APIRouter, Depends, Query
from typing import Optional
import logging

from utils.auth import get_current_admin, get_current_teacher
from utils.response import success, server_error
from service.analysis_service import analysis_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/analysis", tags=["数据分析"])

@router.get("/misreport-rate")
async def get_misreport_rate(
    start_date: Optional[str] = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD"),
    current_user: dict = Depends(get_current_admin)
):
    """获取误报率统计（管理员）"""
    try:
        data = analysis_service.get_misreport_rate(start_date, end_date)
        return success(data=data)
    except Exception as e:
        logger.error(f"获取误报率失败: {e}")
        return server_error(message=str(e))

@router.get("/modify-frequency")
async def get_modify_frequency(
    start_date: Optional[str] = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD"),
    current_user: dict = Depends(get_current_admin)
):
    """获取修改频率分析（管理员）"""
    try:
        data = analysis_service.get_modify_frequency(start_date, end_date)
        return success(data=data)
    except Exception as e:
        logger.error(f"获取修改频率失败: {e}")
        return server_error(message=str(e))

@router.get("/student/{student_id}/trend")
async def get_student_trend(
    student_id: str,
    days: int = Query(30, ge=1, le=365),
    current_user: dict = Depends(get_current_teacher)
):
    """获取学生成绩趋势（教师）"""
    try:
        data = analysis_service.get_student_trend(student_id, days)
        return success(data=data)
    except Exception as e:
        logger.error(f"获取学生趋势失败: {e}")
        return server_error(message=str(e))

@router.get("/class/{class_id}/performance")
async def get_class_performance(
    class_id: int,
    current_user: dict = Depends(get_current_teacher)
):
    """获取班级整体表现（教师）"""
    try:
        data = analysis_service.get_class_performance(class_id)
        return success(data=data)
    except Exception as e:
        logger.error(f"获取班级表现失败: {e}")
        return server_error(message=str(e))
