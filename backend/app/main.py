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
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import settings
from app.database import Base, engine
from app.routers import guide, auth, knowledge, notes, qa
from app.services import llm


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
    allow_origins=["*"] if settings.DEBUG else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get(f"{settings.API_PREFIX}/health", tags=["health"])
def health():
    """健康检查：探活 + 数据库连通性自检 + MaaS 配置状态（不调用真实模型）。"""
    db_status = "ok"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_status = "fail"

    _, maas_error = llm._client_kwargs()
    model_status = "configured" if maas_error is None else "unconfigured"
    payload = {
        "status": "ok" if db_status == "ok" else "degraded",
        "db": db_status,
        "model": model_status,
    }
    if db_status != "ok":
        return JSONResponse(payload, status_code=503)
    return payload


# ---------- 挂载业务路由（统一前缀 /api/v1） ----------
app.include_router(auth.router, prefix=settings.API_PREFIX)
app.include_router(knowledge.router, prefix=settings.API_PREFIX)
app.include_router(notes.router, prefix=settings.API_PREFIX)
app.include_router(qa.router, prefix=settings.API_PREFIX)
app.include_router(guide.router, prefix=settings.API_PREFIX)
