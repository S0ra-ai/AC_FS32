"""
用户服务 - 管理用户信息
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime
import logging
from typing import Optional, List
import hashlib

from data_model.models import User

logger = logging.getLogger(__name__)

class UserService:
    """用户服务类"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user(self, user_id: str) -> Optional[User]:
        """获取用户信息"""
        stmt = select(User).where(User.user_id == user_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_by_username(self, username: str) -> Optional[User]:
        """通过用户名获取用户"""
        stmt = select(User).where(User.username == username)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_user(self, user_id: str, username: str, password: str,
                         role: str, real_name: str = "", class_name: str = "") -> User:
        """创建新用户 - 使用SHA256哈希密码"""
        
        # 使用SHA256哈希密码
        password_hash = hashlib.sha256(password.encode()).hexdigest()

        new_user = User(
            user_id=user_id,
            username=username,
            password_hash=password_hash,
            role=role,
            real_name=real_name,
            class_name=class_name,
            created_at=datetime.now()
        )

        self.db.add(new_user)
        await self.db.commit()
        await self.db.refresh(new_user)
        logger.info(f"创建新用户: {username}, role={role}")
        return new_user

    async def get_students(self, class_name: Optional[str] = None) -> List[User]:
        """获取所有学生（可选按班级筛选）"""
        stmt = select(User).where(User.role == "student")
        if class_name:
            stmt = stmt.where(User.class_name == class_name)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_teachers(self) -> List[User]:
        """获取所有教师"""
        stmt = select(User).where(User.role == "teacher")
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def update_user_info(self, user_id: str, **kwargs) -> Optional[User]:
        """更新用户信息"""
        user = await self.get_user(user_id)
        if not user:
            return None

        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)

        await self.db.commit()
        await self.db.refresh(user)
        logger.info(f"更新用户信息: {user_id}")
        return user

    async def authenticate(self, username: str, password: str) -> Optional[User]:
        """用户认证 - 使用真正的SHA256哈希"""
        user = await self.get_user_by_username(username)
        if not user:
            print(f"认证失败: 用户 {username} 不存在")
            return None

        # 真正的SHA256哈希验证
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        print(f"认证调试 - 用户名: {username}")
        print(f"  数据库哈希: {user.password_hash}")
        print(f"  计算哈希: {password_hash}")
        print(f"  是否匹配: {user.password_hash == password_hash}")
        
        if user.password_hash == password_hash:
            return user
        
        print(f"认证失败: 密码错误")
        return None
