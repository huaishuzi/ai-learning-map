"""笔记路由：预设笔记块查询、个人笔记新建与列表（需 JWT 鉴权）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

import app.models as models
from app.core.security import get_current_user
from app.database import get_db
from app.schemas import NoteCreate, NoteOut, NoteSourceOut, PresetBlockOut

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


@router.get("/notes", response_model=list[NoteOut], summary="获取当前用户的笔记列表（支持 keyword 搜索，需登录）")
def list_notes(
    subject_id: int | None = None,
    keyword: str | None = None,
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
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                models.UserNote.title.like(pattern),
                models.UserNote.content.like(pattern),
            )
        )
    stmt = stmt.order_by(models.UserNote.created_at.desc(), models.UserNote.id.desc())
    return db.scalars(stmt).all()


# ---------- P3：笔记片段溯源（回到原处） ----------
def _serialize_qa_record(qa: models.QARecord) -> dict:
    """把问答记录序列化为完整 JSON（含原问题、完整回答与归类信息）。"""
    return {
        "id": qa.id,
        "user_id": qa.user_id,
        "subject_id": qa.subject_id,
        "question": qa.question,
        "answer": qa.answer,
        "node_id": qa.node_id,
        "related_node_ids": qa.related_node_ids or [],
        "classification_status": qa.classification_status,
        "classification_confidence": (
            float(qa.classification_confidence)
            if qa.classification_confidence is not None
            else None
        ),
        "status": qa.status,
        "model_name": qa.model_name,
        "created_at": qa.created_at,
        "updated_at": qa.updated_at,
    }


def _serialize_preset_block(block: models.PresetNoteBlock) -> dict:
    """把预设笔记块序列化为完整 JSON。"""
    return {
        "id": block.id,
        "node_id": block.node_id,
        "title": block.title,
        "content": block.content,
        "block_type": block.block_type,
        "sort_order": block.sort_order,
        "created_at": block.created_at,
        "updated_at": block.updated_at,
    }


@router.get(
    "/notes/items/{item_id}/source",
    response_model=NoteSourceOut,
    summary="笔记片段溯源自原始出处（预设块 / AI 问答，需登录）",
)
def get_note_item_source(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """根据片段 ID 回到原处：qa 返回完整问答记录，preset 返回完整预设块。"""
    # 1) 取片段并校验归属：片段 -> 笔记 -> 用户
    item = db.get(models.UserNoteItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="笔记片段不存在")

    note = db.get(models.UserNote, item.note_id)
    if note is None or note.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="笔记片段不存在")

    # 2) 按来源类型溯源
    if item.source_type == "qa":
        if item.source_id is None:
            raise HTTPException(status_code=400, detail="片段缺少来源 ID，无法溯源")
        qa = db.get(models.QARecord, item.source_id)
        if qa is None:
            raise HTTPException(status_code=404, detail="原始问答记录不存在")
        return {"source_type": "qa", "source": _serialize_qa_record(qa)}

    if item.source_type == "preset":
        if item.source_id is None:
            raise HTTPException(status_code=400, detail="片段缺少来源 ID，无法溯源")
        block = db.get(models.PresetNoteBlock, item.source_id)
        if block is None:
            raise HTTPException(status_code=404, detail="原始预设笔记块不存在")
        return {"source_type": "preset", "source": _serialize_preset_block(block)}

    if item.source_type == "manual":
        raise HTTPException(status_code=400, detail="手写片段没有可溯源的原始出处")

    raise HTTPException(status_code=400, detail=f"未知的片段来源类型：{item.source_type}")