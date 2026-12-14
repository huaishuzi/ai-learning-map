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
class PassageIn(BaseModel):
    page: int = Field(..., ge=1, description="原书物理页码")
    text: str = Field(..., min_length=1, max_length=800, description="检索到的原书文本片段")
    score: float | None = Field(default=None, description="本地检索相关性得分")


class CitationOut(BaseModel):
    page: int = Field(..., ge=1, description="经校验的原书物理页码")
    snippet: str = Field(..., description="对应的原书参考片段")
    verified: bool = Field(True, description="是否经过模型引用与页码白名单双重确认")


class AskRequest(BaseModel):
    subject_id: int = Field(..., description="学科 ID")
    question: str = Field(..., min_length=1, max_length=2000, description="学生的问题")
    mock: bool = Field(False, description="是否强制使用 Mock 归类（不调用真实大模型）")
    passages: list[PassageIn] = Field(
        default_factory=list,
        max_length=5,
        description="客户端检索到的原书物理页片段（可选）",
    )


class ClassificationInfo(BaseModel):
    node_id: int | None = Field(None, description="命中的知识点 ID")
    node_name: str | None = Field(None, description="命中的知识点名称")
    path: str | None = Field(None, description="从根到该节点的路径")
    confidence: float | None = Field(None, description="归类置信度 0~1")
    reason: str | None = Field(None, description="归类理由")
    status: str = Field(..., description="auto 或 fallback_unclassified")


class AskResponse(BaseModel):
    qa_id: int
    question: str
    answer: str
    classification: ClassificationInfo
    citations: list[CitationOut] = Field(default_factory=list, description="经白名单校验的原书物理页依据")
    mock: bool = Field(..., description="本次是否使用了 Mock 模式")
    model_name: str | None = None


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
    title: str
    content: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    items: list[NoteItemOut] = Field(default_factory=list)