'''
:brief SQLAlchemy 数据库会话管理
:desc 提供引擎创建、会话工厂及依赖注入生成器。
     使用 SQLAlchemy 2.0 同步风格。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from backend.config import settings

# 确保 SQLite 数据目录存在
_db_url = settings.DATABASE_URL
if _db_url.startswith("sqlite:///"):
    _db_path = Path(_db_url.replace("sqlite:///", ""))
    _db_path.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    _db_url,
    connect_args={"check_same_thread": False} if "sqlite" in _db_url else {},
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    '''
    :brief FastAPI 依赖注入：提供数据库会话
    :return 数据库会话生成器，请求结束后自动关闭
    '''
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
