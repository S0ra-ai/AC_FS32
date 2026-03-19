"""
JWT认证工具
"""
from fastapi import Request, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from datetime import datetime, timedelta
from typing import Optional

# JWT配置
SECRET_KEY = "puppy-backend-secret-key-2026"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24小时

security = HTTPBearer(auto_error=False)

def create_token(user_id: str, role: str) -> str:
    """创建JWT token"""
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode = {
        "sub": user_id,
        "role": role,
        "exp": expire
    }
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def verify_token(token: str) -> Optional[dict]:
    """验证JWT token"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None

async def get_current_user(request: Request):
    """从请求中获取当前用户"""
    print("\n" + "="*60)
    print("🔐 认证中间件被调用")
    print(f"📌 请求路径: {request.url.path}")
    print("="*60)

    auth: HTTPAuthorizationCredentials = await security(request)
    if not auth:
        print("❌ 错误: 没有认证信息")
        print("="*60)
        raise HTTPException(status_code=401, detail="未授权")

    print(f"✅ 收到token: {auth.credentials[:30]}...")

    payload = verify_token(auth.credentials)
    if not payload:
        print("❌ 错误: token无效")
        print("="*60)
        raise HTTPException(status_code=401, detail="token无效或已过期")

    print(f"✅ token有效:")
    print(f"   - user_id: {payload.get('sub')}")
    print(f"   - role: {payload.get('role')}")
    print(f"   - exp: {payload.get('exp')}")
    print("="*60)

    return {
        "user_id": payload.get("sub"),
        "role": payload.get("role")
    }

async def get_current_teacher(request: Request):
    """获取当前用户，并验证是否为教师"""
    user = await get_current_user(request)
    
    print(f"\n🔐 教师权限验证")
    print(f"👤 用户角色: {user.get('role')}")

    if user.get("role") not in ["teacher", "admin"]:
        print(f"❌ 权限不足: 需要teacher或admin角色，当前是{user.get('role')}")
        print("="*60)
        raise HTTPException(status_code=403, detail="权限不足")

    print(f"✅ 教师权限验证通过")
    print("="*60)
    return user

async def get_current_admin(request: Request):
    """获取当前用户，并验证是否为管理员"""
    user = await get_current_user(request)

    print(f"\n🔐 管理员权限验证")
    print(f"👤 用户角色: {user.get('role')}")

    if user.get("role") != "admin":
        print(f"❌ 权限不足: 需要admin角色，当前是{user.get('role')}")
        print("="*60)
        raise HTTPException(status_code=403, detail="权限不足")

    print(f"✅ 管理员权限验证通过")
    print("="*60)
    return user

async def get_current_parent(request: Request):
    """获取当前用户，并验证是否为家长（学生角色）"""
    user = await get_current_user(request)
    
    print(f"\n🔐 家长权限验证")
    print(f"👤 用户角色: {user.get('role')}")

    if user.get("role") != "student":  # 家长对应student角色
        print(f"❌ 权限不足: 需要parent角色，当前是{user.get('role')}")
        print("="*60)
        raise HTTPException(status_code=403, detail="权限不足")

    print(f"✅ 家长权限验证通过")
    print("="*60)
    return user
