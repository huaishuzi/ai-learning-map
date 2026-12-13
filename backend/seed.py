"""开发用种子数据脚本：写入示例学科与知识树（单片机 / 数据结构）。

用法（在项目根目录，激活 venv 后）：
    python seed.py            # 首次写入；若已有学科数据则跳过
    python seed.py --reset    # 先清空所有表再写入（危险，仅限本地开发库）

仅用于本地开发与演示，切勿对生产库执行 --reset。
"""
from __future__ import annotations

import argparse

from sqlalchemy import func, select

import app.models as models  # noqa: F401  确保所有表注册到 Base.metadata
from app.core.security import get_password_hash
from app.database import Base, SessionLocal, engine


def _hash_password(password: str) -> str:
    """生成 bcrypt 密码哈希，与登录校验（security.verify_password）保持一致。"""
    return get_password_hash(password)


def _add_node_tree(db, subject_id: int, spec: dict, parent_id, depth: int, index: dict):
    """递归写入一个节点子树，并在 index 中按名称保存节点引用便于后续引用。"""
    node = models.KnowledgeNode(
        subject_id=subject_id,
        parent_id=parent_id,
        name=spec["name"],
        description=spec.get("description"),
        node_type=spec.get("node_type", "leaf"),
        depth=depth,
        sort_order=spec.get("sort_order", 0),
        is_uncategorized=spec.get("is_uncategorized", False),
    )
    db.add(node)
    db.flush()  # 取得自增 id
    index[spec["name"]] = node

    for child in spec.get("children", []):
        _add_node_tree(db, subject_id, child, node.id, depth + 1, index)

    for j, block in enumerate(spec.get("blocks", [])):
        db.add(
            models.PresetNoteBlock(
                node_id=node.id,
                title=block["title"],
                content=block["content"],
                block_type=block.get("block_type", "concept"),
                sort_order=j,
            )
        )
    return node


def _build_subject(db, name: str, description: str, root_spec: dict):
    """创建一个学科、其整棵知识树，并补建兜底"未分类"节点。"""
    subject = models.Subject(name=name, description=description)
    db.add(subject)
    db.flush()
    index: dict = {}
    root = _add_node_tree(db, subject.id, root_spec, None, 0, index)

    uncategorized = models.KnowledgeNode(
        subject_id=subject.id,
        parent_id=root.id,
        name="未分类",
        node_type="uncategorized",
        is_uncategorized=True,
        depth=1,
        sort_order=9999,
    )
    db.add(uncategorized)
    db.flush()
    index["未分类"] = uncategorized
    return subject, index


# ---------- 单片机的示例知识树 ----------
MCU_TREE = {
    "name": "单片机基础",
    "node_type": "root",
    "children": [
        {
            "name": "单片机概述",
            "node_type": "leaf",
            "blocks": [
                {
                    "title": "什么是单片机",
                    "content": "单片机(MCU)是把 CPU、存储器、定时器和多种 I/O 接口集成在一块芯片上的微型计算机系统。",
                    "block_type": "concept",
                }
            ],
        },
        {
            "name": "GPIO 通用输入输出",
            "node_type": "category",
            "children": [
                {
                    "name": "LED 控制",
                    "node_type": "leaf",
                    "blocks": [
                        {
                            "title": "点亮 LED",
                            "content": "把 GPIO 引脚配置为推挽输出，通过输出高/低电平控制 LED 通断，注意串联限流电阻。",
                            "block_type": "example",
                        }
                    ],
                },
                {
                    "name": "按键输入",
                    "node_type": "leaf",
                    "blocks": [
                        {
                            "title": "按键消抖",
                            "content": "机械按键存在抖动，可用软件延时或硬件 RC 滤波消抖。",
                            "block_type": "pitfall",
                        }
                    ],
                },
            ],
        },
        {
            "name": "定时器",
            "node_type": "category",
            "children": [
                {"name": "基本定时", "node_type": "leaf"},
                {
                    "name": "PWM 输出",
                    "node_type": "leaf",
                    "blocks": [
                        {
                            "title": "PWM 原理",
                            "content": "通过调节占空比控制输出平均电压，可用于电机调速、LED 调光。",
                            "block_type": "concept",
                        }
                    ],
                },
            ],
        },
        {
            "name": "中断系统",
            "node_type": "leaf",
            "blocks": [
                {
                    "title": "中断概念",
                    "content": "中断是 CPU 暂停当前任务去响应外部/内部事件，处理完再返回的机制。",
                    "block_type": "concept",
                }
            ],
        },
        {
            "name": "串口通信 UART",
            "node_type": "leaf",
            "blocks": [
                {
                    "title": "UART 参数",
                    "content": "UART 通信需约定波特率、数据位、停止位、校验位，收发双方必须一致。",
                    "block_type": "concept",
                }
            ],
        },
        {"name": "ADC 模数转换", "node_type": "leaf"},
    ],
}


# ---------- 数据结构与算法的示例知识树 ----------
DS_TREE = {
    "name": "数据结构与算法",
    "node_type": "root",
    "children": [
        {
            "name": "线性表",
            "node_type": "category",
            "children": [
                {"name": "数组", "node_type": "leaf"},
                {
                    "name": "链表",
                    "node_type": "category",
                    "children": [
                        {
                            "name": "单链表",
                            "node_type": "leaf",
                            "blocks": [
                                {
                                    "title": "单链表结构",
                                    "content": "每个节点包含数据域和指向下一个节点的指针域，访问需从头遍历，插入删除 O(1)。",
                                    "block_type": "concept",
                                }
                            ],
                        },
                        {"name": "双链表", "node_type": "leaf"},
                    ],
                },
                {
                    "name": "栈",
                    "node_type": "leaf",
                    "blocks": [
                        {
                            "title": "栈的特点",
                            "content": "后进先出(LIFO)，支持 push/pop，常用于括号匹配、表达式求值、递归。",
                            "block_type": "summary",
                        }
                    ],
                },
                {"name": "队列", "node_type": "leaf"},
            ],
        },
        {
            "name": "树",
            "node_type": "category",
            "children": [
                {
                    "name": "二叉树",
                    "node_type": "leaf",
                    "blocks": [
                        {
                            "title": "二叉树定义",
                            "content": "每个节点最多有两个子节点（左、右）的树结构。",
                            "block_type": "concept",
                        },
                        {
                            "title": "遍历方式",
                            "content": "前序(根左右)、中序(左根右)、后序(左右根)、层序(按层 BFS)。",
                            "block_type": "summary",
                        },
                    ],
                },
                {
                    "name": "二叉搜索树",
                    "node_type": "leaf",
                    "blocks": [
                        {
                            "title": "BST 性质",
                            "content": "左子树所有节点 < 根 < 右子树所有节点，查找/插入平均 O(log n)。",
                            "block_type": "concept",
                        }
                    ],
                },
                {"name": "堆", "node_type": "leaf"},
            ],
        },
        {"name": "图", "node_type": "leaf"},
        {
            "name": "排序算法",
            "node_type": "leaf",
            "blocks": [
                {
                    "title": "常见排序",
                    "content": "冒泡/插入/选择 O(n^2)；归并/快排 O(n log n)；快排平均最快但最坏 O(n^2)。",
                    "block_type": "summary",
                }
            ],
        },
        {"name": "查找算法", "node_type": "leaf"},
    ],
}


def seed(reset: bool = False) -> None:
    if reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        if not reset and db.scalar(select(func.count()).select_from(models.Subject)):
            print("数据库中已存在学科数据，跳过。如需重建请运行： python seed.py --reset")
            return

        # 1) 演示用户
        demo = models.User(
            username="demo",
            email="demo@example.com",
            password_hash=_hash_password("demo123"),
            display_name="演示同学",
        )
        db.add(demo)
        db.flush()

        # 2) 两个学科 + 知识树
        mcu_subject, mcu_nodes = _build_subject(
            db, "单片机基础", "面向硬件入门的单片机知识地图", MCU_TREE
        )
        ds_subject, ds_nodes = _build_subject(
            db, "数据结构与算法", "常用数据结构与算法知识地图", DS_TREE
        )
        db.flush()

        # 3) 示例问答：分别演示 auto 与 fallback_unclassified
        bst = ds_nodes.get("二叉树")
        qa_auto = models.QARecord(
            user_id=demo.id,
            subject_id=ds_subject.id,
            question="二叉树的遍历方式有哪些？",
            answer="二叉树常见遍历有前序(根左右)、中序(左根右)、后序(左右根)和层序(按层)。",
            node_id=bst.id if bst else None,
            classification_status="auto",
            classification_raw={
                "node_id": bst.id if bst else None,
                "node_name": "二叉树",
                "confidence": 0.95,
                "reason": "问题直接询问二叉树遍历",
            },
            classification_confidence=0.95,
            status="completed",
            model_name="deepseek-r1",
        )
        db.add(qa_auto)

        qa_fallback = models.QARecord(
            user_id=demo.id,
            subject_id=ds_subject.id,
            question="推荐一部好看的电影",
            answer="这个问题与数据结构无关，暂时归入未分类。",
            node_id=ds_nodes["未分类"].id,
            classification_status="fallback_unclassified",
            classification_raw={"node_id": None, "reason": "与学科内容无关"},
            status="completed",
            model_name="deepseek-r1",
        )
        db.add(qa_fallback)
        db.flush()

        # 4) 示例个人笔记 + 片段（预设块 + AI 回答片段）
        note = models.UserNote(
            user_id=demo.id,
            subject_id=ds_subject.id,
            node_id=bst.id if bst else None,
            title="二叉树复习笔记",
            content="## 二叉树遍历\n\n前序、中序、后序、层序四种。",
        )
        db.add(note)
        db.flush()

        preset_block = db.scalar(
            select(models.PresetNoteBlock)
            .where(models.PresetNoteBlock.node_id == (bst.id if bst else -1))
            .order_by(models.PresetNoteBlock.sort_order)
        )
        db.add(
            models.UserNoteItem(
                note_id=note.id,
                source_type="preset",
                source_id=preset_block.id if preset_block else None,
                title=preset_block.title if preset_block else "二叉树定义",
                content_snapshot=preset_block.content if preset_block else "二叉树定义……",
                sort_order=0,
            )
        )
        db.add(
            models.UserNoteItem(
                note_id=note.id,
                source_type="qa",
                source_id=qa_auto.id,
                title="AI 回答片段",
                content_snapshot="二叉树常见遍历有前序、中序、后序和层序。",
                sort_order=1,
            )
        )

        db.commit()

        # 汇总
        user_count = db.scalar(select(func.count()).select_from(models.User))
        subj_count = db.scalar(select(func.count()).select_from(models.Subject))
        node_count = db.scalar(select(func.count()).select_from(models.KnowledgeNode))
        block_count = db.scalar(select(func.count()).select_from(models.PresetNoteBlock))
        qa_count = db.scalar(select(func.count()).select_from(models.QARecord))
        note_count = db.scalar(select(func.count()).select_from(models.UserNote))
        item_count = db.scalar(select(func.count()).select_from(models.UserNoteItem))

        print("种子数据写入完成：")
        print(
            f"  用户 {user_count} | 学科 {subj_count} | 知识节点 {node_count} | 预设笔记块 {block_count}"
        )
        print(f"  问答 {qa_count} | 个人笔记 {note_count} | 笔记片段 {item_count}")
        print("  演示账号： demo / demo123")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="写入 AI 学习地图演示种子数据")
    parser.add_argument(
        "--reset", action="store_true", help="先清空所有表再写入（危险，仅本地开发库）"
    )
    args = parser.parse_args()
    seed(reset=args.reset)