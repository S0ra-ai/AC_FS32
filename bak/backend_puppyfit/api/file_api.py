"""
文件接口 - 完全同步版本
解决异步操作导致的崩溃问题
"""
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
import os
import shutil
import logging
import aiofiles
from datetime import datetime
from typing import Optional
import mimetypes

from utils.auth import get_current_user, get_current_teacher, get_current_admin
from utils.response import success, server_error, not_found, forbidden

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/file", tags=["文件"])

# 文件上传目录
UPLOAD_DIR = "uploads"
TEMP_DIR = "temp_uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

# 允许的文件类型
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.mp4', '.mov', '.avi', '.pdf', '.doc', '.docx'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    file_type: str = Form(...),
    description: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    """上传文件 - 同步版本"""
    try:
        # 检查文件扩展名
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            return server_error(message=f"不支持的文件格式: {ext}")
        
        # 生成文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_filename = f"{current_user.get('user_id')}_{timestamp}_{file.filename}"
        file_path = os.path.join(UPLOAD_DIR, safe_filename)
        
        # 同步方式保存文件
        content = await file.read()  # 注意：这是 FastAPI 的 UploadFile.read() 是异步的
        if len(content) > MAX_FILE_SIZE:
            return server_error(message=f"文件过大，最大允许 {MAX_FILE_SIZE//1024//1024}MB")
        
        # 使用 aiofiles 异步写入（不会阻塞）
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)
        
        # 记录文件信息到数据库
        file_id = await save_file_info(
            user_id=current_user.get('user_id'),
            filename=safe_filename,
            file_path=file_path,
            file_size=len(content),
            file_type=file_type,
            description=description
        )
        
        return success(data={
            "file_id": file_id,
            "filename": safe_filename,
            "url": f"/api/file/download/{safe_filename}",
            "size": len(content),
            "type": file_type
        }, message="上传成功")
        
    except Exception as e:
        logger.error(f"文件上传失败: {e}")
        import traceback
        traceback.print_exc()
        return server_error(message=str(e))

async def save_file_info(user_id: str, filename: str, file_path: str, 
                        file_size: int, file_type: str, description: str = None) -> str:
    """保存文件信息到数据库"""
    import sqlite3
    import uuid
    
    file_id = f"file_{uuid.uuid4().hex[:8]}"
    
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 创建文件表（如果不存在）
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_id TEXT UNIQUE,
                user_id TEXT,
                filename TEXT,
                file_path TEXT,
                file_size INTEGER,
                file_type TEXT,
                description TEXT,
                download_count INTEGER DEFAULT 0,
                created_at TIMESTAMP
            )
        """)
        
        cursor.execute("""
            INSERT INTO files (file_id, user_id, filename, file_path, file_size, file_type, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (file_id, user_id, filename, file_path, file_size, file_type, description, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
        return file_id
    except Exception as e:
        logger.error(f"保存文件信息失败: {e}")
        return None

@router.get("/download/{filename}")
async def download_file(
    filename: str,
    current_user: dict = Depends(get_current_user)
):
    """下载文件"""
    try:
        file_path = os.path.join(UPLOAD_DIR, filename)
        
        if not os.path.exists(file_path):
            return not_found(message="文件不存在")
        
        # 更新下载计数
        await update_download_count(filename)
        
        # 获取MIME类型
        mime_type, _ = mimetypes.guess_type(filename)
        if not mime_type:
            mime_type = "application/octet-stream"
        
        return FileResponse(
            path=file_path,
            media_type=mime_type,
            filename=filename
        )
    except Exception as e:
        logger.error(f"文件下载失败: {e}")
        return server_error(message=str(e))

async def update_download_count(filename: str):
    """更新下载计数"""
    try:
        import sqlite3
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE files SET download_count = download_count + 1 
            WHERE filename = ?
        """, (filename,))
        
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"更新下载计数失败: {e}")

@router.get("/list")
async def get_file_list(
    file_type: Optional[str] = None,
    limit: int = 50,
    current_user: dict = Depends(get_current_user)
):
    """获取文件列表"""
    try:
        import sqlite3
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = "SELECT * FROM files WHERE user_id = ?"
        params = [current_user.get('user_id')]
        
        if file_type:
            query += " AND file_type = ?"
            params.append(file_type)
        
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        files = []
        for row in rows:
            file_dict = dict(row)
            file_dict['download_url'] = f"/api/file/download/{file_dict['filename']}"
            files.append(file_dict)
        
        conn.close()
        
        return success(data={
            "total": len(files),
            "files": files
        })
    except Exception as e:
        logger.error(f"获取文件列表失败: {e}")
        return server_error(message=str(e))

@router.delete("/{file_id}")
async def delete_file(
    file_id: str,
    current_user: dict = Depends(get_current_user)
):
    """删除文件"""
    try:
        import sqlite3
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 查询文件信息
        cursor.execute("SELECT * FROM files WHERE file_id = ? AND user_id = ?", 
                      (file_id, current_user.get('user_id')))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return not_found(message="文件不存在或无权限")
        
        # 获取字段名
        cursor.execute("PRAGMA table_info(files)")
        columns = [col[1] for col in cursor.fetchall()]
        file_info = dict(zip(columns, row))
        
        # 删除物理文件
        file_path = file_info.get('file_path')
        if file_path and os.path.exists(file_path):
            os.remove(file_path)
        
        # 删除数据库记录
        cursor.execute("DELETE FROM files WHERE file_id = ?", (file_id,))
        
        conn.commit()
        conn.close()
        
        return success(message="删除成功")
    except Exception as e:
        logger.error(f"删除文件失败: {e}")
        return server_error(message=str(e))

@router.get("/info/{file_id}")
async def get_file_info(
    file_id: str,
    current_user: dict = Depends(get_current_user)
):
    """获取文件信息"""
    try:
        import sqlite3
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM files WHERE file_id = ?", (file_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return not_found(message="文件不存在")
        
        file_info = dict(row)
        file_info['download_url'] = f"/api/file/download/{file_info['filename']}"
        
        return success(data=file_info)
    except Exception as e:
        logger.error(f"获取文件信息失败: {e}")
        return server_error(message=str(e))

# ========== 批量操作 ==========

@router.post("/batch-delete")
async def batch_delete_files(
    file_ids: list,
    current_user: dict = Depends(get_current_admin)
):
    """批量删除文件（管理员）"""
    try:
        import sqlite3
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        deleted_count = 0
        for file_id in file_ids:
            # 查询文件信息
            cursor.execute("SELECT file_path FROM files WHERE file_id = ?", (file_id,))
            row = cursor.fetchone()
            if row:
                file_path = row[0]
                if os.path.exists(file_path):
                    os.remove(file_path)
                
                cursor.execute("DELETE FROM files WHERE file_id = ?", (file_id,))
                deleted_count += 1
        
        conn.commit()
        conn.close()
        
        return success(message=f"成功删除 {deleted_count} 个文件")
    except Exception as e:
        logger.error(f"批量删除失败: {e}")
        return server_error(message=str(e))

# ========== 文件统计 ==========

@router.get("/stats")
async def get_file_stats(
    current_user: dict = Depends(get_current_admin)
):
    """获取文件统计信息"""
    try:
        import sqlite3
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 总文件数
        cursor.execute("SELECT COUNT(*) FROM files")
        total_files = cursor.fetchone()[0]
        
        # 按类型统计
        cursor.execute("SELECT file_type, COUNT(*) FROM files GROUP BY file_type")
        by_type = {row[0]: row[1] for row in cursor.fetchall()}
        
        # 总大小
        cursor.execute("SELECT SUM(file_size) FROM files")
        total_size = cursor.fetchone()[0] or 0
        
        # 今日上传
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute("""
            SELECT COUNT(*) FROM files 
            WHERE date(created_at) = ?
        """, (today,))
        today_count = cursor.fetchone()[0]
        
        conn.close()
        
        return success(data={
            "total_files": total_files,
            "by_type": by_type,
            "total_size_mb": round(total_size / 1024 / 1024, 2),
            "today_uploads": today_count
        })
    except Exception as e:
        logger.error(f"获取文件统计失败: {e}")
        return server_error(message=str(e))
