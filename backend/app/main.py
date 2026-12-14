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
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import settings
from app.core.limiter import RATE_LIMIT_AVAILABLE, limiter
from app.database import Base, engine
from app.routers import admin, auth, knowledge, notebooks, notes, qa
from app.services.books import BOOKS_DIR, STATIC_BOOKS_PREFIX, ensure_books_dir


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
# 前端本地服务跑在 http://127.0.0.1:5205（Learning Map 白色书架），
# 与后端 8000 端口属于跨域，必须放开 Origin / Method / Header。
# allow_credentials 保持 False：前端用 Authorization: Bearer 传令牌，不依赖 Cookie；
# 若将来改成 Cookie 会话，需把 "*" 换成显式域名列表再打开 credentials。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=600,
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
app.include_router(admin.router, prefix=settings.API_PREFIX)

# ---------- 教材静态文件（/static/books/<filename>） ----------
# 目录必须先存在：StaticFiles(check_dir=True) 在目录缺失时会在启动阶段直接抛错。
ensure_books_dir()
app.mount(STATIC_BOOKS_PREFIX, StaticFiles(directory=BOOKS_DIR), name="books")