"""知识地图路由：学科列表 + 学科知识树（嵌套结构）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models as models
from app.database import get_db
from app.schemas import SubjectOut, TreeNode

router = APIRouter(tags=["knowledge"])


def _sort_nodes(items: list) -> list:
    items.sort(key=lambda x: (x["sort_order"], x["id"]))
    return items


@router.get("/subjects", response_model=list[SubjectOut], summary="获取学科列表")
def list_subjects(db: Session = Depends(get_db)):
    return db.scalars(select(models.Subject).order_by(models.Subject.id)).all()


@router.get(
    "/subjects/{subject_id}/tree",
    response_model=list[TreeNode],
    summary="获取学科知识树（嵌套结构）",
)
def get_subject_tree(subject_id: int, db: Session = Depends(get_db)):
    subject = db.get(models.Subject, subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail="学科不存在")

    nodes = db.scalars(
        select(models.KnowledgeNode).where(models.KnowledgeNode.subject_id == subject_id)
    ).all()
    if not nodes:
        return []

    # 构建 节点 id -> dict，以及 parent_id -> [子节点 dict]
    node_map: dict = {}
    children_map: dict = {}
    for n in nodes:
        node_map[n.id] = {
            "id": n.id,
            "name": n.name,
            "node_type": n.node_type,
            "is_uncategorized": bool(n.is_uncategorized),
            "depth": n.depth,
            "sort_order": n.sort_order,
            "description": n.description,
            "children": [],
        }
        children_map.setdefault(n.parent_id, []).append(node_map[n.id])

    # 挂接子节点（同一层级按 sort_order, id 排序）
    for n in nodes:
        node_map[n.id]["children"] = _sort_nodes(children_map.get(n.id, []))

    # 根节点：parent_id 为 None
    roots = _sort_nodes(children_map.get(None, []))
    return roots