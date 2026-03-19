"""
运动项目管理 API
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import logging
import sys

from utils.response import success, not_found, server_error
from utils.auth import get_current_user, get_current_admin

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["运动项目管理"])

# ========== 请求模型 ==========

class AddExerciseTypeRequest(BaseModel):
    """新增运动项目请求"""
    name: str
    unit: str
    description: Optional[str] = None

class UpdateExerciseTypeRequest(BaseModel):
    """更新运动项目请求"""
    id: int
    name: Optional[str] = None
    unit: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None

# 模拟运动项目数据
EXERCISES = [
    {"id": 1, "name": "跳绳", "unit": "个", "description": "单摇跳绳计数", "status": "active"},
    {"id": 2, "name": "仰卧起坐", "unit": "个", "description": "标准仰卧起坐", "status": "active"},
    {"id": 3, "name": "跑步", "unit": "米", "description": "耐力跑", "status": "active"},
    {"id": 4, "name": "引体向上", "unit": "个", "description": "标准引体向上", "status": "inactive"},
    {"id": 5, "name": "俯卧撑", "unit": "个", "description": "标准俯卧撑", "status": "active"}
]

@router.get("/test")
async def test_endpoint():
    """测试接口"""
    print("\n" + "="*50)
    print("✅ 测试接口被调用")
    print("="*50)
    sys.stdout.flush()
    return {
        "code": 200,
        "message": "test ok",
        "data": {"test": "success"}
    }

@router.get("/exercise-types")
async def get_exercise_types(
    current_user: dict = Depends(get_current_user)  # 重要：使用 get_current_user，不是 get_current_admin
):
    """获取运动项目列表（教师和管理员可用）"""
    print("\n" + "="*60)
    print("🏋️ 运动项目接口被调用")
    print("="*60)
    print(f"📋 current_user: {current_user}")
    sys.stdout.flush()
    
    try:
        # 如果认证失败
        if not current_user:
            print("❌ 用户未认证")
            sys.stdout.flush()
            return {"detail": "未授权"}
        
        # 获取用户角色
        role = current_user.get("role")
        print(f"👤 用户角色: {role}")
        sys.stdout.flush()
        
        # 教师和管理员都可以访问
        allowed_roles = ["teacher", "admin"]
        print(f"✅ 允许的角色: {allowed_roles}")
        print(f"✅ 角色是否在允许列表中: {role in allowed_roles}")
        sys.stdout.flush()
        
        if role in allowed_roles:
            print(f"✅ 角色验证通过: {role}")
            print(f"📊 返回数据: 共 {len(EXERCISES)} 个项目")
            sys.stdout.flush()
            
            response_data = {
                "total": len(EXERCISES),
                "exercises": EXERCISES
            }
            
            print(f"📦 响应数据: {response_data}")
            print("="*60)
            sys.stdout.flush()
            
            return success(data=response_data)
        else:
            print(f"❌ 角色验证失败: {role}")
            print(f"❌ 允许的角色: {allowed_roles}")
            print("="*60)
            sys.stdout.flush()
            return {"detail": "权限不足"}
            
    except Exception as e:
        print(f"❌ 异常: {e}")
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        logger.error(f"获取运动项目失败: {e}")
        return server_error(message=str(e))

@router.get("/exercise-types/{exercise_id}")
async def get_exercise_detail(
    exercise_id: int,
    current_user: dict = Depends(get_current_user)  # 使用 get_current_user
):
    """获取运动项目详情"""
    try:
        print(f"\n🔍 获取运动项目详情: id={exercise_id}")
        print(f"👤 current_user: {current_user}")
        sys.stdout.flush()
        
        if not current_user:
            print("❌ 用户未认证")
            sys.stdout.flush()
            return {"detail": "未授权"}
            
        role = current_user.get("role")
        print(f"👤 当前用户角色: {role}")
        sys.stdout.flush()
        
        allowed_roles = ["teacher", "admin"]
        if role not in allowed_roles:
            print(f"❌ 权限不足: {role}")
            sys.stdout.flush()
            return {"detail": "权限不足"}
        
        for e in EXERCISES:
            if e["id"] == exercise_id:
                print(f"✅ 找到项目: {e}")
                sys.stdout.flush()
                return success(data=e)
        
        print(f"❌ 项目不存在: {exercise_id}")
        sys.stdout.flush()
        return not_found(message="项目不存在")
        
    except Exception as e:
        print(f"❌ 异常: {e}")
        sys.stdout.flush()
        logger.error(f"获取运动项目详情失败: {e}")
        return server_error(message=str(e))

# 以下接口仅管理员可用（使用 get_current_admin）
@router.post("/exercise-type/add")
async def add_exercise_type(
    request: AddExerciseTypeRequest,
    current_user: dict = Depends(get_current_admin)  # 只有管理员可以添加
):
    """新增运动项目（仅管理员）"""
    try:
        print(f"\n➕ 新增运动项目")
        print(f"👤 current_user: {current_user}")
        print(f"📦 请求数据: {request}")
        sys.stdout.flush()
        
        if not current_user:
            print("❌ 用户未认证")
            sys.stdout.flush()
            return {"detail": "未授权"}
            
        if current_user.get("role") != "admin":
            print(f"❌ 非管理员尝试添加项目: {current_user.get('role')}")
            sys.stdout.flush()
            return {"detail": "权限不足，需要管理员权限"}
        
        new_exercise = {
            "id": len(EXERCISES) + 1,
            "name": request.name,
            "unit": request.unit,
            "description": request.description or "",
            "status": "active"
        }
        EXERCISES.append(new_exercise)
        
        print(f"✅ 新增成功: {new_exercise}")
        sys.stdout.flush()
        return success(data=new_exercise, message="添加成功")
        
    except Exception as e:
        print(f"❌ 异常: {e}")
        sys.stdout.flush()
        logger.error(f"新增运动项目失败: {e}")
        return server_error(message=str(e))

@router.post("/exercise-type/update")
async def update_exercise_type(
    request: UpdateExerciseTypeRequest,
    current_user: dict = Depends(get_current_admin)  # 只有管理员可以更新
):
    """更新运动项目（仅管理员）"""
    try:
        print(f"\n📝 更新运动项目: id={request.id}")
        print(f"📦 请求数据: {request}")
        sys.stdout.flush()
        
        if not current_user or current_user.get("role") != "admin":
            print(f"❌ 权限不足: {current_user.get('role') if current_user else 'None'}")
            sys.stdout.flush()
            return {"detail": "权限不足，需要管理员权限"}
        
        for e in EXERCISES:
            if e["id"] == request.id:
                if request.name:
                    e["name"] = request.name
                if request.unit:
                    e["unit"] = request.unit
                if request.description is not None:
                    e["description"] = request.description
                if request.status:
                    e["status"] = request.status
                    
                print(f"✅ 更新成功: {e}")
                sys.stdout.flush()
                return success(data=e, message="更新成功")
                
        print(f"❌ 项目不存在: {request.id}")
        sys.stdout.flush()
        return not_found(message="项目不存在")
        
    except Exception as e:
        print(f"❌ 异常: {e}")
        sys.stdout.flush()
        logger.error(f"更新运动项目失败: {e}")
        return server_error(message=str(e))

@router.delete("/exercise-type/{exercise_id}")
async def delete_exercise_type(
    exercise_id: int,
    current_user: dict = Depends(get_current_admin)  # 只有管理员可以删除
):
    """删除运动项目（仅管理员）"""
    try:
        print(f"\n🗑️ 删除运动项目: id={exercise_id}")
        sys.stdout.flush()
        
        if not current_user or current_user.get("role") != "admin":
            print(f"❌ 权限不足: {current_user.get('role') if current_user else 'None'}")
            sys.stdout.flush()
            return {"detail": "权限不足，需要管理员权限"}
        
        for i, e in enumerate(EXERCISES):
            if e["id"] == exercise_id:
                deleted = EXERCISES.pop(i)
                print(f"✅ 删除成功: {deleted}")
                sys.stdout.flush()
                return success(data=deleted, message="项目删除成功")
                
        print(f"❌ 项目不存在: {exercise_id}")
        sys.stdout.flush()
        return not_found(message="项目不存在")
        
    except Exception as e:
        print(f"❌ 异常: {e}")
        sys.stdout.flush()
        logger.error(f"删除运动项目失败: {e}")
        return server_error(message=str(e))
