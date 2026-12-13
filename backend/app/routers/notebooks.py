"""拼装册路由：新建、列表（含笔记数）、加入笔记、详情（含笔记列表），需 JWT 鉴权。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

import app.models as models
from app.core.security import get_current_user
from app.database import get_db
from app.schemas import (
    NotebookCreate,
    NotebookDetail,
    NotebookExportOut,
    NotebookItemIn,
    NotebookOut,
)

router = APIRouter(prefix="/notebooks", tags=["notebooks"])


def _get_owned_notebook(db: Session, notebook_id: int, user_id: int) -> models.Notebook:
    """取当前用户名下的拼装册；不存在或不属于该用户统一返回 404（避免泄露他人数据）。"""
    notebook = db.get(models.Notebook, notebook_id)
    if notebook is None or notebook.user_id != user_id:
        raise HTTPException(status_code=404, detail="拼装册不存在")
    return notebook


def _load_detail(db: Session, notebook_id: int) -> models.Notebook:
    """带出册内笔记及其片段，供详情响应序列化。"""
    return db.scalar(
        select(models.Notebook)
        .options(
            selectinload(models.Notebook.notes).selectinload(models.UserNote.items)
        )
        .where(models.Notebook.id == notebook_id)
    )


@router.post(
    "",
    response_model=NotebookOut,
    status_code=201,
    summary="新建拼装册（需登录）",
)
def create_notebook(
    req: NotebookCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    notebook = models.Notebook(
        user_id=current_user.id,
        title=req.title,
        description=req.description,
    )
    db.add(notebook)
    db.commit()
    db.refresh(notebook)

    return NotebookOut(
        id=notebook.id,
        title=notebook.title,
        description=notebook.description,
        created_at=notebook.created_at,
        note_count=0,
    )


@router.get(
    "",
    response_model=list[NotebookOut],
    summary="获取当前用户的拼装册列表（含笔记数，需登录）",
)
def list_notebooks(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    stmt = (
        select(models.Notebook, func.count(models.UserNote.id))
        .outerjoin(models.UserNote, models.UserNote.notebook_id == models.Notebook.id)
        .where(models.Notebook.user_id == current_user.id)
        .group_by(models.Notebook.id)
        .order_by(models.Notebook.created_at.desc(), models.Notebook.id.desc())
    )
    rows = db.execute(stmt).all()
    return [
        NotebookOut(
            id=nb.id,
            title=nb.title,
            description=nb.description,
            created_at=nb.created_at,
            note_count=count,
        )
        for nb, count in rows
    ]


@router.post(
    "/{notebook_id}/items",
    response_model=NotebookDetail,
    summary="把一篇笔记加入拼装册（需登录）",
)
def add_notebook_item(
    notebook_id: int,
    req: NotebookItemIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    notebook = _get_owned_notebook(db, notebook_id, current_user.id)

    note = db.get(models.UserNote, req.note_id)
    if note is None or note.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="笔记不存在")

    note.notebook_id = notebook.id
    db.commit()

    detail = _load_detail(db, notebook.id)
    return detail


@router.get(
    "/{notebook_id}/export",
    response_model=NotebookExportOut,
    summary="导出拼装册为 Markdown 纯文本（需登录）",
)
def export_notebook_markdown(
    notebook_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """按「# 笔记本名 / ## 笔记名 / 片段正文」的层级拼成 Markdown。"""
    notebook = _get_owned_notebook(db, notebook_id, current_user.id)
    detail = _load_detail(db, notebook.id)

    parts: list[str] = [f"# {notebook.title}"]
    # 按笔记 id 升序，保证导出顺序稳定
    for note in sorted(detail.notes, key=lambda n: n.id):
        parts.append(f"## {note.title}")
        body = "\n\n".join(
            item.content_snapshot for item in note.items if item.content_snapshot
        )
        # 没有片段时回退到笔记正文，避免内容为空
        if not body and note.content:
            body = note.content
        if body:
            parts.append(body)

    return NotebookExportOut(markdown="\n\n".join(parts))


@router.get(
    "/{notebook_id}",
    response_model=NotebookDetail,
    summary="获取拼装册详情（含笔记列表，需登录）",
)
def get_notebook_detail(
    notebook_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _get_owned_notebook(db, notebook_id, current_user.id)
    return _load_detail(db, notebook_id)