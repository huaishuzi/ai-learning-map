"""ORM 数据模型（7 张表）。

知识树采用邻接表模型（parent_id 自引用），不使用图数据库。
所有表通过 SQLAlchemy 声明式基类定义，字段类型均为跨方言通用类型，
可在 SQLite（本地）与 MySQL 8.0（华为云 RDS）之间无缝切换。

主键/外键统一使用 BigInteger；为兼容 SQLite 自增（其只对 INTEGER PRIMARY KEY 自增），
通过 with_variant 在 SQLite 上退化为 Integer。
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

# 跨方言大整数主键：MySQL=BigInteger，SQLite=Integer（保证自增）
BIGINT_PK = BigInteger().with_variant(Integer, "sqlite")


# ============================================================
# 1. 用户
# ============================================================
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    qa_records: Mapped[list["QARecord"]] = relationship(back_populates="user")
    notes: Mapped[list["UserNote"]] = relationship(back_populates="user")
    notebooks: Mapped[list["Notebook"]] = relationship(back_populates="user")


# ============================================================
# 2. 学科
# ============================================================
class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # 开发者上传的教材 PDF 文件名（真实文件存于 backend/books/，为空=未绑定教材）
    book_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # 第一版学科为公共（owner 可为空），预留归属字段不启用多租户
    owner_id: Mapped[Optional[int]] = mapped_column(
        BIGINT_PK, ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    nodes: Mapped[list["KnowledgeNode"]] = relationship(back_populates="subject")
    qa_records: Mapped[list["QARecord"]] = relationship(back_populates="subject")
    notes: Mapped[list["UserNote"]] = relationship(back_populates="subject")


# ============================================================
# 3. 知识点（邻接表树结构）
# ============================================================
class KnowledgeNode(Base):
    __tablename__ = "knowledge_nodes"
    __table_args__ = (
        Index("idx_kn_subject_parent", "subject_id", "parent_id"),
        Index("idx_kn_subject", "subject_id"),
    )

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    subject_id: Mapped[int] = mapped_column(
        BIGINT_PK, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    # NULL 表示该学科的根节点
    parent_id: Mapped[Optional[int]] = mapped_column(
        BIGINT_PK, ForeignKey("knowledge_nodes.id"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # root / category / leaf / uncategorized
    node_type: Mapped[str] = mapped_column(String(32), nullable=False, default="leaf")
    # 兜底"未分类"节点标记
    is_uncategorized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    depth: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    subject: Mapped["Subject"] = relationship(back_populates="nodes")
    parent: Mapped[Optional["KnowledgeNode"]] = relationship(
        remote_side=[id], back_populates="children"
    )
    children: Mapped[list["KnowledgeNode"]] = relationship(back_populates="parent")
    preset_blocks: Mapped[list["PresetNoteBlock"]] = relationship(back_populates="node")
    qa_records: Mapped[list["QARecord"]] = relationship(back_populates="node")
    notes: Mapped[list["UserNote"]] = relationship(back_populates="node")


# ============================================================
# 4. 问答记录
# ============================================================
class QARecord(Base):
    __tablename__ = "qa_records"
    __table_args__ = (
        Index("idx_qa_user_created", "user_id", "created_at"),
        Index("idx_qa_node", "node_id"),
        Index("idx_qa_subject_created", "subject_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT_PK, ForeignKey("users.id"), nullable=False)
    subject_id: Mapped[int] = mapped_column(BIGINT_PK, ForeignKey("subjects.id"), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # 归类命中的核心知识点（对应模型返回的 primary_node_id）；兜底时为"未分类"节点 id
    node_id: Mapped[Optional[int]] = mapped_column(
        BIGINT_PK, ForeignKey("knowledge_nodes.id"), nullable=True
    )
    # 回答中顺带提及的相关知识点 ID 列表（对应模型返回的 related_node_ids，可为空）
    related_node_ids: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    # auto / fallback_unclassified
    classification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="auto")
    # 模型返回的原始归类 JSON
    classification_raw: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    classification_confidence: Mapped[Optional[float]] = mapped_column(Numeric(4, 3), nullable=True)
    # pending / streaming / completed / failed
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    prompt_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="qa_records")
    subject: Mapped["Subject"] = relationship(back_populates="qa_records")
    node: Mapped[Optional["KnowledgeNode"]] = relationship(back_populates="qa_records")


# ============================================================
# 5. 预设笔记块
# ============================================================
class PresetNoteBlock(Base):
    __tablename__ = "preset_note_blocks"
    __table_args__ = (Index("idx_pnb_node", "node_id", "sort_order"),)

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    node_id: Mapped[int] = mapped_column(
        BIGINT_PK, ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # concept / example / summary / pitfall
    block_type: Mapped[str] = mapped_column(String(32), nullable=False, default="concept")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    node: Mapped["KnowledgeNode"] = relationship(back_populates="preset_blocks")


# ============================================================
# 6. 个人笔记
# ============================================================
class UserNote(Base):
    __tablename__ = "user_notes"

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT_PK, ForeignKey("users.id"), nullable=False)
    subject_id: Mapped[int] = mapped_column(BIGINT_PK, ForeignKey("subjects.id"), nullable=False)
    node_id: Mapped[Optional[int]] = mapped_column(
        BIGINT_PK, ForeignKey("knowledge_nodes.id"), nullable=True
    )
    # 所属拼装册；为空表示它是一篇独立笔记
    notebook_id: Mapped[Optional[int]] = mapped_column(
        BIGINT_PK, ForeignKey("notebooks.id"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    # 拼装后的 Markdown 快照（渲染用）
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="notes")
    subject: Mapped["Subject"] = relationship(back_populates="notes")
    node: Mapped[Optional["KnowledgeNode"]] = relationship(back_populates="notes")
    notebook: Mapped[Optional["Notebook"]] = relationship(back_populates="notes")
    items: Mapped[list["UserNoteItem"]] = relationship(
        back_populates="note", cascade="all, delete-orphan", order_by="UserNoteItem.sort_order"
    )


# ============================================================
# 7. 笔记片段（预设块 / AI 回答片段 / 手写）
# ============================================================
class UserNoteItem(Base):
    __tablename__ = "user_note_items"
    __table_args__ = (Index("idx_uni_note", "note_id", "sort_order"),)

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    note_id: Mapped[int] = mapped_column(
        BIGINT_PK, ForeignKey("user_notes.id", ondelete="CASCADE"), nullable=False
    )
    # preset(预设块) / qa(AI 回答片段) / manual(手写)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    # preset→preset_note_blocks.id；qa→qa_records.id；manual→NULL
    source_id: Mapped[Optional[int]] = mapped_column(BIGINT_PK, nullable=True)
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # 片段内容快照，防止源被删后笔记残缺
    content_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    note: Mapped["UserNote"] = relationship(back_populates="items")

# ============================================================
# 8. 拼装册（笔记本）
# ============================================================
class Notebook(Base):
    __tablename__ = "notebooks"

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT_PK, ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship(back_populates="notebooks")
    notes: Mapped[list["UserNote"]] = relationship(back_populates="notebook")