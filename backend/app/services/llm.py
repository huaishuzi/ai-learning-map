"""大模型调用与归类编排服务。

供 API 路由（qa.py）复用：构造「回答 + 归类」提示词、解析模型输出、Mock 归类，
以及同步 / 异步（流式）调用华为云 MaaS（OpenAI 兼容接口）。

配置统一由 _client_kwargs() 从 settings 读取并规范化：
  - strip() 去掉 .env 里误留的首尾空格、换行(CRLF/BOM)；
  - rstrip('/') 去掉 base_url 尾部斜杠，避免拼出 //chat/completions；
  - 拦截 your-api-key / your-maas-endpoint 等占位值，避免把占位符发出去导致 401。

本模块不依赖数据库；节点以轻量 dict 列表传入：
    {"id": int, "name": str, "parent_id": int | None, "is_uncategorized": bool}
"""
from __future__ import annotations

import json
import logging
import re

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOKENS = 1600

# Mock 模式关键词提示（用于无 Key 演示时“看起来合理”地命中节点）
MOCK_KEYWORD_HINTS = [
    "按键", "GPIO", "LED", "PWM", "定时", "中断", "串口", "UART", "ADC",
    "数组", "链表", "栈", "队列", "二叉树", "BST", "堆", "图", "排序", "查找",
]


# ---------------- 配置读取（统一入口，防坑） ----------------
def _client_kwargs():
    """从 settings 读取并规范化 MaaS 配置。

    返回 (kwargs, None) 或 (None, 错误信息)。
    """
    try:
        from app.config import settings
    except Exception as exc:  # noqa: BLE001
        return None, f"读取大模型配置失败：{exc}"

    base_url = (settings.MAAS_BASE_URL or "").strip().rstrip("/")
    api_key = (settings.MAAS_API_KEY or "").strip()
    model = (settings.MAAS_MODEL or "").strip()
    timeout = settings.LLM_TIMEOUT

    if not api_key:
        return None, "未配置 MAAS_API_KEY（请在 backend/.env 填写真实 Key）"
    if api_key.startswith("your-"):
        return None, "MAAS_API_KEY 仍是占位值 your-api-key，请替换为真实 Key"
    if not base_url or "your-maas-endpoint" in base_url:
        return None, "MAAS_BASE_URL 未正确配置（应为 https://api.modelarts-maas.com/openai/v1）"
    if not model:
        return None, "MAAS_MODEL 未配置"

    return (
        {"api_key": api_key, "base_url": base_url, "model": model, "timeout": timeout},
        None,
    )


def _default_max_tokens() -> int:
    """单次输出 token 上限：优先读取 settings.MAX_TOKENS，默认 1600。"""
    try:
        from app.config import settings

        value = int(getattr(settings, "MAX_TOKENS", DEFAULT_MAX_TOKENS) or DEFAULT_MAX_TOKENS)
        return value if value > 0 else DEFAULT_MAX_TOKENS
    except Exception:  # noqa: BLE001
        return DEFAULT_MAX_TOKENS


def _format_error(exc: Exception, kwargs: dict) -> str:
    """生成可返回给调用方的脱敏错误信息，同时在服务端日志记录非敏感诊断信息。

    不拼接异常原文、base_url、model 明文或任何 API Key 片段：OpenAI 的异常文本
    可能包含请求地址或鉴权信息，直接回传浏览器会造成密钥/内网地址泄漏。
    """
    status_code = getattr(exc, "status_code", None)
    exc_type = type(exc).__name__
    logger.warning(
        "LLM request failed: type=%s status_code=%s model=%s base_url=%s",
        exc_type,
        status_code,
        kwargs.get("model"),
        kwargs.get("base_url"),
    )
    if status_code is not None:
        return f"调用大模型失败（HTTP {status_code}，{exc_type}）"
    return f"调用大模型失败（{exc_type}）"


# ---------------- 路径 / 提示词 / 解析 ----------------
def find_path(node: dict, by_id: dict) -> str:
    """根据 parent_id 链拼出从根到当前节点的路径。"""
    names = []
    seen = set()
    cur = node
    while cur is not None and cur["id"] not in seen:
        seen.add(cur["id"])
        names.append(cur["name"])
        parent_id = cur.get("parent_id")
        cur = by_id.get(parent_id) if parent_id is not None else None
    return " - ".join(reversed(names))


def build_candidate_text(candidates: list, by_id: dict) -> str:
    """把候选知识点拼成提示词清单：每行 `ID | 名称 | 层级路径`。"""
    return "\n".join(f"{n['id']} | {n['name']} | {find_path(n, by_id)}" for n in candidates)


def strip_think(text: str) -> str:
    """剥离 DeepSeek-R1 等推理模型输出的 <think>...</think> 思考过程。"""
    if not text:
        return ""
    if "</think>" in text:
        text = text.split("</think>")[-1]
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    return cleaned.strip()


def build_passages_text(passages: list[dict]) -> str:
    """将客户端检索到的原书物理页片段拼装成可核验的参考文本。"""
    lines = []
    for p in passages or []:
        page = p.get("page")
        snippet = (p.get("text") or "").strip()
        if page and snippet:
            lines.append(f"[PDF 第 {page} 页] {snippet}")
    return "\n\n".join(lines)


def build_prompt(candidate_text: str, passages_text: str = "") -> str:
    """构造「先回答、后输出归类 JSON」的提示词。"""
    rag_block = ""
    cited_field = ""
    extra_rule = ""
    if passages_text:
        rag_block = (
            "\n原书物理页检索依据（所有页码均已校验，问答只可引用此处出现的物理页码）：\n"
            f"{passages_text}\n"
        )
        cited_field = ', "cited_pages": [<来自上述依据的整数页码>]'
        extra_rule = "若回答参考了上述原书片段，请在 cited_pages 中列出用到的整数页码，禁止编造未给出的页码。\n"
    return (
        "你是一名学习助手。请先用通俗易懂的中文简洁准确地回答学生的问题。\n"
        "回答结束后，再判断该问题最适合挂载到下面知识清单中的哪一个知识点。\n\n"
        "知识清单（格式：节点ID | 节点名称 | 层级路径）：\n"
        f"{candidate_text}\n"
        f"{rag_block}\n"
        "最后严格输出一个 JSON 代码块（JSON 之后不要再有任何文字）：\n"
        "```json\n"
        '{"node_id": <整数或 null>, "node_name": "<名称或空串>", "confidence": <0~1>, "reason": "<一句话理由>"'
        f"{cited_field}}}\n"
        "```\n"
        "规则：node_id 只能从清单中选择，禁止编造；若确实无法匹配，node_id 返回 null。\n"
        f"{extra_rule}"
    )


def extract_json(text: str):
    """从模型输出中提取归类 JSON。优先 ```json``` 代码块，其次首个 {...}。解析失败返回 None。"""
    cleaned = strip_think(text)
    if not cleaned:
        return None
    match = re.search(r"```json\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    raw = match.group(1) if match else None
    if raw is None:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        raw = match.group(0) if match else None
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return None


def strip_classification_block(text: str) -> str:
    """去掉思考标签与回答末尾的 ```json ...``` 归类块，得到纯回答文本。"""
    cleaned = strip_think(text)
    if not cleaned:
        return ""
    cleaned = re.sub(r"```json\s*\{.*?\}\s*```", "", cleaned, flags=re.DOTALL)
    return cleaned.strip()


# ---------------- 同步调用（非流式 /qa/ask） ----------------
def call_model(question: str, candidate_text: str, passages_text: str = "", max_tokens: int | None = None):
    """同步调用华为云 MaaS（OpenAI 兼容）。返回 (原始 content, 错误信息或 None)。"""
    try:
        from openai import OpenAI
    except ImportError:
        return None, "未安装 openai 库，请先安装依赖"

    kwargs, error = _client_kwargs()
    if error:
        return None, error

    try:
        client = OpenAI(
            api_key=kwargs["api_key"],
            base_url=kwargs["base_url"],
            timeout=kwargs["timeout"],
            max_retries=0,
        )
        resp = client.chat.completions.create(
            model=kwargs["model"],
            temperature=0.3,
            max_tokens=max_tokens if max_tokens is not None else _default_max_tokens(),
            messages=[
                {"role": "system", "content": build_prompt(candidate_text, passages_text)},
                {"role": "user", "content": question},
            ],
        )
        return resp.choices[0].message.content or "", None
    except Exception as exc:  # noqa: BLE001
        return None, _format_error(exc, kwargs)


# ---------------- 异步流式调用（/qa/ask/stream） ----------------
async def astream_model(question: str, candidate_text: str, passages_text: str = "", max_tokens: int | None = None):
    """异步流式调用（AsyncOpenAI，stream=True），逐块 yield 文本片段。

    配置缺失/占位时抛 RuntimeError，由上层 SSE 生成器转成 error 事件。
    """
    try:
        from openai import AsyncOpenAI
    except ImportError as exc:
        raise RuntimeError("未安装 openai 库，请先安装依赖") from exc

    kwargs, error = _client_kwargs()
    if error:
        raise RuntimeError(error)

    client = AsyncOpenAI(
        api_key=kwargs["api_key"],
        base_url=kwargs["base_url"],
        timeout=kwargs["timeout"],
        max_retries=0,
    )
    try:
        stream = await client.chat.completions.create(
            model=kwargs["model"],
            temperature=0.3,
            stream=True,
            max_tokens=max_tokens if max_tokens is not None else _default_max_tokens(),
            messages=[
                {"role": "system", "content": build_prompt(candidate_text, passages_text)},
                {"role": "user", "content": question},
            ],
        )
        async for chunk in stream:
            choices = getattr(chunk, "choices", None)
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            content = getattr(delta, "content", None) if delta else None
            if content:
                yield content
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(_format_error(exc, kwargs)) from exc


# ---------------- Mock ----------------
def _pick_mock_node(question: str, candidates: list) -> dict:
    """Mock 归类：双向子串匹配 → 关键词提示匹配 → 非根节点兜底。"""
    ql = question.strip().lower()
    for node in candidates:
        name = node["name"].lower()
        if name and (name in ql or ql in name):
            return node
    for hint in MOCK_KEYWORD_HINTS:
        if hint.lower() in ql:
            for node in candidates:
                if hint.lower() in node["name"].lower():
                    return node
    non_root = [n for n in candidates if n.get("parent_id") is not None]
    return non_root[0] if non_root else candidates[0]


def mock_outcome(question: str, candidates: list) -> dict:
    """生成一份 Mock 的「回答 + 归类」结果（不联网）。"""
    node = _pick_mock_node(question, candidates)
    answer = (
        f"（Mock 演示回答）你问的是「{question}」。\n"
        f"该问题与「{node['name']}」相关。当前为 Mock 模式，未调用真实大模型，仅用于演示完整链路。"
    )
    return {
        "answer": answer,
        "node_id": node["id"],
        "node_name": node["name"],
        "confidence": 0.9,
        "reason": "（Mock 模式）根据关键词模拟匹配",
    }