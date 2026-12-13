"""FastAPI 应用入口。

启动方式（在项目根目录）：
    uvicorn app.main:app --reload
访问：
    http://127.0.0.1:8000/docs      # Swagger 接口文档
    http://127.0.0.1:8000/api/v1/health
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.core.limiter import RATE_LIMIT_AVAILABLE, limiter
from app.database import Base, engine
from app.routers import auth, knowledge, notebooks, notes, qa


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时建表。"""
    # 导入模型，确保所有表注册到 Base.metadata 后再建表。
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# 开发阶段允许前端跨域访问；生产环境建议收紧 allow_origins。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- 接口限流（SlowAPI） ----------
if RATE_LIMIT_AVAILABLE:
    from slowapi import _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.get(f"{settings.API_PREFIX}/health", tags=["health"])
def health() -> dict:
    """健康检查：探活 + 数据库连通性自检。"""
    db_status = "ok"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_status = "fail"

    return {
        "status": "ok",
        "db": db_status,
        "model": "unknown",  # 阶段二接入 MaaS 后可返回真实探活结果
    }


# ---------- 挂载业务路由（统一前缀 /api/v1） ----------
app.include_router(auth.router, prefix=settings.API_PREFIX)
app.include_router(knowledge.router, prefix=settings.API_PREFIX)
app.include_router(notes.router, prefix=settings.API_PREFIX)
app.include_router(notebooks.router, prefix=settings.API_PREFIX)
app.include_router(qa.router, prefix=settings.API_PREFIX)