"""限流冒烟测试：用独立 test_rate.db 验证 /qa/ask 与 /qa/ask/stream 的限流。

规则：每个 IP 每分钟 5 次（QA_RATE_LIMIT=5/minute）。
预期：每个端点前 5 次返回 200，第 6 次返回 429（两个端点各自独立计数）。
运行：python _rate_limit_check.py
"""
import os

TEST_DB = "test_rate.db"


def cleanup():
    """释放数据库连接后再删除测试库。

    Windows 下 SQLite 文件仍被连接池占用时，直接 os.remove 会抛
    PermissionError: [WinError 32]；因此先 dispose 引擎，删除失败也忽略
    （残留的测试库不影响测试结论，下次运行开头的 cleanup 会再尝试删除）。
    """
    try:
        from app.database import engine

        engine.dispose()
    except Exception:  # noqa: BLE001
        pass

    if os.path.exists(TEST_DB):
        try:
            os.remove(TEST_DB)
        except Exception:  # noqa: BLE001
            pass


def main():
    os.environ["DATABASE_URL"] = f"sqlite:///./{TEST_DB}"
    os.environ["DEBUG"] = "false"
    os.environ["QA_RATE_LIMIT"] = "5/minute"
    cleanup()

    import seed as seed_module  # 写入演示数据（demo/demo123）

    seed_module.seed(reset=True)

    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        r = client.post("/api/v1/auth/login", data={"username": "demo", "password": "demo123"})
        assert r.status_code == 200, r.text
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        sid = client.get("/api/v1/subjects").json()[0]["id"]

        # 非流式：前 5 次 200，第 6 次 429
        codes = []
        for i in range(6):
            r = client.post(
                "/api/v1/qa/ask",
                json={"subject_id": sid, "question": f"按键抖动怎么消除 {i}", "mock": True},
                headers=headers,
            )
            codes.append(r.status_code)
            if r.status_code == 429:
                assert "Rate limit" in r.text, r.text
        assert codes == [200, 200, 200, 200, 200, 429], codes
        print(f"✅ /qa/ask 限流生效：{codes}（第 6 次 429）")

        # 流式：独立计数，同样前 5 次 200、第 6 次 429
        codes = []
        for i in range(6):
            r = client.post(
                "/api/v1/qa/ask/stream",
                json={"subject_id": sid, "question": f"流式限流 {i}", "mock": True},
                headers=headers,
            )
            codes.append(r.status_code)
        assert codes == [200, 200, 200, 200, 200, 429], codes
        print(f"✅ /qa/ask/stream 限流生效：{codes}（第 6 次 429）")


if __name__ == "__main__":
    try:
        main()
    finally:
        cleanup()
        print("RATE_LIMIT_TESTS_PASSED")