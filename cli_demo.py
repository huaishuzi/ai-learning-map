"""终端交互演示工具：输入问题 → 查知识点 → 调 MaaS DeepSeek 归类 → 漂亮打印。

用法（在项目根目录，激活 venv 后）：
    python cli_demo.py            # 调用真实华为云 MaaS（需在 .env 配置 MAAS_API_KEY）
    python cli_demo.py --mock     # 模拟归类，不调用真实 API（无 Key 也能完整演示）
    进入后可连续提问，输入 exit 或 q 退出。

依赖说明：
- 仅复用现有的 database.py / models.py / config.py（大模型配置），不改动任何 API 接口。
- 数据库与大模型 SDK 均延迟到函数内部导入，模块顶层只用标准库，
  即便环境未安装第三方依赖也能 import 本模块进行逻辑自检。
"""
import argparse
import json
import re
import sys

# 数据库为空时的内置示例知识点（兜底，保证演示不空转）
FALLBACK_NODES = [
    {"id": 101, "name": "单片机基础", "parent_id": None, "is_uncategorized": False},
    {"id": 102, "name": "GPIO 通用输入输出", "parent_id": 101, "is_uncategorized": False},
    {"id": 103, "name": "按键消抖", "parent_id": 102, "is_uncategorized": False},
    {"id": 104, "name": "LED 控制", "parent_id": 102, "is_uncategorized": False},
    {"id": 105, "name": "PWM 输出", "parent_id": 101, "is_uncategorized": False},
    {"id": 201, "name": "数据结构与算法", "parent_id": None, "is_uncategorized": False},
    {"id": 202, "name": "二叉树", "parent_id": 201, "is_uncategorized": False},
    {"id": 203, "name": "栈", "parent_id": 201, "is_uncategorized": False},
]

# 退出指令
EXIT_COMMANDS = {"exit", "q"}

# Mock 模式下用于“看起来合理”的关键词 → 节点名关键字 提示
MOCK_KEYWORD_HINTS = [
    "按键", "GPIO", "LED", "PWM", "定时", "中断", "串口", "UART", "ADC",
    "数组", "链表", "栈", "队列", "二叉树", "BST", "堆", "图", "排序", "查找",
]


# ------------------------------------------------------------
# 纯逻辑函数（不依赖第三方库，可单独测试）
# ------------------------------------------------------------
def extract_json(text: str):
    """从模型输出中提取归类 JSON。优先取 ```json ...``` 代码块，其次取首个 {...}。"""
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


def is_exit_command(text: str) -> bool:
    """判断是否为退出指令（exit / q，大小写不敏感，忽略首尾空白）。"""
    return text.strip().lower() in EXIT_COMMANDS


def find_path(node: dict, by_id: dict) -> str:
    """根据 parent_id 链拼出从根到当前节点的路径，如：单片机基础 - GPIO 通用输入输出 - 按键消抖。"""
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
    """把候选知识点拼成提示词用的清单：每行 `ID | 名称 | 层级路径`。"""
    lines = []
    for node in candidates:
        lines.append(f"{node['id']} | {node['name']} | {find_path(node, by_id)}")
    return "\n".join(lines)


def build_classification_prompt(candidate_text: str) -> str:
    """构造归类提示词（复用阶段规划里的设计）。"""
    return (
        "你是一名学习助手。下面是本项目的知识点清单，每行格式为：节点ID | 节点名称 | 层级路径：\n\n"
        f"{candidate_text}\n\n"
        "【任务】判断学生提出的问题或关键词最适合挂载到清单中的哪一个知识点。\n"
        "【输出要求】最后严格输出一个 JSON 代码块，格式如下（JSON 之后不要再有任何文字）：\n"
        "```json\n"
        '{"node_id": <整数或 null>, "node_name": "<名称或空串>", "confidence": <0~1>, "reason": "<一句话理由>"}\n'
        "```\n"
        "【规则】\n"
        "- node_id 只能从上面清单中选择，禁止编造不存在的 ID。\n"
        "- 如果问题与任何知识点都明显无关，node_id 返回 null。\n"
    )


# ------------------------------------------------------------
# 数据读取（延迟导入，读取失败或为空时回退到内置示例）
# ------------------------------------------------------------
def load_nodes():
    """返回 (节点列表, 来源说明)。优先读数据库，空/失败时用内置示例。"""
    try:
        from sqlalchemy import select

        import app.models as models
        from app.database import SessionLocal, engine

        engine.echo = False  # 关闭 SQL 语句回显，保证演示输出干净

        stmt = select(
            models.KnowledgeNode.id,
            models.KnowledgeNode.name,
            models.KnowledgeNode.parent_id,
            models.KnowledgeNode.is_uncategorized,
        )
        with SessionLocal() as db:
            rows = db.execute(stmt).all()
        nodes = [
            {
                "id": r.id,
                "name": r.name,
                "parent_id": r.parent_id,
                "is_uncategorized": bool(r.is_uncategorized),
            }
            for r in rows
        ]
        if nodes:
            return nodes, "数据库"
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️ 读取数据库失败（将使用内置示例知识点）：{exc}")
    return list(FALLBACK_NODES), "内置示例"


# ------------------------------------------------------------
# 归类：真实模型版本
# ------------------------------------------------------------
def classify(question: str, candidate_text: str):
    """调用 MaaS DeepSeek 归类，返回 (解析后的 dict 或 None, 错误信息或 None)。"""
    try:
        from openai import OpenAI
    except ImportError:
        return None, "未安装 openai 库，请先执行： pip install -r requirements.txt"

    try:
        from app.config import settings
    except Exception as exc:  # noqa: BLE001
        return None, f"读取大模型配置失败：{exc}"

    if not settings.MAAS_API_KEY or settings.MAAS_API_KEY.startswith("your-"):
        return None, "未配置 MAAS_API_KEY。可改用 mock 模式演示： python cli_demo.py --mock"

    try:
        client = OpenAI(
            api_key=settings.MAAS_API_KEY,
            base_url=settings.MAAS_BASE_URL,
            timeout=settings.LLM_TIMEOUT,
        )
        resp = client.chat.completions.create(
            model=settings.MAAS_MODEL,
            temperature=0.2,
            messages=[
                {"role": "system", "content": build_classification_prompt(candidate_text)},
                {"role": "user", "content": question},
            ],
        )
        content = resp.choices[0].message.content or ""
    except Exception as exc:  # noqa: BLE001
        return None, f"调用大模型失败：{exc}"

    data = extract_json(content)
    if data is None:
        return None, "模型未返回可解析的归类结果（可能输出格式异常）。"
    return data, None


# ------------------------------------------------------------
# 归类：Mock 模拟版本（不联网，用于无 Key 演示）
# ------------------------------------------------------------
def mock_classify(question: str, candidates: list):
    """模拟归类：优先按问题与节点名的相互包含匹配，其次按关键词提示匹配，最后取第一个非根节点。"""
    ql = question.strip().lower()
    target = None

    # 1) 直接双向子串匹配节点名
    for node in candidates:
        name = node["name"].lower()
        if name and (name in ql or ql in name):
            target = node
            break

    # 2) 关键词提示匹配
    if target is None:
        for hint in MOCK_KEYWORD_HINTS:
            if hint.lower() in ql:
                for node in candidates:
                    if hint.lower() in node["name"].lower():
                        target = node
                        break
            if target is not None:
                break

    # 3) 兜底：优先选一个非根节点，让演示结果更像“叶子知识点”
    if target is None:
        non_root = [n for n in candidates if n.get("parent_id") is not None]
        target = non_root[0] if non_root else candidates[0]

    return {
        "node_id": target["id"],
        "node_name": target["name"],
        "confidence": 0.90,
        "reason": "（Mock 模式）根据关键词模拟匹配",
    }, None


# ------------------------------------------------------------
# 结果渲染
# ------------------------------------------------------------
def print_result(data: dict, by_id: dict) -> None:
    node_id = data.get("node_id")
    node = by_id.get(node_id) if isinstance(node_id, int) else None
    print()
    if node is not None and not node.get("is_uncategorized"):
        path = find_path(node, by_id)
        print(f"🤖 AI 助手：找到了！这属于【{path}】知识点，节点 ID 是 {node['id']}。")
        confidence = data.get("confidence")
        if isinstance(confidence, (int, float)):
            print(f"   置信度：{confidence:.2f}")
        reason = data.get("reason")
        if reason:
            print(f"   理由：{reason}")
    else:
        print("🤖 AI 助手：抱歉，没有找到足够匹配的知识点，建议归入【未分类】节点。")
        reason = data.get("reason")
        if reason:
            print(f"   理由：{reason}")


# ------------------------------------------------------------
# 主流程（多轮循环）
# ------------------------------------------------------------
def main(mock: bool = False) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # 避免 Windows 终端 emoji 乱码
    except Exception:  # noqa: BLE001
        pass

    print("═" * 50)
    print("🤖 AI 学习地图 · 知识点归类助手（终端演示版）")
    print("═" * 50)

    nodes, source = load_nodes()
    by_id = {n["id"]: n for n in nodes}
    # 归类候选排除“未分类”兜底节点，避免模型把问题归到未分类桶
    candidates = [n for n in nodes if not n.get("is_uncategorized")]
    if not candidates:
        print("⚠️ 没有可用的知识点，请先运行： python seed.py")
        return 1

    candidate_text = build_candidate_text(candidates, by_id)
    mode_text = "Mock 模拟（不调用真实 API）" if mock else "真实模型（MaaS DeepSeek-R1）"
    print(f"已加载知识点 {len(candidates)} 个（来源：{source}）")
    print(f"运行模式：{mode_text}")
    print("提示：可连续提问，输入 exit 或 q 退出。")

    while True:
        try:
            raw = input("\n请输入你想找的知识点或问题：")
        except (EOFError, KeyboardInterrupt):
            print("\n👋 已退出。")
            break

        question = raw.strip()
        if is_exit_command(question):
            print("👋 再见！")
            break
        if not question:
            print("⚠️ 输入为空，请重新输入。")
            continue

        print("⏳ 正在请求 AI 归类，请稍候……")
        if mock:
            data, error = mock_classify(question, candidates)
        else:
            data, error = classify(question, candidate_text)

        if error:
            print(f"🤖 AI 助手：{error}")
            continue

        print_result(data, by_id)

    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI 学习地图 · 终端知识点归类演示工具")
    parser.add_argument(
        "--mock",
        action="store_true",
        help="模拟归类，不调用真实大模型（无需 MAAS_API_KEY）",
    )
    args = parser.parse_args()
    sys.exit(main(mock=args.mock))