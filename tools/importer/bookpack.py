"""Local Studio book format shared by import, transfer and preview."""
import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = Path(os.environ.get("LEARNING_MAP_LIBRARY", ROOT / ".learning-books")).resolve()
ID = re.compile("[0-9a-f]{64}")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def validate(data, key):
    meta = data["meta"]
    size = meta["pages"]
    entries, topics = data["entries"], data["topics"]
    if (data["schema"] != 1 or not ID.fullmatch(key) or meta["id"] != key
            or type(size) != int or size < 1 or not entries or not topics):
        raise ValueError("无效的书包版本、标识或页数")
    def label(s):
        if not isinstance(s, str) or not s.strip():
            raise ValueError("文本字段为空")
        return s
    label(meta["book"])
    label(meta["author"])
    if type(meta["searchable"]) != bool:
        raise ValueError("缺少检索状态")
    ids = [label(t["id"]) for t in topics]
    areas = list(dict.fromkeys(label(t["area"]) for t in topics))
    if len(set(ids)) != len(ids) or areas != data["areas"]:
        raise ValueError("主题重复或分区不一致")
    numbers = {}
    previous = 1
    for e in entries:
        label(e["title"])
        n, p = e["number"], e["pdf_page"]
        if (not re.fullmatch(r"[1-9]\d*(?:\.[1-9]\d*)*", n) or n in numbers
                or ("." in n and n.rsplit(".", 1)[0] not in numbers)
                or type(p) != int or not previous <= p <= size or e["topic_id"] not in ids):
            raise ValueError(f"目录编号、页码或主题异常 {n}")
        numbers[n] = e["topic_id"]
        previous = p
    if len(data["prior"]) != len(ids):
        raise ValueError("关系数量错误")
    for i, t in enumerate(topics):
        label(t["title"])
        label(t["keywords"])
        if "summary" in t:
            label(t["summary"])
        if not all(isinstance(a, list) for a in (t["refs"], t["also"], data["prior"][i])):
            raise ValueError("主题引用或前置关系不是列表")
        if (type(t["chapter"]) != int or str(t["chapter"]) not in numbers
                or not t["refs"] or any(n not in numbers for n in t["refs"])
                or any(a not in ids for a in t["also"])
                or any(type(j) != int or not 0 <= j < i for j in data["prior"][i])):
            raise ValueError("主题引用或前置关系异常")
    refs = {t["id"]: set(t["refs"]) for t in topics}
    if any(n not in refs[owner] for n, owner in numbers.items()):
        raise ValueError("目录与主题引用不一致")


def read_pack(folder):
    data = json.loads((folder / "book.json").read_text(encoding="utf8"))
    validate(data, folder.name)
    for name in ("book.pdf", "cover.jpg", "pages.json"):
        if not (folder / name).is_file() or (folder / name).is_symlink():
            raise ValueError(f"缺少资源 {name}")
    return data


def catalog(selected):
    items, active = [], None
    for folder in sorted(LIBRARY.glob("*")):
        if not ID.fullmatch(folder.name) or folder.is_symlink():
            continue
        try:
            data = read_pack(folder)
            items.append(data["meta"])
            if active is None or selected == folder.name:
                active = data
        except (ValueError, KeyError, TypeError, OSError, AttributeError) as error:
            print("忽略损坏的书包", folder.name, error)
    return {"items": items, "active": active}
