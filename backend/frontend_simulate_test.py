"""前端联调模拟：以 Learning Map 前端（127.0.0.1:5205）的身份压后端。

前端 model.js / chat.js 的真实请求形态是：
  1) POST /auth/login   表单提交（application/x-www-form-urlencoded）换 JWT；
  2) GET  /subjects     取学科 ID；
  3) POST /qa/ask       带 Bearer token 提问，问题里塞了「教材上下文 + 划选引用 + 格式要求」；
  4) 连环追问时前端自己把上一轮回答拼进本轮问题，本脚本复现这个行为。

用这个脚本能回答三个问题：
  - 3000 字超长问题会不会被 422 拦掉、会不会 500；
  - 4001 字（超过 AskRequest.question 的 4000 上限）是否被正确拒绝；
  - 5 轮「答案套问题」的嵌套提问，后端 _load_history 会不会崩、耗时怎么增长。

用法（先启动后端：uvicorn app.main:app --port 8000）：
    python frontend_simulate_test.py
    python frontend_simulate_test.py --real            # 真调 MaaS，慢，注意限流
    python frontend_simulate_test.py --rounds 8        # 追问 8 轮
    python frontend_simulate_test.py --no-truncate     # 不裁剪上一轮 answer，用来找 422 边界
    python frontend_simulate_test.py --base http://127.0.0.1:8000/api/v1

退出码：0 全部符合预期；1 出现 5xx 或非预期状态码；2 连不上后端。
注意：脚本会真实写入 qa_records（默认 mock 模式，不消耗模型额度）。
"""
from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass

import httpx

DEFAULT_BASE = "http://127.0.0.1:8000/api/v1"
QUESTION_LIMIT = 4000  # 与 app/schemas.py 里 AskRequest.question.max_length 保持一致
TRUNCATE_TO = 2600     # 连环追问时裁剪上一轮 answer，保证本轮问题不越过 4000

# 模拟「划选整页 PDF」用的中文正文，长度约 130 字符，循环拼接到目标长度
PDF_PAGE_TEXT = (
    "第10章 数组和指针。函数原型 void sum_arr(int *ar, int n) 中，数组形参实际被调整为"
    "指向 int 的指针；因此在函数内部 sizeof ar 得到的是指针大小，而在定义处 sizeof arr "
    "得到的是整个数组的字节数。把元素个数作为独立参数传入，可以避免这种退化带来的越界读取，"
    "也便于在多维数组场景下书写正确的步长。"
)

# 与前端 model.js 拼在问题末尾的格式要求完全一致
FORMAT_TAIL = (
    "\n请在解答正文末尾、归类信息之前另起两行，"
    "分别写「知识标题：」和「学习要点：」，提炼本轮核心概念和一条独立可读的结论。"
)


@dataclass
class Result:
    """一次请求的结果，用于最后汇总。"""

    step: str
    status: int | None
    seconds: float
    expected: tuple[int, ...]
    note: str = ""

    @property
    def passed(self) -> bool:
        return self.status is not None and self.status in self.expected


def utf8_stdout() -> None:
    """Windows 控制台默认 GBK，打印 ✅ 会 UnicodeEncodeError，这里强制 UTF-8。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001 - 老版本解释器或非 TTY 环境直接跳过
        pass


def send(client: httpx.Client, method: str, url: str, **kwargs):
    """发一次请求，返回 (响应 | None, 耗时秒, 错误信息)。"""
    start = time.perf_counter()
    try:
        resp = client.request(method, url, **kwargs)
    except httpx.HTTPError as exc:
        return None, time.perf_counter() - start, f"{type(exc).__name__}: {exc}"
    return resp, time.perf_counter() - start, ""


def report(res: Result) -> None:
    flag = "✅" if res.passed else "❌"
    status = res.status if res.status is not None else "ERR"
    tail = f" | {res.note}" if res.note else ""
    print(f"{flag} {res.step} | {status} | {res.seconds:.3f}s{tail}")


def brief(text: str | None, width: int = 32) -> str:
    text = (text or "").replace("\n", " ").strip()
    return text[:width] + ("…" if len(text) > width else "")


def safe_json(resp: httpx.Response) -> dict:
    try:
        data = resp.json()
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001 - 500 时可能是 HTML 或纯文本
        return {}


def build_question(total: int, tail: str = FORMAT_TAIL) -> str:
    """构造恰好 total 个字符的问题，模拟前端把整页 PDF 塞进 question。"""
    head = "C Primer Plus 中文第 6 版，PDF 第 312 页，主题「数组传参」。引用："
    body_len = max(0, total - len(head) - len(tail))
    body = (PDF_PAGE_TEXT * (body_len // len(PDF_PAGE_TEXT) + 1))[:body_len]
    return (head + body + tail)[:total]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="模拟前端请求，测试后端极限")
    parser.add_argument("--base", default=DEFAULT_BASE, help="后端 API 根地址")
    parser.add_argument("--username", default="demo", help="登录账号")
    parser.add_argument("--password", default="demo123", help="登录密码")
    parser.add_argument("--subject", type=int, default=None, help="学科 ID，默认取列表第一个")
    parser.add_argument("--rounds", type=int, default=5, help="连环追问轮数，默认 5")
    parser.add_argument("--real", action="store_true", help="调用真实大模型（默认走 Mock）")
    parser.add_argument(
        "--no-truncate",
        action="store_true",
        help="不裁剪上一轮回答，用于观察问到第几轮会撞上 4000 字上限",
    )
    parser.add_argument("--timeout", type=float, default=120.0, help="单请求超时秒数")
    return parser.parse_args()


def main() -> int:
    utf8_stdout()
    args = parse_args()
    base = args.base.rstrip("/")
    mock = not args.real
    results: list[Result] = []

    print(f"目标后端：{base} | 模式：{'Mock' if mock else '真实大模型'} | 追问 {args.rounds} 轮")
    print("-" * 78)

    timeout = httpx.Timeout(args.timeout, connect=5.0)
    with httpx.Client(timeout=timeout) as client:
        # ---------- A. 健康检查 ----------
        resp, secs, err = send(client, "GET", f"{base}/health")
        if resp is None:
            print(f"❌ [A] 健康检查 | ERR | {secs:.3f}s | {err}")
            print("\n后端没起来或端口不对。请先执行：uvicorn app.main:app --port 8000")
            return 2
        result = Result("[A] 健康检查", resp.status_code, secs, (200,))
        report(result)
        results.append(result)

        # ---------- B. 登录（必须是 form-urlencoded） ----------
        resp, secs, err = send(
            client,
            "POST",
            f"{base}/auth/login",
            data={"username": args.username, "password": args.password},
        )
        status = resp.status_code if resp else None
        token = ""
        if resp is not None and resp.status_code == 200:
            token = safe_json(resp).get("access_token", "")
        note = f"token={brief(token, 18)}" if token else (err or brief(resp.text if resp else ""))
        result = Result("[B] 登录(form)", status, secs, (200,), note)
        report(result)
        results.append(result)
        if not token:
            print("\n登录失败：请确认已执行 seed.py（演示账号 demo/demo123），并检查表单字段名。")
            return 1

        auth = {"Authorization": f"Bearer {token}"}

        # ---------- C. 学科列表 ----------
        resp, secs, err = send(client, "GET", f"{base}/subjects")
        subjects = resp.json() if resp is not None and resp.status_code == 200 else []
        subject_id = args.subject if args.subject is not None else (
            subjects[0]["id"] if subjects else None
        )
        names = ", ".join(f"{s['id']}:{s['name']}" for s in subjects[:3])
        result = Result(
            "[C] 学科列表",
            resp.status_code if resp else None,
            secs,
            (200,),
            f"选用 subject_id={subject_id}（{names}）" if subject_id else "没有学科",
        )
        report(result)
        results.append(result)
        if subject_id is None:
            print("\n没有可用学科：请先执行 seed.py 或调用 POST /subjects 建一个。")
            return 1

        payload_base = {"subject_id": subject_id, "mock": mock}

        # ---------- D. 3000 字超长问题 ----------
        long_q = build_question(3000)
        resp, secs, err = send(
            client, "POST", f"{base}/qa/ask", headers=auth, json={**payload_base, "question": long_q}
        )
        body = safe_json(resp) if resp is not None else {}
        classification = body.get("classification") or {}
        note = (
            f"question={len(long_q)}字 answer={len(body.get('answer') or '')}字 "
            f"node={classification.get('node_name')} mock={body.get('mock')}"
            if resp is not None and resp.status_code == 200
            else (err or brief(resp.text if resp else ""))
        )
        result = Result("[D] 3000 字问题", resp.status_code if resp else None, secs, (200,), note)
        report(result)
        results.append(result)
        if result.status == 422:
            print("    ↑ 422 说明 question 上限仍小于 3000，检查 schemas.py 的 max_length。")
        elif result.status and result.status >= 500:
            print("    ↑ 5xx 是后端异常，需要看 uvicorn 控制台堆栈。")

        # ---------- E. 4001 字边界（应当被 422 拒绝） ----------
        over_q = build_question(QUESTION_LIMIT + 1)
        resp, secs, err = send(
            client, "POST", f"{base}/qa/ask", headers=auth, json={**payload_base, "question": over_q}
        )
        result = Result(
            f"[E] {QUESTION_LIMIT + 1} 字越界",
            resp.status_code if resp else None,
            secs,
            (422,),
            f"question={len(over_q)}字（期望 422）",
        )
        report(result)
        results.append(result)

        # ---------- F. 连环追问：把上一轮 answer 拼进本轮 question ----------
        prev_answer = ""
        round_results: list[Result] = []
        for i in range(1, args.rounds + 1):
            core = (
                f"第{i}轮追问：为什么数组传入函数后 sizeof 会变小？"
                f"请结合上一轮回答继续解释，不要重复原文。"
            )
            if prev_answer:
                merged = prev_answer if args.no_truncate else prev_answer[:TRUNCATE_TO]
                question = f"上一轮回答：{merged}\n当前问题：{core}{FORMAT_TAIL}"
            else:
                question = f"{core}{FORMAT_TAIL}"

            resp, secs, err = send(
                client,
                "POST",
                f"{base}/qa/ask",
                headers=auth,
                json={**payload_base, "question": question},
            )
            data = safe_json(resp) if resp is not None else {}
            answer = data.get("answer") or ""
            node = (data.get("classification") or {}).get("node_name")
            note = (
                f"question={len(question)}字 answer={len(answer)}字 node={node} "
                f"qa_id={data.get('qa_id')}"
                if data
                else (err or "未返回 JSON")
            )
            result = Result(
                f"[F{i}] 嵌套追问",
                resp.status_code if resp else None,
                secs,
                (200,),
                note,
            )
            report(result)
            results.append(result)
            round_results.append(result)

            if result.status == 422:
                if args.no_truncate:
                    print(
                        f"    ↑ 第 {i} 轮问题 {len(question)} 字超过 {QUESTION_LIMIT} 上限，"
                        "这就是前端拼完整 answer 时会踩到的边界。"
                    )
                else:
                    print("    ↑ 截断模式下仍 422，说明 TRUNCATE_TO 需要调小。")
                break
            if resp is None or resp.status_code != 200:
                print(f"    ↑ 本轮失败，停止追问：{note}")
                break
            prev_answer = answer
            time.sleep(0.2)  # 给 SQLite 一点写入间隔，避免模拟并发时偶发锁等待

        # ---------- G. 校验嵌套确实落库（历史链路的间接验证） ----------
        resp, secs, err = send(
            client,
            "GET",
            f"{base}/qa/records",
            headers=auth,
            params={"subject_id": subject_id, "limit": 50},
        )
        records = resp.json() if resp is not None and resp.status_code == 200 else []
        nested = [r for r in records if (r.get("question") or "").startswith("上一轮回答：")]
        result = Result(
            "[G] 嵌套记录落库",
            resp.status_code if resp else None,
            secs,
            (200,),
            f"最近 50 条里含「上一轮回答：」前缀的有 {len(nested)} 条",
        )
        report(result)
        results.append(result)
        if len(nested) < max(1, args.rounds - 1):
            print("    ↑ 数量偏少：可能有轮次失败，或 qa_records 被其它记录挤出了前 50 条。")

    # ---------- 汇总 ----------
    print("-" * 78)
    ok = sum(1 for r in results if r.passed)
    server_err = [r for r in results if r.status is not None and r.status >= 500]
    failed = [r for r in results if not r.passed]
    slowest = max(results, key=lambda r: r.seconds)
    total_secs = sum(r.seconds for r in results)

    print(f"共 {len(results)} 次请求 | 符合预期 {ok} | 不符合 {len(failed)} | 5xx {len(server_err)}")
    print(f"总耗时 {total_secs:.2f}s | 最慢 {slowest.step} {slowest.seconds:.3f}s")
    if failed:
        print("不符合预期的步骤：")
        for r in failed:
            print(f"  - {r.step} -> {r.status}（期望 {r.expected}）{r.note}")

    # 结论按关键用例给出，方便直接贴到联调记录里
    long_ok = next((r for r in results if r.step.startswith("[D]")), None)
    over_ok = next((r for r in results if r.step.startswith("[E]")), None)
    nest_failed = [r for r in round_results if not r.passed]
    print("结论：")
    if long_ok and long_ok.status == 200:
        print("  ✅ 3000 字超长问题正常返回 200，未触发 422/500")
    elif long_ok:
        print(f"  ❌ 3000 字问题返回 {long_ok.status}，需要检查 max_length / 服务端异常")
    if over_ok and over_ok.status == 422:
        print(f"  ✅ {QUESTION_LIMIT + 1} 字越界被 422 正确拦截，上限生效")
    elif over_ok:
        print(f"  ⚠️ {QUESTION_LIMIT + 1} 字返回 {over_ok.status}，上限可能未生效")
    if not nest_failed:
        print(f"  ✅ {len(round_results)} 轮嵌套追问全部 200，_load_history 未崩溃")
        growth = [r.note for r in round_results if "question=" in r.note]
        if growth:
            print(f"     问题长度变化：{' -> '.join(g.split(' ')[0] for g in growth)}")
    else:
        print(f"  ❌ 嵌套追问有 {len(nest_failed)} 轮失败，见上方明细")

    if server_err:
        print("  ❌ 出现 5xx，请到 uvicorn 控制台查看堆栈")
        return 1
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())