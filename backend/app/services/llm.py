"""大模型调用与归类编排服务。

供 API 路由（qa.py）复用：构造「回答 + 归类」提示词、解析模型输出、Mock 归类。
本模块不依赖数据库；节点以轻量 dict 列表传入：
    {"id": int, "name": str, "parent_id": int | None, "is_uncategorized": bool}
"""
from __future__ import annotations

import json
import re

# Mock 模式关键词提示（用于无 Key 演示时“看起来合理”地命中节点）
MOCK_KEYWORD_HINTS = [
    "按键", "GPIO", "LED", "PWM", "定时", "中断", "串口", "UART", "ADC",
    "数组", "链表", "栈", "队列", "二叉树", "BST", "堆", "图", "排序", "查找",
]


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
    """构造「先回答、后输出归类 JSON」的提示词。"""
    return (
        "你是一名学习助手。请先用通俗易懂的中文简洁准确地回答学生的问题。\n"
        "回答结束后，再判断该问题最适合挂载到下面知识清单中的哪一个知识点。\n\n"
        "知识清单（格式：节点ID | 节点名称 | 层级路径）：\n"
        f"{candidate_text}\n\n"
        "最后严格输出一个 JSON 代码块（JSON 之后不要再有任何文字）：\n"
        "```json\n"
        '{"node_id": <整数或 null>, "node_name": "<名称或空串>", "confidence": <0~1>, "reason": "<一句话理由>"}\n'
        "```\n"
        "规则：node_id 只能从清单中选择，禁止编造；若确实无法匹配，node_id 返回 null。\n"
    )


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


def strip_classification_block(text: str) -> str:
    """去掉回答末尾的 ```json ...``` 归类块，得到纯回答文本。"""
    if not text:
        return ""
    cleaned = re.sub(r"```json\s*\{.*?\}\s*```", "", text, flags=re.DOTALL)
    return cleaned.strip()


def call_model(question: str, candidate_text: str):
    """调用华为云 MaaS（OpenAI 兼容）。返回 (原始 content, 错误信息或 None)。"""
    try:
        from openai import OpenAI
    except ImportError:
        return None, "未安装 openai 库，请先安装依赖"

    try:
        from app.config import settings
    except Exception as exc:  # noqa: BLE001
        return None, f"读取大模型配置失败：{exc}"

    if not settings.MAAS_API_KEY or settings.MAAS_API_KEY.startswith("your-"):
        return None, "未配置 MAAS_API_KEY"

    try:
        client = OpenAI(
            api_key=settings.MAAS_API_KEY,
            base_url=settings.MAAS_BASE_URL,
            timeout=settings.LLM_TIMEOUT,
        )
        resp = client.chat.completions.create(
            model=settings.MAAS_MODEL,
            temperature=0.3,
            messages=[
                {"role": "system", "content": build_prompt(candidate_text)},
                {"role": "user", "content": question},
            ],
        )
        return resp.choices[0].message.content or "", None
    except Exception as exc:  # noqa: BLE001
        return None, f"调用大模型失败：{exc}"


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