"""临时 API 冒烟测试：用独立 test_api.db，验证认证、知识树、问答（非流式/兜底）、笔记三接口。

需先安装依赖：python-jose[cryptography]、passlib[bcrypt]、bcrypt==4.0.1、python-multipart。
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
    # 冒烟测试会多次调用问答接口，调高限额避免被限流干扰；限流另由 _rate_limit_check.py 验证
    os.environ["QA_RATE_LIMIT"] = "1000/minute"
    cleanup()

    import seed as seed_module  # 使用测试库写入演示数据（demo/demo123 已 bcrypt 哈希）

    seed_module.seed(reset=True)

    from fastapi.testclient import TestClient
    from sqlalchemy import func, select

    import app.models as models
    import app.services.llm as llm
    from app.database import SessionLocal, engine
    from app.main import app

    with TestClient(app) as client:
        # ===== 认证 =====
        # 健康检查（公开）
        assert client.get("/api/v1/health").status_code == 200

        # 注册新用户
        r = client.post(
            "/api/v1/auth/register",
            json={"username": "alice", "password": "alice123", "email": "alice@example.com"},
        )
        assert r.status_code == 201, r.text
        assert r.json()["username"] == "alice"
        # 重复用户名 -> 400
        assert client.post(
            "/api/v1/auth/register", json={"username": "alice", "password": "alice123"}
        ).status_code == 400
        print("✅ 注册 + 重复名校验通过")

        # 登录（demo/demo123）拿 token
        r = client.post("/api/v1/auth/login", data={"username": "demo", "password": "demo123"})
        assert r.status_code == 200, r.text
        token = r.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        # 错误密码 -> 401
        assert client.post("/api/v1/auth/login", data={"username": "demo", "password": "wrong"}).status_code == 401
        # me
        r = client.get("/api/v1/auth/me", headers=headers)
        assert r.status_code == 200 and r.json()["username"] == "demo"
        print("✅ 登录 / me / 错误密码 401 通过")

        # 未带 token 访问受保护接口 -> 401
        assert client.get("/api/v1/notes").status_code == 401
        assert client.post("/api/v1/qa/ask", json={"subject_id": 1, "question": "x", "mock": True}).status_code == 401
        print("✅ 受保护接口无 token 返回 401")

        # ===== 知识（公开）=====
        subjects = client.get("/api/v1/subjects").json()
        assert len(subjects) == 2
        sid = subjects[0]["id"]
        r = client.get(f"/api/v1/subjects/{sid}/tree")
        assert r.status_code == 200 and r.json()

        # ===== 问答（需 token）=====
        r = client.post(
            "/api/v1/qa/ask",
            json={"subject_id": sid, "question": "按键抖动怎么消除", "mock": True},
            headers=headers,
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["classification"]["status"] == "auto" and body["qa_id"] > 0
        print("✅ /qa/ask(mock) auto ->", body["classification"]["node_name"])

        # 兜底分支
        orig = llm.mock_outcome
        llm.mock_outcome = lambda q, c: {
            "answer": "无法归类测试", "node_id": None, "node_name": None,
            "confidence": 0.0, "reason": "测试兜底",
        }
        try:
            r = client.post(
                "/api/v1/qa/ask",
                json={"subject_id": sid, "question": "完全无关xyz", "mock": True},
                headers=headers,
            )
            b2 = r.json()
            assert b2["classification"]["status"] == "fallback_unclassified"
            assert b2["classification"]["node_name"] == "未分类"
        finally:
            llm.mock_outcome = orig
        print("✅ /qa/ask fallback -> 未分类")

        # 404 / 422
        assert client.post(
            "/api/v1/qa/ask", json={"subject_id": 999999, "question": "x", "mock": True}, headers=headers
        ).status_code == 404
        assert client.post(
            "/api/v1/qa/ask", json={"subject_id": sid, "question": "", "mock": True}, headers=headers
        ).status_code == 422

        # ===== 笔记（需 token）=====
        with SessionLocal() as db:
            block = db.scalar(select(models.PresetNoteBlock))
            bnode = db.get(models.KnowledgeNode, block.node_id)
            note_subject_id = bnode.subject_id
            block_node_id = bnode.id
            block_id = block.id
            block_content = block.content
            qa_rec = db.scalar(select(models.QARecord))
            qa_rec_id = qa_rec.id if qa_rec else None

        r = client.get(f"/api/v1/nodes/{block_node_id}/preset-blocks", headers=headers)
        assert r.status_code == 200 and len(r.json()) >= 1
        assert client.get("/api/v1/nodes/999999/preset-blocks", headers=headers).status_code == 404
        print(f"✅ /nodes/{block_node_id}/preset-blocks 通过")

        note_payload = {
            "subject_id": note_subject_id,
            "node_id": block_node_id,
            "title": "我的复习笔记",
            "items": [
                {"source_type": "preset", "source_id": block_id, "title": "预设片段",
                 "content_snapshot": block_content, "sort_order": 0},
                {"source_type": "qa", "source_id": qa_rec_id, "title": "AI 片段",
                 "content_snapshot": "AI 回答的片段内容", "sort_order": 1},
            ],
        }
        r = client.post("/api/v1/notes", json=note_payload, headers=headers)
        assert r.status_code == 201, r.text
        note = r.json()
        assert note["id"] > 0 and len(note["items"]) == 2 and block_content in note["content"]
        note_id = note["id"]
        print(f"✅ POST /notes -> note_id={note_id}, items={len(note['items'])}")

        r = client.get("/api/v1/notes", headers=headers)
        assert r.status_code == 200 and any(n["id"] == note_id for n in r.json())
        r = client.get(f"/api/v1/notes?subject_id={note_subject_id}", headers=headers)
        assert r.status_code == 200 and any(n["id"] == note_id for n in r.json())
        print("✅ GET /notes（含 subject_id 过滤）通过")

        bad = {"subject_id": note_subject_id, "title": "x", "items": [{"source_type": "bad", "content_snapshot": "y"}]}
        assert client.post("/api/v1/notes", json=bad, headers=headers).status_code == 400
        print("✅ 笔记非法来源类型 -> 400")

        # ===== 拼装册（需 token）=====
        assert client.get("/api/v1/notebooks").status_code == 401

        r = client.post(
            "/api/v1/notebooks",
            json={"title": "期末复习册", "description": "把重点笔记汇总成册"},
            headers=headers,
        )
        assert r.status_code == 201, r.text
        nb = r.json()
        assert nb["id"] > 0 and nb["note_count"] == 0 and nb["title"] == "期末复习册"
        nb_id = nb["id"]
        print(f"✅ POST /notebooks -> notebook_id={nb_id}")

        r = client.get("/api/v1/notebooks", headers=headers)
        assert r.status_code == 200
        row = next(n for n in r.json() if n["id"] == nb_id)
        assert row["note_count"] == 0
        print("✅ GET /notebooks 初始 note_count=0")

        # 把前面创建的笔记加入拼装册
        r = client.post(
            f"/api/v1/notebooks/{nb_id}/items", json={"note_id": note_id}, headers=headers
        )
        assert r.status_code == 200, r.text
        detail = r.json()
        assert detail["id"] == nb_id
        assert any(n["id"] == note_id and n["notebook_id"] == nb_id for n in detail["notes"])
        print(f"✅ POST /notebooks/{nb_id}/items -> 笔记 {note_id} 入册")

        r = client.get("/api/v1/notebooks", headers=headers)
        row = next(n for n in r.json() if n["id"] == nb_id)
        assert row["note_count"] == 1
        r = client.get(f"/api/v1/notebooks/{nb_id}", headers=headers)
        assert r.status_code == 200 and len(r.json()["notes"]) == 1
        print("✅ 列表 note_count=1 / 详情含 1 篇笔记")

        # 归属校验：alice 看不到、也改不了 demo 的册子与笔记
        r = client.post("/api/v1/auth/login", data={"username": "alice", "password": "alice123"})
        assert r.status_code == 200, r.text
        alice_headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        assert client.get(f"/api/v1/notebooks/{nb_id}", headers=alice_headers).status_code == 404
        assert client.post(
            f"/api/v1/notebooks/{nb_id}/items", json={"note_id": note_id}, headers=alice_headers
        ).status_code == 404

        # 404 / 422
        assert client.get("/api/v1/notebooks/999999", headers=headers).status_code == 404
        assert client.post(
            "/api/v1/notebooks/999999/items", json={"note_id": note_id}, headers=headers
        ).status_code == 404
        assert client.post(
            f"/api/v1/notebooks/{nb_id}/items", json={"note_id": 999999}, headers=headers
        ).status_code == 404
        assert client.post("/api/v1/notebooks", json={"title": ""}, headers=headers).status_code == 422
        print("✅ 拼装册归属 404 / 不存在 404 / 空标题 422 通过")

        # ===== 笔记片段溯源（P3）=====
        preset_item = next(i for i in note["items"] if i["source_type"] == "preset")
        qa_item = next(i for i in note["items"] if i["source_type"] == "qa")

        # preset -> 预设块原文
        r = client.get(f"/api/v1/notes/items/{preset_item['id']}/source", headers=headers)
        assert r.status_code == 200, r.text
        src = r.json()
        assert src["source_type"] == "preset"
        assert src["source"]["id"] == block_id
        assert src["source"]["content"] == block_content
        print(f"✅ 溯源 preset -> 预设块 #{block_id}（标题：{src['source']['title']}）")

        # qa -> 完整问答（含原问题与完整回答）
        r = client.get(f"/api/v1/notes/items/{qa_item['id']}/source", headers=headers)
        assert r.status_code == 200, r.text
        src = r.json()
        assert src["source_type"] == "qa"
        assert src["source"]["id"] == qa_rec_id
        assert src["source"]["question"] and src["source"]["answer"]
        print(f"✅ 溯源 qa -> QA#{qa_rec_id}（问题：{src['source']['question'][:12]}…）")

        # 未登录 -> 401；他人片段 -> 404；片段不存在 -> 404
        assert client.get(f"/api/v1/notes/items/{preset_item['id']}/source").status_code == 401
        assert client.get(
            f"/api/v1/notes/items/{preset_item['id']}/source", headers=alice_headers
        ).status_code == 404
        assert client.get("/api/v1/notes/items/999999/source", headers=headers).status_code == 404

        # 手写片段无出处 -> 400
        r = client.post(
            "/api/v1/notes",
            json={
                "subject_id": note_subject_id,
                "title": "纯手写笔记",
                "items": [{"source_type": "manual", "content_snapshot": "纯手写内容"}],
            },
            headers=headers,
        )
        assert r.status_code == 201, r.text
        manual_item_id = r.json()["items"][0]["id"]
        assert client.get(
            f"/api/v1/notes/items/{manual_item_id}/source", headers=headers
        ).status_code == 400
        print("✅ 溯源 manual -> 400 / 他人片段 404 / 不存在 404 通过")

        # ===== 自定义学科与知识点（P1-1）=====
        assert client.post("/api/v1/subjects", json={"name": "x"}).status_code == 401
        assert client.post("/api/v1/nodes", json={"subject_id": 1, "name": "x"}).status_code == 401

        r = client.post(
            "/api/v1/subjects",
            json={"name": "编译原理", "description": "自定义测试学科"},
            headers=headers,
        )
        assert r.status_code == 201, r.text
        new_subject = r.json()
        assert new_subject["name"] == "编译原理"
        new_sid = new_subject["id"]
        assert any(s["id"] == new_sid for s in client.get("/api/v1/subjects").json())

        # 不传 parent_id -> 自动作为根节点
        r = client.post(
            "/api/v1/nodes",
            json={"subject_id": new_sid, "name": "词法分析"},
            headers=headers,
        )
        assert r.status_code == 201, r.text
        root_node = r.json()
        assert root_node["parent_id"] is None
        assert root_node["depth"] == 0 and root_node["node_type"] == "root"

        # 传 parent_id -> 子节点
        r = client.post(
            "/api/v1/nodes",
            json={"subject_id": new_sid, "parent_id": root_node["id"], "name": "正则表达式"},
            headers=headers,
        )
        assert r.status_code == 201, r.text
        child_node = r.json()
        assert child_node["parent_id"] == root_node["id"]
        assert child_node["depth"] == 1 and child_node["node_type"] == "leaf"

        tree = client.get(f"/api/v1/subjects/{new_sid}/tree").json()
        assert len(tree) == 1 and tree[0]["name"] == "词法分析"
        assert tree[0]["children"][0]["name"] == "正则表达式"

        # 404 / 400
        assert client.post(
            "/api/v1/nodes", json={"subject_id": 999999, "name": "x"}, headers=headers
        ).status_code == 404
        assert client.post(
            "/api/v1/nodes",
            json={"subject_id": new_sid, "parent_id": 999999, "name": "x"},
            headers=headers,
        ).status_code == 404
        assert client.post(
            "/api/v1/nodes",
            json={"subject_id": new_sid, "parent_id": block_node_id, "name": "跨学科"},
            headers=headers,
        ).status_code == 400
        print(f"✅ 新建学科 #{new_sid} + 知识点（根/子节点），404/400 校验通过")

        # ===== 拼装册 Markdown 导出（P1-2）=====
        assert client.get(f"/api/v1/notebooks/{nb_id}/export").status_code == 401
        assert client.get(
            f"/api/v1/notebooks/{nb_id}/export", headers=alice_headers
        ).status_code == 404

        r = client.get(f"/api/v1/notebooks/{nb_id}/export", headers=headers)
        assert r.status_code == 200, r.text
        md = r.json()["markdown"]
        assert md.startswith("# 期末复习册"), md[:40]
        assert f"## {note['title']}" in md
        assert block_content in md
        assert "AI 回答的片段内容" in md
        assert md.index(block_content) < md.index("AI 回答的片段内容")
        print("✅ 导出 Markdown：标题层级与片段顺序正确")

        # ===== 笔记 / 问答模糊搜索（P1-3）=====
        r = client.get("/api/v1/notes?keyword=纯手写内容", headers=headers)
        assert r.status_code == 200
        assert any(n["title"] == "纯手写笔记" for n in r.json())
        assert client.get("/api/v1/notes?keyword=一定搜不到xyz", headers=headers).json() == []

        r = client.get("/api/v1/qa/records?keyword=二叉树", headers=headers)
        assert r.status_code == 200, r.text
        assert len(r.json()) >= 1
        assert all(
            "二叉树" in q["question"] or "二叉树" in (q["answer"] or "") for q in r.json()
        )
        assert client.get("/api/v1/qa/records?keyword=一定搜不到xyz", headers=headers).json() == []
        assert client.get("/api/v1/qa/records").status_code == 401
        print("✅ 笔记 / 问答 keyword 模糊搜索通过")

    # 落库校验
    with SessionLocal() as db:
        qa_cnt = db.scalar(select(func.count()).select_from(models.QARecord))
        note_cnt = db.scalar(select(func.count()).select_from(models.UserNote))
        item_cnt = db.scalar(select(func.count()).select_from(models.UserNoteItem))
        user_cnt = db.scalar(select(func.count()).select_from(models.User))
        notebook_cnt = db.scalar(select(func.count()).select_from(models.Notebook))
        subject_cnt = db.scalar(select(func.count()).select_from(models.Subject))
        assert (
            qa_cnt >= 2
            and note_cnt >= 2
            and item_cnt >= 3
            and user_cnt >= 2
            and notebook_cnt >= 1
            and subject_cnt >= 3
        )
    print(
        f"✅ 落库：users {user_cnt} | subjects {subject_cnt} | qa_records {qa_cnt}"
        f" | user_notes {note_cnt} | user_note_items {item_cnt} | notebooks {notebook_cnt}"
    )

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