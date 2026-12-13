"""流式接口测试脚本：通过 TestClient 消费 SSE，打印逐字接收过程。

用法：
    python test_stream.py            # 取第一个学科，Mock 模式
    python test_stream.py 2          # 指定 subject_id
    python test_stream.py 2 real     # 指定学科并尝试真实模型（需 .env 配置 MAAS_API_KEY）
"""
import json
import sys

from fastapi.testclient import TestClient

from app.main import app


def main() -> int:
    subject_id = int(sys.argv[1]) if len(sys.argv) > 1 else None
    use_mock = not (len(sys.argv) > 2 and sys.argv[2].lower() == "real")

    with TestClient(app) as client:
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
        with client.stream("POST", "/api/v1/qa/ask/stream", json=payload) as resp:
            print("HTTP", resp.status_code, "| content-type:", resp.headers.get("content-type"))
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
                        print("\n❌ 服务端返回错误")

    print("\n===== 拼接后的完整回答 =====\n")
    print(full_answer)
    if done_info:
        print("\n===== done 元数据 =====")
        print(json.dumps(done_info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())