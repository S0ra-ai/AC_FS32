"""
文件传输API - 处理视频文件上传下载
"""
from fastapi import APIRouter, Depends, HTTPException, Query, File, UploadFile
from fastapi.responses import FileResponse
from typing import Optional
import os
import uuid
from datetime import datetime

from file_transfer.video_handler import VideoHandler
from utils.response import success, not_found, server_error

router = APIRouter(prefix="/api/files", tags=["文件传输"])

# 全局视频处理器
video_handler = VideoHandler()

# 启动工作线程
video_handler.start_worker()

# ========== 终端通知接口 ==========

@router.post("/notify")
async def notify_file_ready(
    device_id: str,
    task_id: str,
    file_name: str,
    file_size: int,
    storage_path: str
):
    """
    终端通知后端文件已就绪
    """
    try:
        # 解析文件名
        file_parts = file_name.replace('.mp4', '').split('_')
        class_name = file_parts[0] if len(file_parts) > 0 else "unknown"
        student_name = file_parts[1] if len(file_parts) > 1 else "unknown"
        count = file_parts[2] if len(file_parts) > 2 else "0"
        
        # 创建视频处理任务
        task = {
            "task_id": task_id,
            "device_id": device_id,
            "file_name": file_name,
            "remote_path": storage_path,
            "class_name": class_name,
            "student_name": student_name,
            "count": count,
            "sftp_config": {
                "host": "192.168.11.128",
                "port": 22,
                "username": "ubt18",
                "password": None
            }
        }
        
        video_handler.add_task(task)
        
        return success(data={
            "task_id": task_id,
            "action": "pull_file",
            "protocol": "sftp",
            "sftp": {
                "host": "192.168.11.128",
                "port": 22,
                "username": "ubt18",
                "path": f"/data/uploads/{file_name}"
            },
            "timestamp": datetime.utcnow().timestamp()
        }, message="文件通知已接收")
    except Exception as e:
        return server_error(message=str(e))

# ========== 视频文件接口 ==========

@router.get("/videos")
async def get_video_list(
    class_name: Optional[str] = None,
    student_name: Optional[str] = None
):
    """
    获取视频列表
    """
    try:
        videos = video_handler.get_video_list(class_name)
        
        if student_name:
            videos = [v for v in videos if v.get('student_name') == student_name]
        
        return success(data={
            "total": len(videos),
            "videos": videos
        })
    except Exception as e:
        return server_error(message=str(e))

@router.get("/videos/{file_name}/info")
async def get_video_info(file_name: str):
    """
    获取单个视频信息
    """
    try:
        info = video_handler.get_video_info(file_name)
        if not info:
            return not_found(message="视频不存在")
        return success(data=info)
    except Exception as e:
        return server_error(message=str(e))

@router.get("/videos/{file_name}/play")
async def play_video(file_name: str):
    """
    播放视频文件
    """
    try:
        info = video_handler.get_video_info(file_name)
        if not info:
            return not_found(message="视频不存在")
        
        video_path = info.get('local_path')
        if not os.path.exists(video_path):
            return not_found(message="视频文件不存在")
        
        return FileResponse(
            video_path,
            media_type="video/mp4",
            filename=file_name
        )
    except Exception as e:
        return server_error(message=str(e))

# ========== 文件上传接口（测试用） ==========

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    class_name: str = "测试班级",
    student_name: str = "测试学生",
    count: int = 30
):
    """
    上传视频文件（用于测试）
    """
    try:
        # 生成文件名
        file_ext = os.path.splitext(file.filename)[1]
        new_filename = f"{class_name}_{student_name}_{count}_{uuid.uuid4().hex[:8]}{file_ext}"
        
        # 保存文件
        file_path = f"videos/raw/{new_filename}"
        os.makedirs("videos/raw", exist_ok=True)
        
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        # 创建视频信息
        video_info = {
            "task_id": f"upload_{uuid.uuid4().hex[:8]}",
            "device_id": "web_upload",
            "file_name": new_filename,
            "local_path": file_path,
            "file_size": len(content),
            "class_name": class_name,
            "student_name": student_name,
            "count": count,
            "status": "completed",
            "created_at": datetime.utcnow().isoformat()
        }
        
        # 保存元数据
        meta_path = f"videos/processed/{new_filename}.json"
        os.makedirs("videos/processed", exist_ok=True)
        import json
        with open(meta_path, 'w', encoding='utf-8') as f:
            json.dump(video_info, f, ensure_ascii=False, indent=2)
        
        return success(data=video_info, message="上传成功")
    except Exception as e:
        return server_error(message=str(e))
