"""临时 API 冒烟测试：用独立 test_api.db，验证 qa/ask、subjects/tree、404 与兜底分支。运行后删除。"""
import os
import sys

TEST_DB = "test_api.db"


def cleanup():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


def main():
    os.environ["DATABASE_URL"] = f"sqlite:///./{TEST_DB}"
    os.environ["DEBUG"] = "false"
    cleanup()

    import seed as seed_module  # 使用测试库写入演示数据

    seed_module.seed(reset=True)

    from fastapi.testclient import TestClient
    from sqlalchemy import func, select

    import app.models as models
    import app.services.llm as llm
    from app.database import SessionLocal, engine
    from app.main import app

    with TestClient(app) as client:
        # 1) 学科列表
        r = client.get("/api/v1/subjects")
        assert r.status_code == 200, r.text
        subjects = r.json()
        assert len(subjects) == 2, subjects
        sid = subjects[0]["id"]
        print("✅ /subjects ->", [(s["id"], s["name"]) for s in subjects])

        # 2) 知识树（嵌套）
        r = client.get(f"/api/v1/subjects/{sid}/tree")
        assert r.status_code == 200, r.text
        tree = r.json()
        assert isinstance(tree, list) and tree, tree
        assert "children" in tree[0]
        assert len(tree[0]["children"]) > 0
        # 递归确认存在“未分类”兜底节点
        def has_uncat(nodes):
            for nd in nodes:
                if nd["is_uncategorized"]:
                    return True
                if has_uncat(nd.get("children", [])):
                    return True
            return False
        assert has_uncat(tree), "知识树中缺少未分类兜底节点"
        print(f"✅ /subjects/{sid}/tree -> 根[{tree[0]['name']}] 子节点数={len(tree[0]['children'])}")

        # 3) 提问（Mock，正常归类 auto）
        r = client.post("/api/v1/qa/ask", json={"subject_id": sid, "question": "按键抖动怎么消除", "mock": True})
        assert r.status_code == 200, r.text
        body = r.json()
        print("✅ /qa/ask(mock) ->", body["classification"], "| mock=", body["mock"])
        assert body["mock"] is True
        assert body["qa_id"] > 0
        assert body["answer"]
        assert body["classification"]["status"] == "auto"
        assert body["classification"]["node_id"] is not None

        # 4) 兜底分支：把 mock_outcome 打成 node_id=None，应落未分类
        orig = llm.mock_outcome
        llm.mock_outcome = lambda q, c: {
            "answer": "无法归类测试", "node_id": None, "node_name": None,
            "confidence": 0.0, "reason": "测试兜底",
        }
        try:
            r = client.post("/api/v1/qa/ask", json={"subject_id": sid, "question": "完全无关xyz", "mock": True})
            b2 = r.json()
            print("✅ /qa/ask(fallback) ->", b2["classification"])
            assert r.status_code == 200, r.text
            assert b2["classification"]["status"] == "fallback_unclassified"
            assert b2["classification"]["node_name"] == "未分类"
        finally:
            llm.mock_outcome = orig

        # 5) 404：学科不存在
        assert client.get("/api/v1/subjects/999999/tree").status_code == 404
        assert client.post("/api/v1/qa/ask", json={"subject_id": 999999, "question": "x", "mock": True}).status_code == 404
        # 6) 422：空问题（Pydantic 校验）
        assert client.post("/api/v1/qa/ask", json={"subject_id": sid, "question": "", "mock": True}).status_code == 422
        print("✅ 404 / 422 校验通过")

    # 7) 落库校验：qa_records 至少 2 条
    with SessionLocal() as db:
        qa_cnt = db.scalar(select(func.count()).select_from(models.QARecord))
        assert qa_cnt >= 2, qa_cnt
        # 确认 fallback 记录存在
        fb = db.scalar(
            select(func.count()).select_from(models.QARecord).where(
                models.QARecord.classification_status == "fallback_unclassified"
            )
        )
        assert fb >= 1
    print(f"✅ qa_records 落库：总 {qa_cnt} 条，fallback {fb} 条")

    engine.dispose()
    cleanup()
    print("ALL_API_TESTS_PASSED")


if __name__ == "__main__":
    try:
        main()
    finally:
        try:
            from app.database import engine as _e
            _e.dispose()
        except Exception:  # noqa: BLE001
            pass
        cleanup()