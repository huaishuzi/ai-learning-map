"""开发者后台路由：教材 PDF 上传与绑定。

安全约定：
- 所有接口都要求登录，且仅 username == "demo" 的开发者账号可用（其余 403）；
- 上传落盘到 backend/books/，文件名经消毒，禁止路径穿越；
- 只接受 .pdf，单文件大小受 settings.MAX_BOOK_SIZE_MB 限制；
- 同一学科重新上传时，新文件入库成功后删除旧文件，避免磁盘堆积。
"""
from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models as models
from app.config import settings
from app.core.security import get_current_user
from app.database import get_db
from app.schemas import AdminBookOut
from app.services.books import BOOKS_DIR, build_book_url, ensure_books_dir

router = APIRouter(prefix="/admin", tags=["admin"])

# 唯一允许进入后台的账号（与 seed.py 里的演示账号一致）
DEVELOPER_USERNAME = "demo"
ALLOWED_SUFFIXES = {".pdf"}
_CHUNK = 1024 * 1024  # 1MB 分块读写，避免大文件整体进内存
_UNSAFE_CHARS = re.compile(r'[\\/:*?"<>|\s]+')


# ---------------- 鉴权依赖 ----------------
def require_developer(current_user: models.User = Depends(get_current_user)) -> models.User:
    """在「已登录」基础上再校验开发者身份，非 demo 一律 403。"""
    if current_user.username != DEVELOPER_USERNAME:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="仅开发者账号可访问该功能",
        )
    return current_user


# ---------------- 内部工具 ----------------
def _safe_stored_name(subject_id: int, original: str | None) -> str:
    """生成落盘文件名：s<学科>_<消毒后的原名>.pdf；重名时追加随机串。"""
    raw = Path(original or "").name
    suffix = Path(raw).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=400, detail="只支持上传 PDF 文件")

    stem = _UNSAFE_CHARS.sub("_", Path(raw).stem).strip("._") or f"subject_{subject_id}"
    stem = stem[:80]

    name = f"s{subject_id}_{stem}{suffix}"
    if (ensure_books_dir() / name).exists():
        name = f"s{subject_id}_{uuid.uuid4().hex[:8]}_{stem}{suffix}"
    return name


async def _save_upload(file: UploadFile, dest: Path, max_bytes: int) -> int:
    """分块写入磁盘并累计大小；超限 / 为空则删除半成品并抛错。返回字节数。"""
    total = 0
    try:
        with dest.open("wb") as out:
            while True:
                chunk = await file.read(_CHUNK)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"文件超过上限 {max_bytes // (1024 * 1024)}MB",
                    )
                out.write(chunk)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise

    if total == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="上传的文件为空")
    return total


def _book_row(request: Request, subject: models.Subject) -> AdminBookOut:
    """把 Subject 转成后台展示用的一行（含文件大小与可访问 URL）。"""
    size = None
    if subject.book_filename:
        path = BOOKS_DIR / subject.book_filename
        if path.is_file():
            size = path.stat().st_size
    return AdminBookOut(
        subject_id=subject.id,
        subject_name=subject.name,
        book_filename=subject.book_filename,
        book_url=build_book_url(request, subject.book_filename),
        book_size=size,
        updated_at=subject.updated_at,
    )


# ---------------- 接口 ----------------
@router.get(
    "/books",
    response_model=list[AdminBookOut],
    summary="列出所有学科的教材绑定情况（仅开发者）",
)
def list_books(
    request: Request,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_developer),
):
    subjects = db.scalars(select(models.Subject).order_by(models.Subject.id)).all()
    return [_book_row(request, s) for s in subjects]


@router.post(
    "/upload_book",
    response_model=AdminBookOut,
    summary="上传 / 替换某学科的教材 PDF（仅开发者）",
)
async def upload_book(
    request: Request,
    file: UploadFile = File(..., description="教材 PDF 文件"),
    subject_id: int = Form(..., description="要绑定的学科 ID"),
    db: Session = Depends(get_db),
    _: models.User = Depends(require_developer),
):
    subject = db.get(models.Subject, subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail="学科不存在")

    stored_name = _safe_stored_name(subject_id, file.filename)
    dest = ensure_books_dir() / stored_name
    max_bytes = max(1, settings.MAX_BOOK_SIZE_MB) * 1024 * 1024

    await _save_upload(file, dest, max_bytes)
    await file.close()

    old_name = subject.book_filename
    subject.book_filename = stored_name
    db.commit()
    db.refresh(subject)

    # 新文件已落盘且入库成功，再清理该学科此前绑定的旧文件（避免误删新文件）
    if old_name and old_name != stored_name:
        (BOOKS_DIR / old_name).unlink(missing_ok=True)

    return _book_row(request, subject)