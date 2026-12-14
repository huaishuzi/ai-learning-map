"""Pydantic 请求/响应模型（用于接口入参校验与 Swagger 文档）。"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ---------- 认证相关 ----------
class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, description="用户名")
    password: str = Field(..., min_length=6, max_length=128, description="密码（明文，服务端哈希存储）")
    email: str | None = Field(None, description="邮箱，可选")
    display_name: str | None = Field(None, description="昵称，可选")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: str | None = None
    display_name: str | None = None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- 提问相关 ----------
class AskRequest(BaseModel):
    subject_id: int = Field(..., description="学科 ID")
    # 前端会把「教材位置 + 划选引用 + 上一轮摘要 + 本轮问题」拼成一个字符串提交，
    # 长引用时 2000 字符会被 422 拦掉，这里放宽到 4000。
    question: str = Field(..., min_length=1, max_length=4000, description="学生的问题")
    mock: bool = Field(False, description="是否强制使用 Mock 归类（不调用真实大模型）")


class ClassificationInfo(BaseModel):
    node_id: int | None = Field(None, description="核心知识点 ID（原 primary_node_id）")
    node_name: str | None = Field(None, description="核心知识点名称")
    path: str | None = Field(None, description="从根到该节点的路径")
    confidence: float | None = Field(None, description="归类置信度 0~1")
    related_node_ids: list[int] = Field(
        default_factory=list, description="回答中顺带提及的相关知识点 ID 列表（可为空）"
    )
    mention_level: str = Field("primary", description="提及级别，固定 primary")
    reason: str | None = Field(None, description="归类理由")
    status: str = Field(..., description="auto 或 fallback_unclassified")


class AskResponse(BaseModel):
    qa_id: int
    question: str
    answer: str
    classification: ClassificationInfo
    mock: bool = Field(..., description="本次是否使用了 Mock 模式")
    model_name: str | None = None


class QARecordOut(BaseModel):
    """问答记录列表项（仅本人记录，供历史/搜索使用）。"""

    model_config = ConfigDict(from_attributes=True)
    id: int
    subject_id: int
    question: str
    answer: str | None = None
    node_id: int | None = None
    related_node_ids: list[int] | None = None
    classification_status: str
    classification_confidence: float | None = None
    status: str
    model_name: str | None = None
    created_at: datetime | None = None


# ---------- 知识树相关 ----------
class TreeNode(BaseModel):
    id: int
    name: str
    node_type: str
    is_uncategorized: bool
    depth: int
    sort_order: int
    description: str | None = None
    children: list["TreeNode"] = Field(default_factory=list)


TreeNode.model_rebuild()


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str | None = None
    # 该学科绑定的教材 PDF 完整访问地址；未绑定教材为 null
    book_url: str | None = None


class SubjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128, description="学科名称")
    description: str | None = Field(None, description="学科简介，可选")


class NodeCreate(BaseModel):
    subject_id: int = Field(..., description="所属学科 ID")
    parent_id: int | None = Field(None, description="父知识点 ID；不传则自动作为根节点")
    name: str = Field(..., min_length=1, max_length=255, description="知识点名称")
    description: str | None = Field(None, description="知识点说明，可选")


class NodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject_id: int
    parent_id: int | None = None
    name: str
    node_type: str
    depth: int
    sort_order: int
    description: str | None = None


# ---------- 笔记相关 ----------
class PresetBlockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    node_id: int
    title: str
    content: str
    block_type: str
    sort_order: int


class NoteItemIn(BaseModel):
    source_type: str = Field(..., description="片段来源：preset / qa / manual")
    source_id: int | None = Field(None, description="预设块 ID 或问答记录 ID；手写为 None")
    title: str | None = None
    content_snapshot: str = Field(..., min_length=1, description="片段内容快照")
    sort_order: int = 0


class NoteCreate(BaseModel):
    subject_id: int
    node_id: int | None = Field(None, description="笔记归属的知识点，可为空")
    notebook_id: int | None = Field(None, description="所属拼装册，可为空（独立笔记）")
    title: str = Field(..., min_length=1, max_length=255)
    content: str | None = Field(None, description="不填则由片段快照自动拼接")
    items: list[NoteItemIn] = Field(default_factory=list, description="摘取的片段列表")


class NoteItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source_type: str
    source_id: int | None = None
    title: str | None = None
    content_snapshot: str
    sort_order: int


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    subject_id: int
    node_id: int | None = None
    notebook_id: int | None = None
    title: str
    content: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    items: list[NoteItemOut] = Field(default_factory=list)


# ---------- 拼装册（笔记本）相关 ----------
class NotebookCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255, description="拼装册标题")
    description: str | None = Field(None, description="简介，可选")


class NotebookItemIn(BaseModel):
    note_id: int = Field(..., description="要加入拼装册的笔记 ID（须属于当前用户）")


class NotebookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str | None = None
    created_at: datetime | None = None
    note_count: int = Field(0, description="册内笔记数量")


class NotebookDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str | None = None
    created_at: datetime | None = None
    notes: list[NoteOut] = Field(default_factory=list, description="册内笔记列表（含片段）")


class NotebookExportOut(BaseModel):
    markdown: str = Field(..., description="拼装册的 Markdown 纯文本")

# ---------- 笔记片段溯源相关 ----------
class NoteSourceOut(BaseModel):
    source_type: str = Field(..., description="片段来源类型：qa（AI 问答）/ preset（预设块）")
    source: dict = Field(..., description="原始出处对象的完整内容")

# ---------- 开发者后台：教材绑定 ----------
class AdminBookOut(BaseModel):
    """开发者后台的一行：学科 → 教材绑定情况。"""

    subject_id: int = Field(..., description="学科 ID")
    subject_name: str = Field(..., description="学科名称")
    book_filename: str | None = Field(None, description="backend/books 下的真实文件名")
    book_url: str | None = Field(None, description="可直接访问的 PDF 完整 URL")
    book_size: int | None = Field(None, description="文件字节数；未绑定或文件缺失为 null")
    updated_at: datetime | None = None