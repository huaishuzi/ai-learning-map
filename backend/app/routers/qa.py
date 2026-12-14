"""问答路由：非流式 + 流式（SSE）提问并自动归类、落库 qa_records（需 JWT 鉴权）。

支持多轮上下文与三级归类：
  - 调用大模型前，先查当前用户在该学科下最近 50 条历史问答（按时间正序）拼进 messages，
    并对历史总字数做 15000 字硬截断，防止极端情况下烧光 Token 额度；
  - 解析模型返回的 primary_node_id / related_node_ids，分别存入 node_id / related_node_ids；
  - 历史只作上下文，不返回给前端；related_node_ids 随响应（含 SSE done）返回前端。
"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

import app.models as models
from app.config import settings
from app.core.limiter import limit
from app.core.security import get_current_user
from app.database import SessionLocal, get_db
from app.schemas import AskRequest, AskResponse, ClassificationInfo, QARecordOut
from app.services import llm

router = APIRouter(prefix="/qa", tags=["qa"])


# ---------------- 公共辅助 ----------------
def _load_subject_nodes(db: Session, subject_id: int):
    """校验学科并返回 (node_dicts, by_id, candidates, uncategorized)。"""
    subject = db.get(models.Subject, subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail="学科不存在")

    nodes = db.scalars(
        select(models.KnowledgeNode).where(models.KnowledgeNode.subject_id == subject_id)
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
    return node_dicts, by_id, candidates, uncategorized


# 超长上下文无损记忆方案的参数：
# - HISTORY_LIMIT：多轮对话最多回溯的历史条数（力大砖飞，尽量多给上下文）；
# - HISTORY_MAX_CHARS：历史总字数硬上限，拼 messages 前按字符数兜底截断，
#   确保极端情况下也不会把 Token 额度一次性烧光（15000 字 ≈ 7500 个汉字，很安全）。
HISTORY_LIMIT = 50
HISTORY_MAX_CHARS = 15000


def _load_history(
    db: Session,
    user_id: int,
    subject_id: int,
    limit: int = HISTORY_LIMIT,
    max_chars: int = HISTORY_MAX_CHARS,
) -> list:
    """查询当前用户在该学科下最近 limit 条历史问答，返回按时间正序的
    [{"question": ..., "answer": ...}]。

    两重保护：
    1) 条数上限：最多回溯 HISTORY_LIMIT(50) 条，尽量保留长上下文；
    2) 字数硬截断：从最新一条往前累加 question+answer 的字符数，
       一旦超过 max_chars(15000) 就丢弃更早的记录；若最新一条自身就超限，
       则按剩余额度截断它的 question/answer，保证既不丢最近上下文又不超上限。

    注意：调用方必须在写入本轮新记录之前调用，这样结果天然不含当前这条新记录。
    """
    rows = db.scalars(
        select(models.QARecord)
        .where(
            models.QARecord.user_id == user_id,
            models.QARecord.subject_id == subject_id,
        )
        .order_by(models.QARecord.created_at.desc(), models.QARecord.id.desc())
        .limit(limit)
    ).all()
    # 倒序取出最近 N 条后，反转成时间正序，符合对话先后顺序
    ordered = [
        {"question": r.question or "", "answer": r.answer or ""}
        for r in reversed(rows)
    ]

    # 从最新一条开始向前累加字数，超出上限即停止（保留最近、丢弃更早）
    kept: list[dict] = []
    total = 0
    for item in reversed(ordered):
        cost = len(item["question"]) + len(item["answer"])
        if total + cost <= max_chars:
            kept.append(item)
            total += cost
            continue
        # 走到这里说明这条放不下：若还没有保留任何记录（最新一条自身就超限），
        # 则按剩余额度截断它，避免“要么全有、要么全无”。
        if not kept:
            budget = max_chars - total
            question = item["question"]
            if len(question) >= budget:
                kept.append({"question": question[:budget], "answer": ""})
            else:
                kept.append({
                    "question": question,
                    "answer": item["answer"][: budget - len(question)],
                })
        break

    kept.reverse()
    return kept


def _resolve(chosen_id, by_id: dict, uncategorized):
    """归类命中合法节点 → auto；否则兜底到“未分类”节点。"""
    chosen = by_id.get(chosen_id) if isinstance(chosen_id, int) else None
    if chosen is not None and not chosen["is_uncategorized"]:
        return chosen, "auto"
    return uncategorized, "fallback_unclassified"


def _finalize(classification: dict, by_id: dict, uncategorized):
    """由规范化归类结果解析出：
    (chosen, status, confidence, related_ids, reason, mention_level)。
    """
    chosen, status = _resolve(classification["primary_node_id"], by_id, uncategorized)
    return (
        chosen,
        status,
        classification["primary_confidence"],
        classification["related_node_ids"],
        classification["reason"],
        classification["mention_level"],
    )


def _persist_qa(
    subject_id, question, answer, node_id, related_ids, status, confidence, reason, raw,
    model_name, user_id,
) -> int:
    """用独立会话落库，返回 qa_records.id（供流式生成器末尾调用）。"""
    with SessionLocal() as db:
        record = models.QARecord(
            user_id=user_id,
            subject_id=subject_id,
            question=question,
            answer=answer,
            node_id=node_id,
            related_node_ids=related_ids,
            classification_status=status,
            classification_raw=raw,
            classification_confidence=confidence,
            status="completed",
            model_name=model_name,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record.id


def _sse(event: str, data: dict) -> str:
    """构造一条 SSE 消息。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _mock_pieces(text: str, size: int = 2):
    """把文本切成小块，用于 Mock 逐字模拟。"""
    for i in range(0, len(text), size):
        yield text[i:i + size]


async def _model_stream(question: str, candidate_text: str, history: list):
    """真实 MaaS 流式调用：统一委托 llm.astream_model（携带历史上下文）。"""
    async for delta in llm.astream_model(question, candidate_text, history):
        yield delta


async def _stream_generator(
    subject_id, question, use_mock, by_id, candidates, uncategorized, user_id, history
):
    """SSE 生成器：逐块推送 message，结束后落库并推送 done；异常推送 error。"""
    model_name = "mock" if use_mock else settings.MAAS_MODEL
    display_answer = ""
    classification: dict = {}
    try:
        if use_mock:
            outcome = llm.mock_outcome(question, candidates)
            display_answer = outcome["answer"]
            classification = llm.normalize_classification(outcome)
            for piece in _mock_pieces(display_answer):
                yield _sse("message", {"delta": piece})
                await asyncio.sleep(0.03)
        else:
            candidate_text = llm.build_candidate_text(candidates, by_id)
            raw_text = ""
            json_started = False
            emitted = 0
            async for delta in _model_stream(question, candidate_text, history):
                raw_text += delta
                if json_started:
                    continue
                idx = raw_text.find("```")
                if idx != -1:
                    seg = raw_text[emitted:idx]
                    if seg:
                        yield _sse("message", {"delta": seg})
                    json_started = True
                else:
                    safe_len = max(emitted, len(raw_text) - 2)
                    if safe_len > emitted:
                        yield _sse("message", {"delta": raw_text[emitted:safe_len]})
                        emitted = safe_len
            if not json_started:
                seg = raw_text[emitted:]
                if seg:
                    yield _sse("message", {"delta": seg})
            display_answer = llm.strip_classification_block(raw_text)
            classification = llm.normalize_classification(llm.extract_json(raw_text))

        chosen, status, confidence_val, related_ids, reason, mention_level = _finalize(
            classification, by_id, uncategorized
        )
        node_id_val = chosen["id"] if chosen else None
        node_name_val = chosen["name"] if chosen else None
        raw = {
            "primary_node_id": classification["primary_node_id"],
            "primary_confidence": confidence_val,
            "related_node_ids": related_ids,
            "mention_level": mention_level,
            "reason": reason,
        }

        qa_id = await asyncio.to_thread(
            _persist_qa,
            subject_id, question, display_answer, node_id_val, related_ids, status,
            confidence_val, reason, raw, model_name, user_id,
        )
        yield _sse(
            "done",
            {
                "qa_id": qa_id,
                "node_id": node_id_val,
                "node_name": node_name_val,
                "related_node_ids": related_ids,
                "mention_level": mention_level,
                "classification_status": status,
            },
        )
    except Exception as exc:  # noqa: BLE001
        yield _sse("error", {"message": f"流式处理失败：{exc}"})


# ---------------- 非流式接口 ----------------
@router.post("/ask", response_model=AskResponse, summary="提问并自动归类（非流式，需登录）")
@limit(settings.QA_RATE_LIMIT)
def ask(
    request: Request,
    req: AskRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> AskResponse:
    _, by_id, candidates, uncategorized = _load_subject_nodes(db, req.subject_id)

    effective_mock = (
        req.mock or not settings.MAAS_API_KEY or settings.MAAS_API_KEY.startswith("your-")
    )
    if effective_mock:
        outcome = llm.mock_outcome(req.question, candidates)
        answer = outcome["answer"]
        classification = llm.normalize_classification(outcome)
        model_name = "mock"
    else:
        candidate_text = llm.build_candidate_text(candidates, by_id)
        # 查最近 50 条历史（含 15000 字硬截断；本轮记录尚未 add，故不含当前新问题）
        history = _load_history(db, current_user.id, req.subject_id)
        content, error = llm.call_model(req.question, candidate_text, history)
        if error:
            raise HTTPException(status_code=502, detail=f"AI 服务暂不可用：{error}")
        answer = llm.strip_classification_block(content)
        classification = llm.normalize_classification(llm.extract_json(content))
        model_name = settings.MAAS_MODEL

    chosen, status, confidence_val, related_ids, reason, mention_level = _finalize(
        classification, by_id, uncategorized
    )
    raw = {
        "primary_node_id": classification["primary_node_id"],
        "primary_confidence": confidence_val,
        "related_node_ids": related_ids,
        "mention_level": mention_level,
        "reason": reason,
    }

    record = models.QARecord(
        user_id=current_user.id,
        subject_id=req.subject_id,
        question=req.question,
        answer=answer,
        node_id=chosen["id"] if chosen else None,
        related_node_ids=related_ids,
        classification_status=status,
        classification_raw=raw,
        classification_confidence=confidence_val,
        status="completed",
        model_name=model_name,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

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
            related_node_ids=related_ids,
            mention_level=mention_level,
            reason=reason,
            status=status,
        ),
        mock=effective_mock,
        model_name=model_name,
    )


# ---------------- 流式接口（SSE） ----------------
@router.post("/ask/stream", summary="提问并自动归类（SSE 流式，需登录）")
@limit(settings.QA_RATE_LIMIT)
def ask_stream(
    request: Request,
    req: AskRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """返回 text/event-stream：
    - event: message  data: {"delta": "..."}              逐块文字
    - event: done     data: {"qa_id","node_id","node_name","related_node_ids","mention_level","classification_status"}
    - event: error    data: {"message": "..."}

    历史上下文只用于模型理解，不随 SSE 下发；related_node_ids 随 done 返回前端。
    """
    _, by_id, candidates, uncategorized = _load_subject_nodes(db, req.subject_id)
    effective_mock = (
        req.mock or not settings.MAAS_API_KEY or settings.MAAS_API_KEY.startswith("your-")
    )
    # 在路由阶段（当前记录尚未落库）查历史，天然不含本轮新记录
    history = _load_history(db, current_user.id, req.subject_id)

    generator = _stream_generator(
        req.subject_id, req.question, effective_mock, by_id, candidates, uncategorized,
        current_user.id, history,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

# ---------------- 问答记录查询（支持关键词搜索） ----------------
@router.get(
    "/records",
    response_model=list[QARecordOut],
    summary="查询我的问答记录（支持 keyword 模糊搜索，需登录）",
)
def list_qa_records(
    keyword: str | None = None,
    subject_id: int | None = None,
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """按创建时间倒序返回当前用户的问答记录，可选按学科过滤、按关键词模糊搜索。"""
    stmt = select(models.QARecord).where(models.QARecord.user_id == current_user.id)
    if subject_id is not None:
        stmt = stmt.where(models.QARecord.subject_id == subject_id)
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                models.QARecord.question.like(pattern),
                models.QARecord.answer.like(pattern),
            )
        )
    stmt = stmt.order_by(
        models.QARecord.created_at.desc(), models.QARecord.id.desc()
    ).limit(max(1, min(limit, 100)))
    return db.scalars(stmt).all()