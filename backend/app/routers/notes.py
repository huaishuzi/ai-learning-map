"""笔记路由：预设笔记块查询、个人笔记新建与列表（需 JWT 鉴权）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

import app.models as models
from app.core.security import get_current_user
from app.database import get_db
from app.schemas import NoteCreate, NoteOut, PresetBlockOut

router = APIRouter(tags=["notes"])

# 允许的片段来源类型
ALLOWED_SOURCE_TYPES = {"preset", "qa", "manual"}


@router.get(
    "/nodes/{node_id}/preset-blocks",
    response_model=list[PresetBlockOut],
    summary="获取知识点下的预设笔记块（需登录）",
)
def list_preset_blocks(
    node_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    node = db.get(models.KnowledgeNode, node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="知识点不存在")

    rows = db.scalars(
        select(models.PresetNoteBlock)
        .where(models.PresetNoteBlock.node_id == node_id)
        .order_by(models.PresetNoteBlock.sort_order, models.PresetNoteBlock.id)
    ).all()
    return rows


@router.post(
    "/notes",
    response_model=NoteOut,
    status_code=201,
    summary="新建个人笔记（可含摘取的预设块 / AI 片段，需登录）",
)
def create_note(
    req: NoteCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # 1) 校验学科与知识点
    subject = db.get(models.Subject, req.subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail="学科不存在")
    if req.node_id is not None:
        node = db.get(models.KnowledgeNode, req.node_id)
        if node is None:
            raise HTTPException(status_code=404, detail="知识点不存在")
        if node.subject_id != req.subject_id:
            raise HTTPException(status_code=400, detail="知识点不属于该学科")
    if req.notebook_id is not None:
        notebook = db.get(models.Notebook, req.notebook_id)
        if notebook is None or notebook.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="拼装册不存在")

    # 2) 校验片段来源类型
    for item in req.items:
        if item.source_type not in ALLOWED_SOURCE_TYPES:
            raise HTTPException(status_code=400, detail=f"非法片段来源类型：{item.source_type}")

    # 3) 组装内容（未显式提供 content 时，用片段快照拼接）
    content = req.content
    if content is None and req.items:
        content = "\n\n".join(i.content_snapshot for i in req.items)

    note = models.UserNote(
        user_id=current_user.id,
        subject_id=req.subject_id,
        node_id=req.node_id,
        notebook_id=req.notebook_id,
        title=req.title,
        content=content,
    )
    db.add(note)
    db.flush()  # 取 note.id

    # 4) 写入片段
    for idx, item in enumerate(req.items):
        db.add(
            models.UserNoteItem(
                note_id=note.id,
                source_type=item.source_type,
                source_id=item.source_id,
                title=item.title,
                content_snapshot=item.content_snapshot,
                sort_order=item.sort_order if item.sort_order else idx,
            )
        )

    db.commit()

    # 5) 重新查询以带出 items，供响应模型序列化
    note = db.scalar(
        select(models.UserNote)
        .options(selectinload(models.UserNote.items))
        .where(models.UserNote.id == note.id)
    )
    return note


@router.get("/notes", response_model=list[NoteOut], summary="获取当前用户的笔记列表（需登录）")
def list_notes(
    subject_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    stmt = (
        select(models.UserNote)
        .options(selectinload(models.UserNote.items))
        .where(models.UserNote.user_id == current_user.id)
    )
    if subject_id is not None:
        stmt = stmt.where(models.UserNote.subject_id == subject_id)
    stmt = stmt.order_by(models.UserNote.created_at.desc(), models.UserNote.id.desc())
    return db.scalars(stmt).all()