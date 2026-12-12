"""问答路由：POST /qa/ask —— 提问、调用大模型（或 Mock）归类、落库 qa_records。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models as models
from app.config import settings
from app.database import get_db
from app.schemas import AskRequest, AskResponse, ClassificationInfo
from app.services import llm

router = APIRouter(prefix="/qa", tags=["qa"])


def _get_demo_user(db: Session) -> models.User:
    """阶段一暂无完整认证：取第一个用户；没有则创建演示用户。"""
    user = db.scalar(select(models.User).order_by(models.User.id))
    if user is None:
        user = models.User(
            username="demo", password_hash="dev-placeholder", display_name="演示同学"
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@router.post("/ask", response_model=AskResponse, summary="提问并自动归类")
def ask(req: AskRequest, db: Session = Depends(get_db)) -> AskResponse:
    # 1) 校验学科
    subject = db.get(models.Subject, req.subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail="学科不存在")

    # 2) 载入该学科全部节点，构建候选与索引
    nodes = db.scalars(
        select(models.KnowledgeNode).where(models.KnowledgeNode.subject_id == req.subject_id)
    ).all()
    if not nodes:
        raise HTTPException(status_code=400, detail="该学科还没有知识点，请先初始化知识树")

    node_dicts = [
        {
            "id": n.id,
            "name": n.name,
            "parent_id": n.parent_id,
            "is_uncategorized": bool(n.is_uncategorized),
        }
        for n in nodes
    ]
    by_id = {n["id"]: n for n in node_dicts}
    candidates = [n for n in node_dicts if not n["is_uncategorized"]]
    uncategorized = next((n for n in node_dicts if n["is_uncategorized"]), None)
    if not candidates:
        raise HTTPException(status_code=400, detail="该学科没有可用于归类的知识点")

    # 3) 选择 Mock 或真实模型（无 Key 时自动降级为 Mock）
    effective_mock = (
        req.mock or not settings.MAAS_API_KEY or settings.MAAS_API_KEY.startswith("your-")
    )

    if effective_mock:
        outcome = llm.mock_outcome(req.question, candidates)
        answer = outcome["answer"]
        classification = outcome
        model_name = "mock"
    else:
        candidate_text = llm.build_candidate_text(candidates, by_id)
        content, error = llm.call_model(req.question, candidate_text)
        if error:
            raise HTTPException(status_code=502, detail=f"AI 服务暂不可用：{error}")
        answer = llm.strip_classification_block(content)
        classification = llm.extract_json(content) or {}
        model_name = settings.MAAS_MODEL

    # 4) 解析归类：命中合法节点 → auto；否则兜底到“未分类”节点
    node_id = classification.get("node_id")
    chosen = by_id.get(node_id) if isinstance(node_id, int) else None
    if chosen is not None and not chosen["is_uncategorized"]:
        status = "auto"
    else:
        status = "fallback_unclassified"
        chosen = uncategorized

    confidence = classification.get("confidence")
    confidence_val = float(confidence) if isinstance(confidence, (int, float)) else None
    reason = classification.get("reason")
    raw = {
        "node_id": classification.get("node_id"),
        "node_name": classification.get("node_name"),
        "confidence": confidence_val,
        "reason": reason,
    }

    # 5) 落库
    user = _get_demo_user(db)
    record = models.QARecord(
        user_id=user.id,
        subject_id=req.subject_id,
        question=req.question,
        answer=answer,
        node_id=chosen["id"] if chosen else None,
        classification_status=status,
        classification_raw=raw,
        classification_confidence=confidence_val,
        status="completed",
        model_name=model_name,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    # 6) 返回
    node_path = llm.find_path(chosen, by_id) if chosen else None
    return AskResponse(
        qa_id=record.id,
        question=record.question,
        answer=record.answer or "",
        classification=ClassificationInfo(
            node_id=chosen["id"] if chosen else None,
            node_name=chosen["name"] if chosen else None,
            path=node_path,
            confidence=confidence_val,
            reason=reason,
            status=status,
        ),
        mock=effective_mock,
        model_name=model_name,
    )