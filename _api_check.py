"""临时 API 冒烟测试：用独立 test_api.db，验证知识树、问答（非流式/兜底）、笔记三接口。

运行后打印 ALL_API_TESTS_PASSED；测试结束自动删除 test_api.db。
"""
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
        assert isinstance(tree, list) and tree and "children" in tree[0]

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
        assert body["mock"] is True and body["qa_id"] > 0 and body["answer"]
        assert body["classification"]["status"] == "auto"
        assert body["classification"]["node_id"] is not None
        print("✅ /qa/ask(mock) ->", body["classification"]["status"], "node=", body["classification"]["node_name"])

        # 4) 兜底分支
        orig = llm.mock_outcome
        llm.mock_outcome = lambda q, c: {
            "answer": "无法归类测试", "node_id": None, "node_name": None,
            "confidence": 0.0, "reason": "测试兜底",
        }
        try:
            r = client.post("/api/v1/qa/ask", json={"subject_id": sid, "question": "完全无关xyz", "mock": True})
            b2 = r.json()
            assert r.status_code == 200, r.text
            assert b2["classification"]["status"] == "fallback_unclassified"
            assert b2["classification"]["node_name"] == "未分类"
        finally:
            llm.mock_outcome = orig
        print("✅ /qa/ask(fallback) -> fallback_unclassified 落未分类")

        # 5) 404 / 422
        assert client.get("/api/v1/subjects/999999/tree").status_code == 404
        assert client.post("/api/v1/qa/ask", json={"subject_id": 999999, "question": "x", "mock": True}).status_code == 404
        assert client.post("/api/v1/qa/ask", json={"subject_id": sid, "question": "", "mock": True}).status_code == 422
        print("✅ 404 / 422 校验通过")

        # ---------- 笔记接口 ----------
        # 取一条预设块及其所属节点/学科，供后续测试引用
        with SessionLocal() as db:
            block = db.scalar(select(models.PresetNoteBlock))
            assert block is not None, "种子数据里没有预设笔记块"
            bnode = db.get(models.KnowledgeNode, block.node_id)
            note_subject_id = bnode.subject_id
            block_node_id = bnode.id
            block_id = block.id
            block_content = block.content
            qa_rec = db.scalar(select(models.QARecord))
            qa_rec_id = qa_rec.id if qa_rec else None

        # 6) 预设笔记块列表
        r = client.get(f"/api/v1/nodes/{block_node_id}/preset-blocks")
        assert r.status_code == 200, r.text
        blocks = r.json()
        assert len(blocks) >= 1 and blocks[0]["node_id"] == block_node_id
        print(f"✅ /nodes/{block_node_id}/preset-blocks -> {len(blocks)} 个预设块")

        # 6.1) 知识点不存在 -> 404
        assert client.get("/api/v1/nodes/999999/preset-blocks").status_code == 404

        # 7) 新建个人笔记（含 preset + qa 两个片段）
        note_payload = {
            "subject_id": note_subject_id,
            "node_id": block_node_id,
            "title": "我的复习笔记",
            "items": [
                {
                    "source_type": "preset", "source_id": block_id, "title": "预设片段",
                    "content_snapshot": block_content, "sort_order": 0,
                },
                {
                    "source_type": "qa", "source_id": qa_rec_id, "title": "AI 片段",
                    "content_snapshot": "AI 回答的片段内容", "sort_order": 1,
                },
            ],
        }
        r = client.post("/api/v1/notes", json=note_payload)
        assert r.status_code == 201, r.text
        note = r.json()
        assert note["id"] > 0 and len(note["items"]) == 2
        assert note["content"] and block_content in note["content"]
        note_id = note["id"]
        print(f"✅ POST /notes -> note_id={note_id}, items={len(note['items'])}")

        # 8) 笔记列表 & 按学科过滤
        r = client.get("/api/v1/notes")
        assert r.status_code == 200 and any(n["id"] == note_id for n in r.json())
        r = client.get(f"/api/v1/notes?subject_id={note_subject_id}")
        assert r.status_code == 200 and any(n["id"] == note_id for n in r.json())
        print("✅ GET /notes（含 subject_id 过滤）通过")

        # 9) 非法来源类型 -> 400；学科不存在 -> 404
        bad = {"subject_id": note_subject_id, "title": "x", "items": [{"source_type": "bad", "content_snapshot": "y"}]}
        assert client.post("/api/v1/notes", json=bad).status_code == 400
        assert client.post("/api/v1/notes", json={"subject_id": 999999, "title": "x"}).status_code == 404
        print("✅ 笔记非法入参校验通过")

    # 10) 落库校验
    with SessionLocal() as db:
        qa_cnt = db.scalar(select(func.count()).select_from(models.QARecord))
        note_cnt = db.scalar(select(func.count()).select_from(models.UserNote))
        item_cnt = db.scalar(select(func.count()).select_from(models.UserNoteItem))
        assert qa_cnt >= 2 and note_cnt >= 1 and item_cnt >= 2
    print(f"✅ 落库：qa_records {qa_cnt} 条 | user_notes {note_cnt} 条 | user_note_items {item_cnt} 条")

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