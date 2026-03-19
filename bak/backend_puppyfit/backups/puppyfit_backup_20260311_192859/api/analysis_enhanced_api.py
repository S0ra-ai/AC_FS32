"""
数据分析增强API - 教师行为分析、学生趋势预测、班级排名、报表导出
"""
from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import FileResponse
from typing import Optional
import logging
import os

from utils.auth import get_current_admin, get_current_teacher
from utils.response import success, server_error, not_found
from service.analysis_enhanced import analysis_enhanced

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/analysis", tags=["数据分析增强"])

# ========== 教师行为分析 ==========

@router.get("/teacher/behavior")
async def get_teacher_behavior(
    teacher_id: Optional[str] = Query(None, description="教师ID"),
    days: int = Query(30, ge=1, le=365),
    current_user: dict = Depends(get_current_admin)
):
    """获取教师行为分析"""
    try:
        data = analysis_enhanced.analyze_teacher_behavior(teacher_id, days)
        return success(data=data)
    except Exception as e:
        logger.error(f"❌ 获取教师行为分析失败: {e}")
        return server_error(message=str(e))

@router.get("/teacher/heatmap")
async def get_teacher_heatmap(
    teacher_id: Optional[str] = Query(None, description="教师ID"),
    days: int = Query(30, ge=1, le=365),
    current_user: dict = Depends(get_current_admin)
):
    """获取教师行为热力图"""
    try:
        data = analysis_enhanced.get_teacher_heatmap(teacher_id, days)
        return success(data=data)
    except Exception as e:
        logger.error(f"❌ 获取热力图失败: {e}")
        return server_error(message=str(e))

# ========== 学生趋势预测 ==========

@router.get("/student/{student_id}/trend")
async def get_student_trend(
    student_id: str,
    days: int = Query(90, ge=7, le=365),
    current_user: dict = Depends(get_current_teacher)
):
    """获取学生成绩趋势和预测"""
    try:
        data = analysis_enhanced.analyze_student_trend(student_id, days)
        return success(data=data)
    except Exception as e:
        logger.error(f"❌ 获取学生趋势失败: {e}")
        return server_error(message=str(e))

# ========== 班级排名 ==========

@router.get("/class/ranking")
async def get_class_ranking(
    date: Optional[str] = Query(None, description="日期 YYYY-MM-DD"),
    current_user: dict = Depends(get_current_teacher)
):
    """获取班级排名"""
    try:
        from datetime import datetime
        data = analysis_enhanced.get_class_ranking(date)
        return success(data={
            "date": date or datetime.now().strftime('%Y-%m-%d'),
            "total": len(data),
            "rankings": data
        })
    except Exception as e:
        logger.error(f"❌ 获取班级排名失败: {e}")
        return server_error(message=str(e))

@router.get("/class/{class_id}/trend")
async def get_class_trend(
    class_id: int,
    days: int = Query(30, ge=7, le=365),
    current_user: dict = Depends(get_current_teacher)
):
    """获取班级成绩趋势"""
    try:
        data = analysis_enhanced.get_class_trend(class_id, days)
        return success(data=data)
    except Exception as e:
        logger.error(f"❌ 获取班级趋势失败: {e}")
        return server_error(message=str(e))

# ========== 报表导出 ==========

@router.post("/export/student/{student_id}")
async def export_student_report(
    student_id: str,
    format: str = Query("csv", regex="^(csv)$"),
    current_user: dict = Depends(get_current_teacher)
):
    """导出学生成绩报告"""
    try:
        result = analysis_enhanced.export_student_report(student_id, format)
        if result:
            return success(data=result)
        else:
            return server_error(message="导出失败")
    except Exception as e:
        logger.error(f"❌ 导出学生报告失败: {e}")
        return server_error(message=str(e))

@router.post("/export/class/{class_id}")
async def export_class_report(
    class_id: int,
    format: str = Query("csv", regex="^(csv)$"),
    current_user: dict = Depends(get_current_teacher)
):
    """导出班级成绩报告"""
    try:
        result = analysis_enhanced.export_class_report(class_id, format)
        if result:
            return success(data=result)
        else:
            return server_error(message="导出失败")
    except Exception as e:
        logger.error(f"❌ 导出班级报告失败: {e}")
        return server_error(message=str(e))

# ========== 下载报表 ==========

@router.get("/download/{filename}")
async def download_report(
    filename: str,
    current_user: dict = Depends(get_current_teacher)
):
    """下载生成的报表文件"""
    try:
        filepath = os.path.join("reports", filename)
        if not os.path.exists(filepath):
            return not_found(message="文件不存在")
        
        return FileResponse(
            path=filepath,
            filename=filename,
            media_type="text/csv"
        )
    except Exception as e:
        logger.error(f"❌ 下载文件失败: {e}")
        return server_error(message=str(e))

# ========== 报表历史 ==========

@router.get("/report/history")
async def get_report_history(
    report_type: Optional[str] = Query(None, regex="^(student|class|weekly|monthly)?$"),
    limit: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_admin)
):
    """获取报表生成历史"""
    try:
        data = analysis_enhanced.get_report_history(report_type, limit)
        return success(data={
            "total": len(data),
            "history": data
        })
    except Exception as e:
        logger.error(f"❌ 获取报表历史失败: {e}")
        return server_error(message=str(e))

# ========== 综合统计看板 ==========

@router.get("/dashboard")
async def get_analysis_dashboard(
    current_user: dict = Depends(get_current_admin)
):
    """获取分析看板数据"""
    try:
        # 教师行为统计
        teacher_stats = analysis_enhanced.analyze_teacher_behavior(days=7)
        
        # 班级排名
        class_ranking = analysis_enhanced.get_class_ranking()
        
        # 报表历史
        report_history = analysis_enhanced.get_report_history(limit=5)
        
        return success(data={
            "teacher_stats": {
                "total_actions": teacher_stats.get("total_actions", 0),
                "by_action_type": teacher_stats.get("by_action_type", {}),
                "heatmap": analysis_enhanced.get_teacher_heatmap(days=7)
            },
            "class_ranking": class_ranking[:5] if class_ranking else [],
            "recent_reports": report_history
        })
    except Exception as e:
        logger.error(f"❌ 获取看板数据失败: {e}")
        return server_error(message=str(e))
