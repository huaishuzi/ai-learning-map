"""Pydantic 请求/响应模型（用于接口入参校验与 Swagger 文档）。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


# ---------- 提问相关 ----------
class AskRequest(BaseModel):
    subject_id: int = Field(..., description="学科 ID")
    question: str = Field(..., min_length=1, max_length=2000, description="学生的问题")
    mock: bool = Field(False, description="是否强制使用 Mock 归类（不调用真实大模型）")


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