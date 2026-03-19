"""
视频管理API - 阶段二
包含：上传、列表、详情、删除、播放
"""
from fastapi import APIRouter, Depends, UploadFile, File, Form, Query, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from typing import Optional, List
import os
import uuid
import shutil
import hashlib
import logging
import sqlite3
import json
from datetime import datetime, timedelta
import subprocess
import mimetypes

from data_model.database import get_db
from utils.auth import get_current_user, get_current_teacher, get_current_admin
from utils.response import success, not_found, server_error, forbidden
import database_models

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/video", tags=["视频管理"])

# ========== 配置 ==========
VIDEO_STORAGE_PATH = "static/videos"
THUMBNAIL_PATH = "static/thumbnails"
TEMP_UPLOAD_PATH = "temp_uploads"
ALLOWED_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.webm'}
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500MB
CHUNK_SIZE = 1024 * 1024  # 1MB

# ========== 工具函数 ==========

def ensure_dirs():
    """确保目录存在"""
    os.makedirs(VIDEO_STORAGE_PATH, exist_ok=True)
    os.makedirs(THUMBNAIL_PATH, exist_ok=True)
    os.makedirs(TEMP_UPLOAD_PATH, exist_ok=True)

def get_video_duration(file_path: str) -> int:
    """获取视频时长（秒）"""
    try:
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', 
             '-of', 'default=noprint_wrappers=1:nokey=1', file_path],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0 and result.stdout.strip():
            return int(float(result.stdout.strip()))
    except Exception as e:
        logger.warning(f"获取视频时长失败: {e}")
    return 0

def generate_thumbnail(video_path: str, thumbnail_path: str, time_sec: int = 5):
    """生成视频缩略图"""
    try:
        subprocess.run(
            ['ffmpeg', '-i', video_path, '-ss', str(time_sec), '-vframes', '1', 
             '-vf', 'scale=320:240', thumbnail_path, '-y'],
            capture_output=True, timeout=10
        )
        return os.path.exists(thumbnail_path)
    except Exception as e:
        logger.warning(f"生成缩略图失败: {e}")
        return False

def calculate_md5(file_path: str) -> str:
    """计算文件MD5"""
    md5_hash = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            md5_hash.update(chunk)
    return md5_hash.hexdigest()

def get_video_info(file_path: str) -> dict:
    """获取视频信息"""
    info = {
        "size": os.path.getsize(file_path),
        "duration": get_video_duration(file_path),
        "md5": calculate_md5(file_path)
    }
    return info

def get_student_name(student_id: str) -> str:
    """获取学生姓名"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        cursor.execute("SELECT real_name FROM users WHERE user_id = ?", (student_id,))
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else "未知"
    except:
        return "未知"

# ========== 视频上传接口 ==========

@router.post("/upload")
async def upload_video(
    file: UploadFile = File(...),
    task_id: str = Form(...),
    student_id: str = Form(...),
    device_id: Optional[str] = Form(None),
    exercise_type: Optional[str] = Form(None),
    exercise_count: Optional[int] = Form(None),
    current_user: dict = Depends(get_current_teacher)
):
    """上传视频文件（教师端）"""
    try:
        ensure_dirs()
        
        # 检查文件扩展名
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            return JSONResponse(
                status_code=400,
                content={"code": 400, "message": f"不支持的文件格式: {ext}", "data": None}
            )
        
        # 生成唯一视频ID和文件名
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        video_id = f"vid_{timestamp}_{uuid.uuid4().hex[:8]}"
        safe_filename = f"{video_id}{ext}"
        file_path = os.path.join(VIDEO_STORAGE_PATH, safe_filename)
        
        # 保存文件
        file_size = 0
        with open(file_path, "wb") as buffer:
            while chunk := await file.read(CHUNK_SIZE):
                buffer.write(chunk)
                file_size += len(chunk)
        
        # 检查文件大小
        if file_size > MAX_FILE_SIZE:
            os.remove(file_path)
            return JSONResponse(
                status_code=400,
                content={"code": 400, "message": f"文件过大（超过{MAX_FILE_SIZE//1024//1024}MB）", "data": None}
            )
        
        # 获取视频信息
        video_info = get_video_info(file_path)
        
        # 生成缩略图
        thumbnail_filename = f"{video_id}.jpg"
        thumbnail_path = os.path.join(THUMBNAIL_PATH, thumbnail_filename)
        has_thumbnail = generate_thumbnail(file_path, thumbnail_path)
        
        # 获取学生姓名用于日志
        student_name = get_student_name(student_id)
        
        # 保存到数据库
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 确保表存在
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id TEXT UNIQUE,
                task_id TEXT,
                student_id TEXT,
                device_id TEXT,
                file_name TEXT,
                file_path TEXT,
                file_size INTEGER,
                duration INTEGER,
                thumbnail_path TEXT,
                checksum TEXT,
                status TEXT DEFAULT 'active',
                exercise_type TEXT,
                exercise_count INTEGER,
                created_at TIMESTAMP
            )
        """)
        
        # 插入记录
        cursor.execute("""
            INSERT INTO videos 
            (video_id, task_id, student_id, device_id, file_name, file_path, 
             file_size, duration, thumbnail_path, checksum, exercise_type, 
             exercise_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            video_id, task_id, student_id, device_id, file.filename, file_path,
            video_info['size'], video_info['duration'], thumbnail_path if has_thumbnail else None,
            video_info['md5'], exercise_type, exercise_count, datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
        
        # 记录审计日志
        try:
            audit_conn = sqlite3.connect('audit_logs.db')
            audit_cursor = audit_conn.cursor()
            audit_cursor.execute("""
                INSERT INTO audit_logs 
                (operator_name, action_type, target_type, target_id, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                current_user.get("name", "教师"),
                "上传视频",
                "video",
                video_id,
                f"学生: {student_name}, 文件: {file.filename}, 大小: {video_info['size']//1024//1024}MB",
                datetime.now().isoformat()
            ))
            audit_conn.commit()
            audit_conn.close()
        except:
            pass
        
        return success(data={
            "video_id": video_id,
            "url": f"/static/videos/{safe_filename}",
            "thumbnail": f"/static/thumbnails/{thumbnail_filename}" if has_thumbnail else None,
            "size": video_info['size'],
            "duration": video_info['duration'],
            "file_name": file.filename
        }, message="上传成功")
        
    except Exception as e:
        logger.error(f"视频上传失败: {e}")
        return server_error(message=str(e))

# ========== 视频列表接口 ==========

@router.get("/list")
async def get_videos(
    student_id: Optional[str] = Query(None, description="筛选学生ID"),
    task_id: Optional[str] = Query(None, description="筛选任务ID"),
    start_date: Optional[str] = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD"),
    exercise_type: Optional[str] = Query(None, description="运动类型"),
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    current_user: dict = Depends(get_current_user)
):
    """获取视频列表（分页）"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 构建查询条件
        conditions = ["1=1"]
        params = []
        
        if student_id:
            conditions.append("student_id = ?")
            params.append(student_id)
        if task_id:
            conditions.append("task_id = ?")
            params.append(task_id)
        if exercise_type:
            conditions.append("exercise_type = ?")
            params.append(exercise_type)
        if start_date:
            conditions.append("date(created_at) >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("date(created_at) <= ?")
            params.append(end_date)
        
        # 只显示active状态的视频
        conditions.append("status = 'active'")
        
        where_clause = " AND ".join(conditions)
        
        # 查询总数
        cursor.execute(f"SELECT COUNT(*) as count FROM videos WHERE {where_clause}", params)
        total = cursor.fetchone()['count']
        
        # 查询分页数据
        query = f"""
            SELECT * FROM videos 
            WHERE {where_clause} 
            ORDER BY created_at DESC 
            LIMIT ? OFFSET ?
        """
        page_params = params + [limit, (page - 1) * limit]
        cursor.execute(query, page_params)
        rows = cursor.fetchall()
        
        # 构建返回数据
        videos = []
        for row in rows:
            video = dict(row)
            
            # 获取学生姓名
            student_name = get_student_name(video['student_id'])
            
            # 生成访问URL
            file_name = os.path.basename(video['file_path'])
            video['url'] = f"/static/videos/{file_name}"
            video['student_name'] = student_name
            
            # 缩略图URL
            if video['thumbnail_path'] and os.path.exists(video['thumbnail_path']):
                thumb_name = os.path.basename(video['thumbnail_path'])
                video['thumbnail'] = f"/static/thumbnails/{thumb_name}"
            else:
                video['thumbnail'] = None
            
            # 格式化时间
            video['created_at'] = video['created_at']
            
            videos.append(video)
        
        conn.close()
        
        return success(data={
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": (total + limit - 1) // limit,
            "videos": videos
        })
        
    except Exception as e:
        logger.error(f"获取视频列表失败: {e}")
        return server_error(message=str(e))

# ========== 获取单个视频信息 ==========

@router.get("/{video_id}")
async def get_video(
    video_id: str,
    current_user: dict = Depends(get_current_user)
):
    """获取单个视频详细信息"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM videos WHERE video_id = ?", (video_id,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return not_found(message="视频不存在")
        
        video = dict(row)
        
        # 获取学生姓名
        student_name = get_student_name(video['student_id'])
        
        # 生成访问URL
        file_name = os.path.basename(video['file_path'])
        video['url'] = f"/static/videos/{file_name}"
        video['student_name'] = student_name
        
        # 缩略图URL
        if video['thumbnail_path'] and os.path.exists(video['thumbnail_path']):
            thumb_name = os.path.basename(video['thumbnail_path'])
            video['thumbnail'] = f"/static/thumbnails/{thumb_name}"
        
        conn.close()
        
        return success(data=video)
        
    except Exception as e:
        logger.error(f"获取视频信息失败: {e}")
        return server_error(message=str(e))

# ========== 播放视频（直接返回文件）==========

@router.get("/play/{video_id}")
async def play_video(
    video_id: str,
    current_user: dict = Depends(get_current_user)
):
    """播放视频（返回视频文件流）"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("SELECT file_path FROM videos WHERE video_id = ?", (video_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return not_found(message="视频不存在")
        
        file_path = row[0]
        
        if not os.path.exists(file_path):
            return not_found(message="视频文件不存在")
        
        # 获取MIME类型
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            mime_type = "video/mp4"
        
        return FileResponse(
            path=file_path,
            media_type=mime_type,
            filename=os.path.basename(file_path)
        )
        
    except Exception as e:
        logger.error(f"播放视频失败: {e}")
        return server_error(message=str(e))

# ========== 下载视频 ==========

@router.get("/download/{video_id}")
async def download_video(
    video_id: str,
    current_user: dict = Depends(get_current_teacher)
):
    """下载视频（仅教师和管理员）"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("SELECT file_path, file_name FROM videos WHERE video_id = ?", (video_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return not_found(message="视频不存在")
        
        file_path = row[0]
        file_name = row[1]
        
        if not os.path.exists(file_path):
            return not_found(message="视频文件不存在")
        
        return FileResponse(
            path=file_path,
            media_type="application/octet-stream",
            filename=file_name
        )
        
    except Exception as e:
        logger.error(f"下载视频失败: {e}")
        return server_error(message=str(e))

# ========== 删除视频 ==========

@router.delete("/{video_id}")
async def delete_video(
    video_id: str,
    current_user: dict = Depends(get_current_admin)
):
    """删除视频（仅管理员）"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 查询视频信息
        cursor.execute("SELECT file_path, thumbnail_path, student_id FROM videos WHERE video_id = ?", (video_id,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return not_found(message="视频不存在")
        
        file_path = row[0]
        thumbnail_path = row[1]
        student_id = row[2]
        
        # 获取学生姓名
        student_name = get_student_name(student_id)
        
        # 删除物理文件
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"删除视频文件: {file_path}")
        
        if thumbnail_path and os.path.exists(thumbnail_path):
            os.remove(thumbnail_path)
            logger.info(f"删除缩略图: {thumbnail_path}")
        
        # 软删除（标记为deleted）或硬删除
        cursor.execute("UPDATE videos SET status = 'deleted' WHERE video_id = ?", (video_id,))
        # 或者硬删除：
        # cursor.execute("DELETE FROM videos WHERE video_id = ?", (video_id,))
        
        conn.commit()
        conn.close()
        
        # 记录审计日志
        try:
            audit_conn = sqlite3.connect('audit_logs.db')
            audit_cursor = audit_conn.cursor()
            audit_cursor.execute("""
                INSERT INTO audit_logs 
                (operator_name, action_type, target_type, target_id, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                current_user.get("name", "管理员"),
                "删除视频",
                "video",
                video_id,
                f"学生: {student_name}",
                datetime.now().isoformat()
            ))
            audit_conn.commit()
            audit_conn.close()
        except:
            pass
        
        return success(message="删除成功")
        
    except Exception as e:
        logger.error(f"删除视频失败: {e}")
        return server_error(message=str(e))

# ========== 批量删除视频 ==========

@router.post("/batch-delete")
async def batch_delete_videos(
    video_ids: List[str],
    current_user: dict = Depends(get_current_admin)
):
    """批量删除视频（仅管理员）"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        deleted_count = 0
        for video_id in video_ids:
            # 查询视频信息
            cursor.execute("SELECT file_path, thumbnail_path FROM videos WHERE video_id = ?", (video_id,))
            row = cursor.fetchone()
            
            if row:
                file_path = row[0]
                thumbnail_path = row[1]
                
                # 删除物理文件
                if os.path.exists(file_path):
                    os.remove(file_path)
                if thumbnail_path and os.path.exists(thumbnail_path):
                    os.remove(thumbnail_path)
                
                # 软删除
                cursor.execute("UPDATE videos SET status = 'deleted' WHERE video_id = ?", (video_id,))
                deleted_count += 1
        
        conn.commit()
        conn.close()
        
        return success(message=f"成功删除 {deleted_count} 个视频")
        
    except Exception as e:
        logger.error(f"批量删除视频失败: {e}")
        return server_error(message=str(e))

# ========== 获取视频统计信息 ==========

@router.get("/stats/overview")
async def get_video_stats(
    student_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: dict = Depends(get_current_teacher)
):
    """获取视频统计信息"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 构建查询条件
        conditions = ["status = 'active'"]
        params = []
        
        if student_id:
            conditions.append("student_id = ?")
            params.append(student_id)
        if start_date:
            conditions.append("date(created_at) >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("date(created_at) <= ?")
            params.append(end_date)
        
        where_clause = " AND ".join(conditions)
        
        # 统计总数
        cursor.execute(f"SELECT COUNT(*) FROM videos WHERE {where_clause}", params)
        total_videos = cursor.fetchone()[0]
        
        # 统计总大小
        cursor.execute(f"SELECT SUM(file_size) FROM videos WHERE {where_clause}", params)
        total_size = cursor.fetchone()[0] or 0
        
        # 统计总时长
        cursor.execute(f"SELECT SUM(duration) FROM videos WHERE {where_clause}", params)
        total_duration = cursor.fetchone()[0] or 0
        
        # 按运动类型统计
        cursor.execute(f"""
            SELECT exercise_type, COUNT(*) as count, SUM(file_size) as size
            FROM videos 
            WHERE {where_clause}
            GROUP BY exercise_type
        """, params)
        by_type = []
        for row in cursor.fetchall():
            by_type.append({
                "type": row[0] or "未知",
                "count": row[1],
                "size": row[2] or 0
            })
        
        conn.close()
        
        return success(data={
            "total_videos": total_videos,
            "total_size": total_size,
            "total_size_mb": round(total_size / 1024 / 1024, 2),
            "total_duration": total_duration,
            "total_duration_min": round(total_duration / 60, 2),
            "by_exercise_type": by_type
        })
        
    except Exception as e:
        logger.error(f"获取视频统计失败: {e}")
        return server_error(message=str(e))
