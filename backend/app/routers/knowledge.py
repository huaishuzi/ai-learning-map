"""知识地图路由：学科列表 / 新建学科、学科知识树、新建知识点。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import app.models as models
from app.core.security import get_current_user
from app.database import get_db
from app.schemas import NodeCreate, NodeOut, SubjectCreate, SubjectOut, TreeNode
from app.services.books import build_book_url

router = APIRouter(tags=["knowledge"])


def _sort_nodes(items: list) -> list:
    items.sort(key=lambda x: (x["sort_order"], x["id"]))
    return items


@router.get("/subjects", response_model=list[SubjectOut], summary="获取学科列表")
def list_subjects(request: Request, db: Session = Depends(get_db)):
    subjects = db.scalars(select(models.Subject).order_by(models.Subject.id)).all()
    # 手工组装而非直接返回 ORM 对象：book_url 需要基于「本次请求的域名」动态拼装，
    # ORM 的 Subject 上并没有这个属性。
    return [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "book_url": build_book_url(request, s.book_filename),
        }
        for s in subjects
    ]


@router.post(
    "/subjects",
    response_model=SubjectOut,
    status_code=201,
    summary="新建学科（需登录）",
)
def create_subject(
    req: SubjectCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    name = req.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="学科名称不能为空")

    subject = models.Subject(
        name=name,
        description=req.description,
        owner_id=current_user.id,
    )
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return subject


@router.post(
    "/nodes",
    response_model=NodeOut,
    status_code=201,
    summary="在指定学科下新建知识点（不传 parent_id 则为根节点，需登录）",
)
def create_node(
    req: NodeCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    name = req.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="知识点名称不能为空")

    subject = db.get(models.Subject, req.subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail="学科不存在")

    parent = None
    if req.parent_id is not None:
        parent = db.get(models.KnowledgeNode, req.parent_id)
        if parent is None:
            raise HTTPException(status_code=404, detail="父知识点不存在")
        if parent.subject_id != req.subject_id:
            raise HTTPException(status_code=400, detail="父知识点不属于该学科")

    # 未传 parent_id -> 作为该学科的根节点
    if parent is None:
        depth = 0
        node_type = "root"
        path = name[:512]
    else:
        depth = parent.depth + 1
        node_type = "leaf"
        path = f"{parent.path or parent.name} - {name}"[:512]

    # 同层排序号取当前最大值 + 1，保证新节点排在末尾
    sibling_filter = (
        models.KnowledgeNode.parent_id.is_(None)
        if req.parent_id is None
        else models.KnowledgeNode.parent_id == req.parent_id
    )
    max_sort = db.scalar(
        select(func.max(models.KnowledgeNode.sort_order)).where(
            models.KnowledgeNode.subject_id == req.subject_id,
            sibling_filter,
        )
    )

    node = models.KnowledgeNode(
        subject_id=req.subject_id,
        parent_id=req.parent_id,
        name=name,
        description=req.description,
        node_type=node_type,
        depth=depth,
        path=path,
        sort_order=(max_sort or 0) + 1,
    )
    db.add(node)
    db.commit()
    db.refresh(node)
    return node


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