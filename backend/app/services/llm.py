"""大模型调用与归类编排服务。

供 API 路由（qa.py）复用：构造「回答 + 三级归类」提示词、解析模型输出、Mock 归类，
以及同步 / 异步（流式）调用华为云 MaaS（OpenAI 兼容接口）。

三级归类语义（P1）：
  - primary_node_id   用户真正在问的核心知识点；
  - related_node_ids  回答中顺带提到、与核心相关的知识点 ID 列表（可为空）；
  - mention_level     固定 "primary"。
normalize_classification() 把模型返回（或 Mock）的 JSON 规范成统一结构，供 qa.py 落库/返回。

多轮上下文：build_messages() 会把历史问答（按时间正序）拼成 user/assistant 对，
再追加当前问题，一并交给模型理解；历史仅作上下文，不返回给前端。

配置统一由 _client_kwargs() 从 settings 读取并规范化。
本模块不依赖数据库；节点以轻量 dict 列表传入：
    {"id": int, "name": str, "parent_id": int | None, "is_uncategorized": bool}
"""
from __future__ import annotations

import json
import logging
import re

from app.config import settings

try:
    from tenacity import (
        before_sleep_log,
        retry,
        retry_if_exception,
        stop_after_attempt,
        wait_fixed,
    )

    _HAS_TENACITY = True
except ImportError:  # 未安装 tenacity 时降级为直接调用（无重试）
    _HAS_TENACITY = False

logger = logging.getLogger(__name__)

# 大模型单次请求超时（秒）。
# 前端本地服务（127.0.0.1:5205）在 60 秒会主动断开，后端保留到 90 秒，
# 保证长文本推理也能完整生成并落库，不会出现「前端已报错、后端还在跑」的半截状态。
DEFAULT_LLM_TIMEOUT = 90.0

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
    # 统一按 90 秒兜底：即使 settings 未配置或配成 0，也不会退回 SDK 默认的超长等待。
    timeout = float(settings.LLM_TIMEOUT or DEFAULT_LLM_TIMEOUT)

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


def _mask(key: str) -> str:
    """密钥脱敏，便于在错误信息里核对『是否用对了 Key』而不泄露明文。"""
    if not key:
        return "<empty>"
    if len(key) <= 8:
        return "***"
    return f"{key[:4]}...{key[-4:]}(len={len(key)})"


def _format_error(exc: Exception, kwargs: dict) -> str:
    """统一错误信息；401 时附上实际使用的 base_url / model / key 掩码，便于定位。"""
    msg = f"调用大模型失败：{exc}"
    if getattr(exc, "status_code", None) == 401:
        msg += (
            " | 401 诊断："
            f"base_url={kwargs['base_url']}, "
            f"model={kwargs['model']}, "
            f"api_key={_mask(kwargs['api_key'])}"
        )
    return msg


# ---------------- 重试与底层调用 ----------------
def _is_retryable(exc: Exception) -> bool:
    """判断异常是否值得重试：超时 / 连接异常 / 5xx（429 限流也重试）。"""
    try:
        from openai import APIConnectionError, APIStatusError, APITimeoutError
    except ImportError:  # pragma: no cover - openai 未安装时无从判断
        return isinstance(exc, TimeoutError)

    if isinstance(exc, (APITimeoutError, APIConnectionError, TimeoutError)):
        return True
    if isinstance(exc, APIStatusError):
        return exc.status_code >= 500 or exc.status_code == 429
    return False


def _with_retry(func):
    """给底层 API 调用套上 tenacity 重试。

    - 仅对超时 / 连接异常 / 5xx 重试；
    - 重试 LLM_MAX_RETRIES 次（默认 2 次），间隔 LLM_RETRY_WAIT_SECONDS 秒（默认 1 秒）；
    - 重试耗尽后原样抛出（reraise=True），由 call_model / astream_model 统一转成错误信息；
    - 未安装 tenacity 时原样返回函数，不影响主流程。
    """
    if not _HAS_TENACITY:
        return func
    return retry(
        retry=retry_if_exception(_is_retryable),
        stop=stop_after_attempt(1 + max(0, settings.LLM_MAX_RETRIES)),
        wait=wait_fixed(settings.LLM_RETRY_WAIT_SECONDS),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )(func)


def _create_completion(client, model: str, messages: list):
    """同步非流式请求（重试包装的最小单元，便于测试替换）。"""
    return client.chat.completions.create(
        model=model,
        temperature=0.3,
        messages=messages,
    )


async def _open_stream(client, model: str, messages: list):
    """建立异步流式请求（重试只覆盖「建流」，避免重复输出已推送内容）。"""
    return await client.chat.completions.create(
        model=model,
        temperature=0.3,
        stream=True,
        messages=messages,
    )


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


def build_prompt(candidate_text: str) -> str:
    """构造「先回答、后三级归类」的系统提示词。"""
    return (
        "你是一名学习助手。请先用通俗易懂的中文简洁准确地回答学生的问题。\n"
        "回答结束后，再做三级归类：判断用户真正在问的『核心知识点』，以及回答中顺带提到、"
        "与核心相关的『其他知识点』。\n"
        "如果用户是在追问历史对话，请结合上下文理解其真实意图后再作答与归类。\n\n"
        "知识清单（格式：节点ID | 节点名称 | 层级路径）：\n"
        f"{candidate_text}\n\n"
        "最后严格输出一个 JSON 代码块（JSON 之后不要再有任何文字）：\n"
        "```json\n"
        "{\n"
        '  "primary_node_id": <核心知识点ID，整数或 null>,\n'
        '  "primary_confidence": <0~1>,\n'
        '  "related_node_ids": [<顺带提及的相关知识点ID>, ...],\n'
        '  "mention_level": "primary",\n'
        '  "reason": "<一句话理由>"\n'
        "}\n"
        "```\n"
        "规则：\n"
        "1) primary_node_id 只能从清单中选择，禁止编造；无法匹配时返回 null，"
        "此时 related_node_ids 返回空数组 []；\n"
        "2) related_node_ids 只填回答中确实提到、且与核心相关的知识点，可为空数组，禁止编造；\n"
        '3) mention_level 固定填 "primary"。\n'
    )


def build_messages(question: str, candidate_text: str, history: list | None = None) -> list:
    """组装 chat 消息：system(含知识清单与归类要求) + 历史多轮 + 当前问题。

    history：按时间正序排列的 [{"question": ..., "answer": ...}]（不含当前这轮）。
    每条历史拼成一对 user / assistant 消息；空字段自动跳过。
    历史仅用于让模型理解上下文，不会返回给前端。
    """
    messages = [{"role": "system", "content": build_prompt(candidate_text)}]
    for item in history or []:
        prev_q = (item.get("question") or "").strip()
        prev_a = (item.get("answer") or "").strip()
        if prev_q:
            messages.append({"role": "user", "content": prev_q})
        if prev_a:
            messages.append({"role": "assistant", "content": prev_a})
    messages.append({"role": "user", "content": question})
    return messages


def extract_json(text: str):
    """从模型输出中提取归类 JSON。优先 ```json``` 代码块，其次首个 {...}。解析失败返回 None。"""
    if not text:
        return None
    match = re.search(r"```json\s*(\{.*?\})\s*```", text, re.DOTALL)
    raw = match.group(1) if match else None
    if raw is None:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        raw = match.group(0) if match else None
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return None


def normalize_classification(data) -> dict:
    """把模型返回（或 Mock）的归类 JSON 规范成统一结构，容错缺失/类型错误的字段。

    返回：
        {
            "primary_node_id": int | None,
            "primary_confidence": float | None,
            "related_node_ids": list[int],   # 去重、且排除与主节点相同
            "mention_level": "primary",
            "reason": str | None,
        }
    """
    if not isinstance(data, dict):
        data = {}

    primary = data.get("primary_node_id")
    if not isinstance(primary, int):
        primary = None

    raw_related = data.get("related_node_ids")
    if isinstance(raw_related, list):
        candidates = [x for x in raw_related if isinstance(x, int)]
    else:
        candidates = []
    # 排除主节点自身并去重，保持顺序
    related = list(dict.fromkeys(x for x in candidates if x != primary))

    conf = data.get("primary_confidence")
    conf = float(conf) if isinstance(conf, (int, float)) else None

    return {
        "primary_node_id": primary,
        "primary_confidence": conf,
        "related_node_ids": related,
        "mention_level": data.get("mention_level") or "primary",
        "reason": data.get("reason"),
    }


def strip_classification_block(text: str) -> str:
    """去掉回答末尾的 ```json ...``` 归类块，得到纯回答文本。"""
    if not text:
        return ""
    cleaned = re.sub(r"```json\s*\{.*?\}\s*```", "", text, flags=re.DOTALL)
    return cleaned.strip()


# ---------------- 同步调用（非流式 /qa/ask） ----------------
def call_model(question: str, candidate_text: str, history: list | None = None):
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
            # 重试统一交给 tenacity（_with_retry）控制；
            # 关掉 SDK 自带重试，避免「SDK 2 次 × tenacity 2 次」叠加成 9 次请求，
            # 让最坏耗时从 90 秒级放大到十几分钟。
            max_retries=0,
        )
        messages = build_messages(question, candidate_text, history)
        resp = _with_retry(_create_completion)(client, kwargs["model"], messages)
        return resp.choices[0].message.content or "", None
    except Exception as exc:  # noqa: BLE001
        return None, _format_error(exc, kwargs)


# ---------------- 异步流式调用（/qa/ask/stream） ----------------
async def astream_model(question: str, candidate_text: str, history: list | None = None):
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
        # 同上：重试由 tenacity 统一负责，避免与 SDK 自带重试叠加。
        max_retries=0,
    )
    messages = build_messages(question, candidate_text, history)
    try:
        stream = await _with_retry(_open_stream)(client, kwargs["model"], messages)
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
    """生成一份 Mock 的「回答 + 三级归类」结果（不联网）。"""
    node = _pick_mock_node(question, candidates)
    related = [n["id"] for n in candidates if n["id"] != node["id"]][:1]
    answer = (
        f"（Mock 演示回答）你问的是「{question}」。\n"
        f"该问题与「{node['name']}」相关。当前为 Mock 模式，未调用真实大模型，仅用于演示完整链路。"
    )
    return {
        "answer": answer,
        "primary_node_id": node["id"],
        "primary_confidence": 0.9,
        "related_node_ids": related,
        "mention_level": "primary",
        "reason": "（Mock 模式）根据关键词模拟匹配",
    }