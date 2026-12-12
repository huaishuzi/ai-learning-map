"""问答路由：非流式 + 流式（SSE）提问并自动归类、落库 qa_records。"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models as models
from app.config import settings
from app.database import SessionLocal, get_db
from app.schemas import AskRequest, AskResponse, ClassificationInfo
from app.services import llm

router = APIRouter(prefix="/qa", tags=["qa"])


# ---------------- 公共辅助 ----------------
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


def _resolve(chosen_id, by_id: dict, uncategorized):
    """归类命中合法节点 → auto；否则兜底到“未分类”节点。"""
    chosen = by_id.get(chosen_id) if isinstance(chosen_id, int) else None
    if chosen is not None and not chosen["is_uncategorized"]:
        return chosen, "auto"
    return uncategorized, "fallback_unclassified"


def _persist_qa(
    subject_id, question, answer, node_id, status, confidence, reason, raw, model_name
) -> int:
    """用独立会话落库，返回 qa_records.id（供流式生成器末尾调用）。"""
    with SessionLocal() as db:
        user = _get_demo_user(db)
        record = models.QARecord(
            user_id=user.id,
            subject_id=subject_id,
            question=question,
            answer=answer,
            node_id=node_id,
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


async def _model_stream(question: str, candidate_text: str):
    """真实 MaaS 流式调用（AsyncOpenAI），逐个 token yield 文本片段。"""
    from openai import AsyncOpenAI

    client = AsyncOpenAI(
        api_key=settings.MAAS_API_KEY,
        base_url=settings.MAAS_BASE_URL,
        timeout=settings.LLM_TIMEOUT,
    )
    stream = await client.chat.completions.create(
        model=settings.MAAS_MODEL,
        temperature=0.3,
        stream=True,
        messages=[
            {"role": "system", "content": llm.build_prompt(candidate_text)},
            {"role": "user", "content": question},
        ],
    )
    async for chunk in stream:
        if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


async def _stream_generator(subject_id, question, use_mock, by_id, candidates, uncategorized):
    """SSE 生成器：逐块推送 message，结束后落库并推送 done；异常推送 error。"""
    model_name = "mock" if use_mock else settings.MAAS_MODEL
    display_answer = ""
    classification: dict = {}
    try:
        if use_mock:
            outcome = llm.mock_outcome(question, candidates)
            display_answer = outcome["answer"]
            classification = outcome
            for piece in _mock_pieces(display_answer):
                yield _sse("message", {"delta": piece})
                await asyncio.sleep(0.03)
        else:
            candidate_text = llm.build_candidate_text(candidates, by_id)
            raw_text = ""
            json_started = False
            emitted = 0
            # 边收边发；一旦检测到归类 JSON 起始（```），停止向客户端推送，避免把 JSON 吐给前端
            async for delta in _model_stream(question, candidate_text):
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
                    safe_len = max(emitted, len(raw_text) - 2)  # 保留末尾 2 字符，防止把 ``` 拆断
                    if safe_len > emitted:
                        yield _sse("message", {"delta": raw_text[emitted:safe_len]})
                        emitted = safe_len
            if not json_started:
                seg = raw_text[emitted:]
                if seg:
                    yield _sse("message", {"delta": seg})
            display_answer = llm.strip_classification_block(raw_text)
            classification = llm.extract_json(raw_text) or {}

        # 归类解析 + 兜底
        chosen, status = _resolve(classification.get("node_id"), by_id, uncategorized)
        confidence = classification.get("confidence")
        confidence_val = float(confidence) if isinstance(confidence, (int, float)) else None
        reason = classification.get("reason")
        node_id_val = chosen["id"] if chosen else None
        node_name_val = chosen["name"] if chosen else None
        raw = {
            "node_id": classification.get("node_id"),
            "node_name": classification.get("node_name"),
            "confidence": confidence_val,
            "reason": reason,
        }

        # 流结束后异步落库（独立会话，避免长时间占用请求连接）
        qa_id = await asyncio.to_thread(
            _persist_qa,
            subject_id, question, display_answer, node_id_val, status,
            confidence_val, reason, raw, model_name,
        )
        yield _sse(
            "done",
            {
                "qa_id": qa_id,
                "node_id": node_id_val,
                "node_name": node_name_val,
                "classification_status": status,
            },
        )
    except Exception as exc:  # noqa: BLE001
        yield _sse("error", {"message": f"流式处理失败：{exc}"})


# ---------------- 非流式接口 ----------------
@router.post("/ask", response_model=AskResponse, summary="提问并自动归类（非流式）")
def ask(req: AskRequest, db: Session = Depends(get_db)) -> AskResponse:
    _, by_id, candidates, uncategorized = _load_subject_nodes(db, req.subject_id)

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

    chosen, status = _resolve(classification.get("node_id"), by_id, uncategorized)
    confidence = classification.get("confidence")
    confidence_val = float(confidence) if isinstance(confidence, (int, float)) else None
    reason = classification.get("reason")
    raw = {
        "node_id": classification.get("node_id"),
        "node_name": classification.get("node_name"),
        "confidence": confidence_val,
        "reason": reason,
    }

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


# ---------------- 流式接口（SSE） ----------------
@router.post("/ask/stream", summary="提问并自动归类（SSE 流式）")
def ask_stream(req: AskRequest, db: Session = Depends(get_db)):
    """返回 text/event-stream：
    - event: message  data: {"delta": "..."}              逐块文字
    - event: done     data: {"qa_id","node_id","node_name","classification_status"}
    - event: error    data: {"message": "..."}
    """
    _, by_id, candidates, uncategorized = _load_subject_nodes(db, req.subject_id)
    effective_mock = (
        req.mock or not settings.MAAS_API_KEY or settings.MAAS_API_KEY.startswith("your-")
    )

    generator = _stream_generator(
        req.subject_id, req.question, effective_mock, by_id, candidates, uncategorized
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 关闭 Nginx 等反向代理缓冲
        },
    )