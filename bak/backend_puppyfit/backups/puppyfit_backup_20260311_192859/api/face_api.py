"""
人脸识别API - 接收终端人脸识别结果，视频自动命名
"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from typing import Optional, List, Dict
import logging
import sqlite3
from datetime import datetime

from utils.auth import get_current_user, get_current_teacher, get_current_admin
from utils.response import success, server_error, not_found
from service.face_service import face_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/face", tags=["人脸识别"])

# ========== 请求模型 ==========

class FaceInfo(BaseModel):
    """人脸信息"""
    student_id: str
    student_name: str
    confidence: float
    bbox: List[int]  # [x1, y1, x2, y2]
    index: Optional[int] = 0

class FaceRecognitionRequest(BaseModel):
    """人脸识别结果上报"""
    device_id: str
    task_id: str
    image_id: str
    timestamp: Optional[str] = None
    faces: List[FaceInfo]

class VideoNamingRequest(BaseModel):
    """视频命名请求"""
    video_id: str
    student_id: str
    exercise_count: int
    task_id: Optional[str] = None

class BatchFaceRecognitionRequest(BaseModel):
    """批量人脸识别结果上报"""
    device_id: str
    task_id: str
    recognitions: List[FaceRecognitionRequest]

# ========== 人脸识别结果上报 ==========

@router.post("/recognize")
async def recognize_face(
    request: FaceRecognitionRequest,
    current_user: dict = Depends(get_current_user)
):
    """接收终端人脸识别结果"""
    try:
        logger.info(f"👤 收到人脸识别结果: 设备={request.device_id}, 任务={request.task_id}, 人脸数={len(request.faces)}")
        
        # 如果没有timestamp，设置当前时间
        if not request.timestamp:
            request.timestamp = datetime.now().isoformat()
        
        # 转换为字典
        data = {
            "device_id": request.device_id,
            "task_id": request.task_id,
            "image_id": request.image_id,
            "timestamp": request.timestamp,
            "faces": [{
                "student_id": f.student_id,
                "student_name": f.student_name,
                "confidence": f.confidence,
                "bbox": f.bbox,
                "index": f.index
            } for f in request.faces]
        }
        
        recognition_id = face_service.save_recognition(
            device_id=request.device_id,
            task_id=request.task_id,
            data=data
        )
        
        if recognition_id:
            # 如果有高置信度的人脸，更新当前识别缓存
            if request.faces:
                best_face = max(request.faces, key=lambda x: x.confidence)
                
                return success(data={
                    "recognition_id": recognition_id,
                    "device_id": request.device_id,
                    "recognized_student": {
                        "student_id": best_face.student_id,
                        "student_name": best_face.student_name,
                        "confidence": best_face.confidence
                    },
                    "face_count": len(request.faces)
                }, message="人脸识别成功")
            else:
                return success(message="未识别到人脸", data={
                    "recognition_id": recognition_id,
                    "face_count": 0
                })
        else:
            return server_error(message="人脸识别结果保存失败")
    except Exception as e:
        logger.error(f"❌ 处理人脸识别失败: {e}")
        return server_error(message=str(e))

# ========== 获取当前识别到的人脸 ==========

@router.get("/current/{device_id}")
async def get_current_face(
    device_id: str,
    current_user: dict = Depends(get_current_teacher)
):
    """获取设备当前识别到的人脸"""
    try:
        face = face_service.get_current_face(device_id)
        if face:
            return success(data=face)
        else:
            return not_found(message="当前未识别到人脸")
    except Exception as e:
        logger.error(f"❌ 获取当前人脸失败: {e}")
        return server_error(message=str(e))

# ========== 获取识别历史 ==========

@router.get("/history")
async def get_recognition_history(
    device_id: Optional[str] = Query(None, description="设备ID"),
    task_id: Optional[str] = Query(None, description="任务ID"),
    student_id: Optional[str] = Query(None, description="学生ID"),
    limit: int = Query(100, ge=1, le=1000),
    current_user: dict = Depends(get_current_teacher)
):
    """获取人脸识别历史"""
    try:
        history = face_service.get_recognition_history(
            device_id=device_id,
            task_id=task_id,
            student_id=student_id,
            limit=limit
        )
        
        return success(data={
            "total": len(history),
            "records": history
        })
    except Exception as e:
        logger.error(f"❌ 获取识别历史失败: {e}")
        return server_error(message=str(e))

# ========== 获取学生识别统计 ==========

@router.get("/stats/{student_id}")
async def get_student_stats(
    student_id: str,
    days: int = Query(30, ge=1, le=365),
    current_user: dict = Depends(get_current_teacher)
):
    """获取学生识别统计"""
    try:
        stats = face_service.get_student_stats(student_id, days)
        return success(data=stats)
    except Exception as e:
        logger.error(f"❌ 获取学生统计失败: {e}")
        return server_error(message=str(e))

# ========== 视频自动命名 ==========

@router.post("/video/name")
async def generate_video_name(
    request: VideoNamingRequest,
    current_user: dict = Depends(get_current_teacher)
):
    """根据人脸识别结果生成视频名称（班级_姓名_次数）"""
    try:
        logger.info(f"🎬 视频命名请求: video_id={request.video_id}, student_id={request.student_id}, count={request.exercise_count}")
        
        # 生成新名称
        new_name = face_service.generate_video_name(
            video_id=request.video_id,
            student_id=request.student_id,
            exercise_count=request.exercise_count,
            task_id=request.task_id
        )
        
        # 更新数据库中的视频名称
        update_result = face_service.update_video_name_in_db(
            video_id=request.video_id,
            new_name=new_name
        )
        
        if update_result:
            return success(data={
                "video_id": request.video_id,
                "generated_name": new_name,
                "student_id": request.student_id,
                "exercise_count": request.exercise_count,
                "task_id": request.task_id
            }, message="视频命名成功")
        else:
            return server_error(message="视频命名失败（文件更新失败）")
    except Exception as e:
        logger.error(f"❌ 视频命名失败: {e}")
        return server_error(message=str(e))

# ========== 获取视频命名记录 ==========

@router.get("/video/names")
async def get_video_naming_history(
    video_id: Optional[str] = Query(None, description="视频ID"),
    student_id: Optional[str] = Query(None, description="学生ID"),
    limit: int = Query(100, ge=1, le=1000),
    current_user: dict = Depends(get_current_teacher)
):
    """获取视频命名历史"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = "SELECT * FROM video_naming WHERE 1=1"
        params = []
        
        if video_id:
            query += " AND video_id = ?"
            params.append(video_id)
        if student_id:
            query += " AND student_id = ?"
            params.append(student_id)
        
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        history = [dict(row) for row in rows]
        conn.close()
        
        return success(data={
            "total": len(history),
            "records": history
        })
    except Exception as e:
        logger.error(f"❌ 获取视频命名历史失败: {e}")
        return server_error(message=str(e))

# ========== 批量识别结果上报 ==========

@router.post("/recognize/batch")
async def batch_recognize_faces(
    request: BatchFaceRecognitionRequest,
    current_user: dict = Depends(get_current_user)
):
    """批量接收人脸识别结果"""
    try:
        logger.info(f"📦 收到批量人脸识别: 设备={request.device_id}, 任务={request.task_id}, 数量={len(request.recognitions)}")
        
        success_count = 0
        results = []
        
        for rec in request.recognitions:
            data = {
                "device_id": rec.device_id,
                "task_id": rec.task_id,
                "image_id": rec.image_id,
                "timestamp": rec.timestamp or datetime.now().isoformat(),
                "faces": [{
                    "student_id": f.student_id,
                    "student_name": f.student_name,
                    "confidence": f.confidence,
                    "bbox": f.bbox,
                    "index": f.index
                } for f in rec.faces]
            }
            
            recognition_id = face_service.save_recognition(
                device_id=rec.device_id,
                task_id=rec.task_id,
                data=data
            )
            
            if recognition_id:
                success_count += 1
                results.append({
                    "image_id": rec.image_id,
                    "recognition_id": recognition_id,
                    "face_count": len(rec.faces)
                })
        
        return success(data={
            "total": len(request.recognitions),
            "success": success_count,
            "failed": len(request.recognitions) - success_count,
            "results": results
        }, message=f"批量处理成功 {success_count}/{len(request.recognitions)}")
    except Exception as e:
        logger.error(f"❌ 批量人脸识别失败: {e}")
        return server_error(message=str(e))

# ========== 删除识别记录 ==========

@router.delete("/record/{recognition_id}")
async def delete_recognition(
    recognition_id: str,
    current_user: dict = Depends(get_current_admin)
):
    """删除人脸识别记录（仅管理员）"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM face_recognition WHERE recognition_id = ?", (recognition_id,))
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        
        if deleted > 0:
            return success(message="删除成功")
        else:
            return not_found(message="记录不存在")
    except Exception as e:
        logger.error(f"❌ 删除记录失败: {e}")
        return server_error(message=str(e))

# ========== 获取今日识别统计 ==========

@router.get("/stats/today")
async def get_today_stats(
    current_user: dict = Depends(get_current_admin)
):
    """获取今日识别统计"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        today = datetime.now().strftime('%Y-%m-%d')
        
        # 今日总识别次数
        cursor.execute("""
            SELECT COUNT(*) FROM face_recognition 
            WHERE date(timestamp) = ?
        """, (today,))
        total_today = cursor.fetchone()[0] or 0
        
        # 今日识别到的学生数
        cursor.execute("""
            SELECT COUNT(DISTINCT student_id) FROM face_recognition 
            WHERE date(timestamp) = ? AND student_id != ''
        """, (today,))
        unique_students = cursor.fetchone()[0] or 0
        
        # 各设备识别次数
        cursor.execute("""
            SELECT device_id, COUNT(*) as count 
            FROM face_recognition 
            WHERE date(timestamp) = ?
            GROUP BY device_id
            ORDER BY count DESC
        """, (today,))
        devices = [{"device_id": row[0], "count": row[1]} for row in cursor.fetchall()]
        
        conn.close()
        
        return success(data={
            "date": today,
            "total_recognitions": total_today,
            "unique_students": unique_students,
            "devices": devices
        })
    except Exception as e:
        logger.error(f"❌ 获取今日统计失败: {e}")
        return server_error(message=str(e))
