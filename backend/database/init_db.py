'''
:brief 数据库初始化
:desc 创建全部数据表，并在首次启动时插入默认管理员账户。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
import secrets
import string

from passlib.context import CryptContext

from backend.database.models import User
from backend.database.session import Base, SessionLocal, engine

logger = logging.getLogger(__name__)

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

_DEFAULT_ADMIN_USERNAME = "admin"


def _generate_random_password(length: int = 16) -> str:
    '''
    :brief 生成随机安全密码
    :param length: 密码长度
    :return: 随机密码字符串
    '''
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def init_database() -> None:
    '''
    :brief 初始化数据库：建表 + 创建默认管理员
    :desc 幂等操作，重复调用不会破坏已有数据。
    '''
    Base.metadata.create_all(bind=engine)
    logger.info("[DB] 数据表创建完成")

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == _DEFAULT_ADMIN_USERNAME).first()
        if existing is None:
            password = _generate_random_password()
            admin = User(
                username=_DEFAULT_ADMIN_USERNAME,
                password_hash=_pwd_context.hash(password),
                role="admin",
                is_active=True,
            )
            db.add(admin)
            db.commit()
            logger.warning(
                "\n"
                "╔══════════════════════════════════════════════════╗\n"
                "║  默认管理员账户已创建                             ║\n"
                "║  用户名: admin                                   ║\n"
                "║  密码: %-40s  ║\n"
                "║  ⚠️  请立即修改密码！此密码仅显示一次！            ║\n"
                "╚══════════════════════════════════════════════════╝",
                password,
            )
        else:
            logger.info("[DB] 管理员账户已存在，跳过创建")
    except Exception as e:
        db.rollback()
        logger.error("[DB] 初始化默认管理员失败: %s", e)
    finally:
        db.close()
