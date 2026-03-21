'''
:brief 数据库初始化
:desc 创建全部数据表，并在首次启动时插入默认管理员账户和默认运动项目。

:author AC_FS32
:date 2026/03/19
:version 1.1.0
:history
    1.1.0 - 2026/03/21
        :brief 新增默认运动项目种子数据
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
import secrets
import string

from passlib.context import CryptContext

from backend.database.models import ExerciseType, User
from backend.database.session import Base, SessionLocal, engine

logger = logging.getLogger(__name__)

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

_DEFAULT_ADMIN_USERNAME = "admin"

# 默认运动项目种子数据
_DEFAULT_EXERCISE_TYPES = [
    {"name": "仰卧起坐", "unit": "个", "description": "核心力量训练，锻炼腹部肌群"},
    {"name": "俯卧撑", "unit": "个", "description": "上肢力量训练，锻炼胸肌和三头肌"},
    {"name": "深蹲", "unit": "个", "description": "下肢力量训练，锻炼股四头肌和臀肌"},
    {"name": "平板支撑", "unit": "秒", "description": "核心稳定性训练，锻炼深层核心肌群"},
    {"name": "跳绳", "unit": "个", "description": "有氧耐力训练，提升心肺功能和协调性"},
    {"name": "跑步", "unit": "米", "description": "有氧耐力训练，提升心肺功能"},
]


def _generate_random_password(length: int = 16) -> str:
    '''
    :brief 生成随机安全密码
    :param length: 密码长度
    :return: 随机密码字符串
    '''
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def _seed_exercise_types(db) -> None:
    '''
    :brief 插入默认运动项目种子数据
    :desc 幂等操作，仅在运动项目表为空时插入。
    '''
    count = db.query(ExerciseType).count()
    if count > 0:
        logger.info("[DB] 运动项目已存在 (%d 项)，跳过种子数据", count)
        return

    for item in _DEFAULT_EXERCISE_TYPES:
        db.add(ExerciseType(**item))
    db.commit()
    logger.info("[DB] 已插入 %d 项默认运动项目", len(_DEFAULT_EXERCISE_TYPES))


def init_database() -> None:
    '''
    :brief 初始化数据库：建表 + 创建默认管理员 + 种子数据
    :desc 幂等操作，重复调用不会破坏已有数据。
    '''
    Base.metadata.create_all(bind=engine)
    logger.info("[DB] 数据表创建完成")

    db = SessionLocal()
    try:
        # 创建默认管理员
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

        # 插入默认运动项目
        _seed_exercise_types(db)
    except Exception as e:
        db.rollback()
        logger.error("[DB] 初始化失败: %s", e)
    finally:
        db.close()
