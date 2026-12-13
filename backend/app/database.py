"""数据库连接模块。

使用 SQLAlchemy 2.0 的声明式基类与 Session。通过 DATABASE_URL 切换方言，
SQLite（本地）与 MySQL 8.0（生产）共用同一套 ORM 代码，屏蔽底层差异。
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

# SQLite 在多线程（FastAPI 默认线程池）下需要关闭同线程检查；
# MySQL / PostgreSQL 不需要该参数。
_connect_args: dict = {}
if settings.DATABASE_URL.startswith("sqlite"):
    _connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=_connect_args,
    pool_pre_ping=True,  # 防止连接被数据库/网关回收（RDS 场景常见）
    echo=settings.DEBUG,  # DEBUG 下打印 SQL，便于调试；生产可关
)

# autoflush=False：避免查询时隐式 flush；expire_on_commit=False：提交后对象仍可读
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。子类会自动注册到 Base.metadata。"""


def get_db():
    """FastAPI 依赖：每个请求使用一个独立会话，请求结束自动关闭。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()