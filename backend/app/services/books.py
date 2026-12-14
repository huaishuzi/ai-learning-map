"""教材 PDF 存储与访问 URL 的小工具。

约定：
- 教材真实文件放在 backend/books/（与 uvicorn 启动目录无关，用绝对路径定位）；
- main.py 通过 app.mount("/static/books", StaticFiles(directory=BOOKS_DIR)) 暴露；
- 数据库 subjects.book_filename 只存文件名，完整 URL 由 build_book_url() 拼装。

为什么需要 ensure_books_dir()：
Starlette 的 StaticFiles(check_dir=True) 在目录不存在时会在「启动阶段」直接抛
RuntimeError，所以挂载前必须先建目录。
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from fastapi import Request

from app.config import settings

# backend/app/services/books.py -> parents[0]=services, [1]=app, [2]=backend
BOOKS_DIR: Path = Path(__file__).resolve().parents[2] / "books"

# StaticFiles 挂载路径；与 main.py 中的 app.mount 必须保持一致
STATIC_BOOKS_PREFIX = "/static/books"


def ensure_books_dir() -> Path:
    """确保教材目录存在并返回它（幂等）。"""
    BOOKS_DIR.mkdir(parents=True, exist_ok=True)
    return BOOKS_DIR


def build_book_url(request: Request, filename: str | None) -> str | None:
    """把数据库里的文件名拼成前端可直接打开的完整 URL；未绑定教材返回 None。

    - 优先用 settings.PUBLIC_BASE_URL（云上 / 反向代理场景显式配置）；
    - 留空则回退到本次请求的 base_url（本机演示为 http://127.0.0.1:8000/）；
    - 文件名做 URL 编码，兼容中文教材名。
    """
    if not filename:
        return None
    base = (settings.PUBLIC_BASE_URL or str(request.base_url)).rstrip("/")
    return f"{base}{STATIC_BOOKS_PREFIX}/{quote(filename)}"