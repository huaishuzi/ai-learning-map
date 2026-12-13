"""流式接口测试脚本：先登录拿 JWT，再通过 TestClient 消费 SSE。

用法（在 backend/ 目录运行）：
    python test_stream.py            # 取第一个学科，Mock 模式
    python test_stream.py 2          # 指定 subject_id
    python test_stream.py 2 real     # 指定学科并调用真实模型（需 backend/.env 配置 MAAS_API_KEY）

说明：/api/v1/qa/ask/stream 需要登录，本脚本会自动用 demo/demo123 换取 token 并带上
     Authorization 头。若提示登录失败，请先在 backend/ 目录运行：
         python seed.py --reset
"""
import json
import sys

from fastapi.testclient import TestClient

from app.main import app


def _login(client) -> str | None:
    """用演示账号登录，返回 access_token；失败返回 None。"""
    r = client.post("/api/v1/auth/login", data={"username": "demo", "password": "demo123"})
    if r.status_code != 200:
        print(f"❌ 登录失败：HTTP {r.status_code} | {r.text}")
        print("   请先在 backend/ 目录运行： python seed.py --reset（确保 demo/demo123 存在）")
        return None
    return r.json()["access_token"]


def main() -> int:
    subject_id = int(sys.argv[1]) if len(sys.argv) > 1 else None
    use_mock = not (len(sys.argv) > 2 and sys.argv[2].lower() == "real")

    with TestClient(app) as client:
        token = _login(client)
        if token is None:
            return 1
        headers = {"Authorization": f"Bearer {token}"}

        if subject_id is None:
            subs = client.get("/api/v1/subjects").json()
            if not subs:
                print("⚠️ 没有学科，请先运行： python seed.py")
                return 1
            subject_id = subs[0]["id"]

        print(f"== 使用 subject_id={subject_id}，mock={use_mock}，开始流式提问 ==\n")
        payload = {"subject_id": subject_id, "question": "按键抖动怎么消除", "mock": use_mock}

        full_answer = ""
        done_info = None
        error_msg = None

        with client.stream(
            "POST", "/api/v1/qa/ask/stream", json=payload, headers=headers
        ) as resp:
            print("HTTP", resp.status_code, "| content-type:", resp.headers.get("content-type"))
            if resp.status_code == 401:
                print("❌ 401：鉴权失败（token 无效/过期）")
                return 1
            if resp.status_code >= 400:
                print("❌ 请求失败，响应体：", resp.read().decode("utf-8", "replace"))
                return 1

            event = "message"
            for line in resp.iter_lines():
                if isinstance(line, bytes):
                    line = line.decode("utf-8")
                if line == "":
                    event = "message"
                    continue
                if line.startswith("event:"):
                    event = line[len("event:"):].strip()
                    print(f"\n[event] {event}")
                elif line.startswith("data:"):
                    data_str = line[len("data:"):].strip()
                    print(f"  data: {data_str}")
                    if event == "message":
                        try:
                            full_answer += json.loads(data_str).get("delta", "")
                        except json.JSONDecodeError:
                            pass
                    elif event == "done":
                        done_info = json.loads(data_str)
                    elif event == "error":
                        try:
                            error_msg = json.loads(data_str).get("message")
                        except json.JSONDecodeError:
                            error_msg = data_str

    print("\n===== 拼接后的完整回答 =====\n")
    print(full_answer)
    if error_msg:
        print("\n===== ⚠️ 服务端 error 事件 =====")
        print(error_msg)
    if done_info:
        print("\n===== done 元数据 =====")
        print(json.dumps(done_info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())