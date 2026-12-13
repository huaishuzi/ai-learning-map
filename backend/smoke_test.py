"""阶段一冒烟测试：建表 + 种子数据 + /health 端到端验证。

使用独立的 SQLite 测试库（test_smoke.db），测试结束自动删除，不污染 dev.db。
运行（激活 venv 后）：
    python smoke_test.py
全部通过时最后打印： ALL_SMOKE_TESTS_PASSED
"""
import os
import sys

TEST_DB = "test_smoke.db"
EXPECTED_TABLES = {
    "users",
    "subjects",
    "knowledge_nodes",
    "qa_records",
    "preset_note_blocks",
    "user_notes",
    "user_note_items",
}


def _cleanup() -> None:
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


def main() -> int:
    # 必须在导入任何 app.* 之前设置环境变量，确保引擎绑定到测试库
    os.environ["DATABASE_URL"] = f"sqlite:///./{TEST_DB}"
    os.environ["DEBUG"] = "false"

    _cleanup()

    from sqlalchemy import func, inspect, select

    import app.models as models
    from app.database import Base, SessionLocal, engine

    # ---- 1. 建表并校验 7 张表都存在 ----
    Base.metadata.create_all(bind=engine)
    tables = set(inspect(engine).get_table_names())
    missing = EXPECTED_TABLES - tables
    assert not missing, f"缺少数据表: {missing}"
    print("✅ [1/3] 建表检查通过，共", len(tables), "张表:", ", ".join(sorted(tables)))

    # ---- 2. 写入种子数据并校验 ----
    import seed as seed_module

    seed_module.seed(reset=True)
    with SessionLocal() as db:
        node_count = db.scalar(select(func.count()).select_from(models.KnowledgeNode))
        qa_count = db.scalar(select(func.count()).select_from(models.QARecord))
        subject_count = db.scalar(select(func.count()).select_from(models.Subject))
        assert subject_count == 2, f"期望 2 个学科，实际 {subject_count}"
        assert node_count and node_count > 0, "知识节点数为 0"
        assert qa_count and qa_count > 0, "问答记录数为 0"
        # 校验每个学科都有且仅有一个"未分类"兜底节点
        uncategorized = db.scalar(
            select(func.count())
            .select_from(models.KnowledgeNode)
            .where(models.KnowledgeNode.is_uncategorized.is_(True))
        )
        assert uncategorized == 2, f"期望 2 个未分类节点，实际 {uncategorized}"
    print(
        f"✅ [2/3] 种子数据通过：学科 {subject_count} | 知识节点 {node_count} | "
        f"问答 {qa_count} | 未分类节点 {uncategorized}"
    )

    # ---- 3. /health 端到端（TestClient 会触发 lifespan） ----
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body.get("status") == "ok", body
        assert body.get("db") == "ok", body
    print("✅ [3/3] /health 通过:", body)

    engine.dispose()
    _cleanup()
    print("ALL_SMOKE_TESTS_PASSED")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        # 兜底清理，避免异常时残留测试库
        try:
            from app.database import engine as _e

            _e.dispose()
        except Exception:  # noqa: BLE001
            pass
        _cleanup()