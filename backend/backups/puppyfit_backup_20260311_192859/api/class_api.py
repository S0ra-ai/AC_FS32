"""
班级管理 API
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from datetime import datetime

from data_model.database import get_db
from service.user_service import UserService
from database_models import db_manager
from utils.response import success, not_found, server_error

router = APIRouter(prefix="/api/admin", tags=["班级管理"])

# 模拟班级数据（实际应从数据库获取）
CLASSES = [
    {"id": 1, "name": "三年级一班", "grade": 3, "headTeacherId": 1, "studentCount": 35, "createdAt": "2024-09-01", "headTeacherName": "李老师"},
    {"id": 2, "name": "三年级二班", "grade": 3, "headTeacherId": 2, "studentCount": 32, "createdAt": "2024-09-01", "headTeacherName": "王老师"},
    {"id": 3, "name": "二年级一班", "grade": 2, "headTeacherId": 3, "studentCount": 38, "createdAt": "2024-09-01", "headTeacherName": "张老师"}
]

@router.get("/classes")
async def get_classes(
    db: AsyncSession = Depends(get_db)
):
    """获取班级列表"""
    try:
        # 这里可以从数据库获取真实数据
        return success(data={
            "total": len(CLASSES),
            "classes": CLASSES
        })
    except Exception as e:
        return server_error(message=str(e))

@router.get("/classes/{class_id}")
async def get_class_detail(
    class_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取班级详情"""
    try:
        for c in CLASSES:
            if c["id"] == class_id:
                return success(data=c)
        return not_found(message="班级不存在")
    except Exception as e:
        return server_error(message=str(e))

@router.post("/class/add")
async def add_class(
    name: str,
    grade: int,
    headTeacherId: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    """新增班级"""
    try:
        new_class = {
            "id": len(CLASSES) + 1,
            "name": name,
            "grade": grade,
            "headTeacherId": headTeacherId,
            "studentCount": 0,
            "createdAt": datetime.now().strftime("%Y-%m-%d"),
            "headTeacherName": "待分配"
        }
        CLASSES.append(new_class)
        return success(data=new_class, message="班级创建成功")
    except Exception as e:
        return server_error(message=str(e))

@router.put("/class/update")
async def update_class(
    id: int,
    name: Optional[str] = None,
    grade: Optional[int] = None,
    headTeacherId: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    """更新班级信息"""
    try:
        for c in CLASSES:
            if c["id"] == id:
                if name:
                    c["name"] = name
                if grade:
                    c["grade"] = grade
                if headTeacherId:
                    c["headTeacherId"] = headTeacherId
                return success(data=c, message="班级更新成功")
        return not_found(message="班级不存在")
    except Exception as e:
        return server_error(message=str(e))

@router.delete("/class/{class_id}")
async def delete_class(
    class_id: int,
    db: AsyncSession = Depends(get_db)
):
    """删除班级"""
    try:
        for i, c in enumerate(CLASSES):
            if c["id"] == class_id:
                deleted = CLASSES.pop(i)
                return success(data=deleted, message="班级删除成功")
        return not_found(message="班级不存在")
    except Exception as e:
        return server_error(message=str(e))

@router.get("/classes/{class_id}/students")
async def get_class_students(
    class_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取班级学生列表"""
    try:
        # 从数据库获取该班级的学生
        user_service = UserService(db)
        # 这里需要根据班级ID获取学生，暂时返回空列表
        return success(data={
            "class_id": class_id,
            "total": 0,
            "students": []
        })
    except Exception as e:
        return server_error(message=str(e))
