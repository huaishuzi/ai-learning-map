"""问答路由：非流式 + 流式（SSE）提问并自动归类、落库 qa_records（需 JWT 鉴权）。"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models as models
from app.config import settings
from app.core.security import get_current_user
from app.database import SessionLocal, get_db
from app.routers.guide import record_stat
from app.schemas import AskRequest, AskResponse, CitationOut, ClassificationInfo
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


def _resolve(chosen_id, by_id: dict, uncategorized):
    """归类命中合法节点 → auto；否则兜底到“未分类”节点。"""
    chosen = by_id.get(chosen_id) if isinstance(chosen_id, int) else None
    if chosen is not None and not chosen["is_uncategorized"]:
        return chosen, "auto"
    return uncategorized, "fallback_unclassified"


def _persist_qa(
    subject_id, question, answer, node_id, status, confidence, reason, raw, model_name, user_id
) -> int:
    """用独立会话落库，返回 qa_records.id（供流式生成器末尾调用）。"""
    with SessionLocal() as db:
        record = models.QARecord(
            user_id=user_id,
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


AI_UNAVAILABLE_MESSAGE = "AI 服务暂不可用，请稍后重试"


def _maas_ready() -> bool:
    """MaaS 配置是否可用（只检查配置，不发起真实调用）。"""
    _, error = llm._client_kwargs()
    return error is None


def _should_mock(req_mock: bool) -> bool:
    """仅显式 mock 请求，或 ALLOW_MOCK=true 且 MaaS 未配置时走 Mock。"""
    return bool(req_mock or (settings.ALLOW_MOCK and not _maas_ready()))


def _persist_interrupted(subject_id, question, answer, node_id, model_name, user_id) -> int | None:
    """客户端断开/取消时用独立会话保存已生成内容，失败不向上抛。"""
    try:
        with SessionLocal() as db:
            record = models.QARecord(
                user_id=user_id,
                subject_id=subject_id,
                question=question,
                answer=answer,
                node_id=node_id,
                classification_status="fallback_unclassified",
                status="interrupted",
                model_name=model_name,
            )
            db.add(record)
            db.commit()
            db.refresh(record)
            return record.id
    except Exception:  # noqa: BLE001
        return None


def _sse(event: str, data: dict) -> str:
    """构造一条 SSE 消息。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _mock_pieces(text: str, size: int = 2):
    """把文本切成小块，用于 Mock 逐字模拟。"""
    for i in range(0, len(text), size):
        yield text[i:i + size]


def _resolve_citations(classification: dict, passages: list, use_mock: bool = False) -> list[dict]:
    """核对模型引用页码，确保只返回处于检索白名单内的原书物理页依据。"""
    if not passages:
        return []
    by_page = {p.page: p.text.strip() for p in passages if getattr(p, "page", None) and getattr(p, "text", "").strip()}
    if not by_page:
        return []
    if use_mock:
        return [
            {"page": p.page, "snippet": p.text.strip()[:180], "verified": True}
            for p in passages[:2]
        ]

    raw_pages = classification.get("cited_pages")
    citations: list[dict] = []
    seen: set[int] = set()
    if isinstance(raw_pages, list):
        for item in raw_pages:
            if not isinstance(item, int) or isinstance(item, bool):
                continue
            if item not in by_page:
                record_stat("ask", "hallucinated_page")
                continue
            if item not in seen:
                seen.add(item)
                citations.append({"page": item, "snippet": by_page[item][:180], "verified": True})
    if not citations:
        for p in passages[:2]:
            if p.page not in seen:
                seen.add(p.page)
                citations.append({"page": p.page, "snippet": by_page[p.page][:180], "verified": False})
    return citations


async def _model_stream(question: str, candidate_text: str, passages_text: str = ""):
    """真实 MaaS 流式调用：统一委托 llm.astream_model。

    配置读取、strip/rstrip、占位校验与错误脱敏都收敛在 llm 内，避免多处重复。
    """
    async for delta in llm.astream_model(question, candidate_text, passages_text):
        yield delta


async def _stream_generator(
    subject_id, question, use_mock, by_id, candidates, uncategorized, user_id, passages=None
):
    """SSE 生成器：逐块推送 message，结束后落库并推送 done；异常推送脱敏后的 error。

    客户端断开/取消且尚未落库时，用独立会话把已生成的纯回答文本保存为 interrupted 记录，
    然后继续抛出取消异常，避免吞掉取消信号。
    """
    passages = passages or []
    model_name = "mock" if use_mock else settings.MAAS_MODEL
    display_answer = ""
    classification: dict = {}
    emitted_pieces: list[str] = []
    persist_started = False
    try:
        if use_mock:
            outcome = llm.mock_outcome(question, candidates)
            display_answer = outcome["answer"]
            classification = outcome
            for piece in _mock_pieces(display_answer):
                emitted_pieces.append(piece)
                yield _sse("message", {"delta": piece})
                await asyncio.sleep(0.03)
        else:
            candidate_text = llm.build_candidate_text(candidates, by_id)
            passages_text = llm.build_passages_text([p.model_dump() for p in passages])
            raw_text = ""
            json_started = False
            emitted = 0
            in_think = False
            async for delta in _model_stream(question, candidate_text, passages_text):
                raw_text += delta
                if json_started:
                    continue
                if "<think>" in raw_text and "</think>" not in raw_text:
                    in_think = True
                    continue
                if in_think:
                    if "</think>" in raw_text:
                        in_think = False
                        emitted = raw_text.index("</think>") + len("</think>")
                        while emitted < len(raw_text) and raw_text[emitted] in "\r\n ":
                            emitted += 1
                    else:
                        continue
                idx = raw_text.find("```", emitted)
                if idx != -1:
                    seg = raw_text[emitted:idx]
                    if seg:
                        emitted_pieces.append(seg)
                        yield _sse("message", {"delta": seg})
                    json_started = True
                else:
                    safe_len = max(emitted, len(raw_text) - 2)
                    if safe_len > emitted:
                        seg = raw_text[emitted:safe_len]
                        emitted_pieces.append(seg)
                        yield _sse("message", {"delta": seg})
                        emitted = safe_len
            if not json_started and not in_think:
                seg = raw_text[emitted:]
                if seg:
                    emitted_pieces.append(seg)
                    yield _sse("message", {"delta": seg})
            display_answer = llm.strip_classification_block(raw_text)
            classification = llm.extract_json(raw_text) or {}

        chosen, status = _resolve(classification.get("node_id"), by_id, uncategorized)
        citations = _resolve_citations(classification, passages, use_mock=use_mock)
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
            "cited_pages": [c["page"] for c in citations],
        }

        persist_started = True
        qa_id = await asyncio.to_thread(
            _persist_qa,
            subject_id, question, display_answer, node_id_val, status,
            confidence_val, reason, raw, model_name, user_id,
        )
        yield _sse(
            "done",
            {
                "qa_id": qa_id,
                "node_id": node_id_val,
                "node_name": node_name_val,
                "classification_status": status,
                "citations": citations,
                "mock": use_mock,
            },
        )
    except (asyncio.CancelledError, GeneratorExit):
        if not persist_started and emitted_pieces:
            _persist_interrupted(
                subject_id,
                question,
                "".join(emitted_pieces),
                uncategorized["id"] if uncategorized else None,
                model_name,
                user_id,
            )
        raise
    except Exception:  # noqa: BLE001
        yield _sse("error", {"message": AI_UNAVAILABLE_MESSAGE})


# ---------------- 非流式接口 ----------------
@router.post("/ask", response_model=AskResponse, summary="提问并自动归类（非流式，需登录）")
def ask(
    req: AskRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> AskResponse:
    _, by_id, candidates, uncategorized = _load_subject_nodes(db, req.subject_id)

    effective_mock = _should_mock(req.mock)
    if effective_mock:
        outcome = llm.mock_outcome(req.question, candidates)
        answer = outcome["answer"]
        classification = outcome
        model_name = "mock"
    else:
        candidate_text = llm.build_candidate_text(candidates, by_id)
        passages_text = llm.build_passages_text([p.model_dump() for p in req.passages])
        content, error = llm.call_model(req.question, candidate_text, passages_text)
        if error:
            raise HTTPException(status_code=502, detail=AI_UNAVAILABLE_MESSAGE)
        answer = llm.strip_classification_block(content)
        classification = llm.extract_json(content) or {}
        model_name = settings.MAAS_MODEL

    chosen, status = _resolve(classification.get("node_id"), by_id, uncategorized)
    citations = _resolve_citations(classification, req.passages, use_mock=effective_mock)
    confidence = classification.get("confidence")
    confidence_val = float(confidence) if isinstance(confidence, (int, float)) else None
    reason = classification.get("reason")
    raw = {
        "node_id": classification.get("node_id"),
        "node_name": classification.get("node_name"),
        "confidence": confidence_val,
        "reason": reason,
        "cited_pages": [c["page"] for c in citations],
    }

    record = models.QARecord(
        user_id=current_user.id,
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
        citations=[CitationOut(**c) for c in citations],
        mock=effective_mock,
        model_name=model_name,
    )


# ---------------- 流式接口（SSE） ----------------
@router.post("/ask/stream", summary="提问并自动归类（SSE 流式，需登录）")
def ask_stream(
    req: AskRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """返回 text/event-stream：
    - event: message  data: {"delta": "..."}              逐块文字
    - event: done     data: {"qa_id","node_id","node_name","classification_status","citations","mock"}
    - event: error    data: {"message": "..."}
    """
    _, by_id, candidates, uncategorized = _load_subject_nodes(db, req.subject_id)
    effective_mock = _should_mock(req.mock)

    generator = _stream_generator(
        req.subject_id, req.question, effective_mock, by_id, candidates, uncategorized,
        current_user.id, req.passages,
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