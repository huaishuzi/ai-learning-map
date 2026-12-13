"""Import PDF/EPUB files into the local Studio library. Python 3.11+."""
import argparse
import json
from pathlib import Path
import shutil
import re
import tempfile

import pymupdf as pdf
from bookpack import ROOT, LIBRARY, digest, validate, read_pack


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


def split(outline, size):
    rows = sorted(((level, " ".join(title.split()), page)
                   for level, title, page in outline
                   if 1 <= page <= size and title.strip()), key=lambda r: r[2])
    source = "书签"
    if not rows:
        rows = [(1, f"PDF {p}–{min(p+19, size)}", p) for p in range(1, size+1, 20)]
        source = "页段"
    entries, topics, counts = [], [], []
    for level, title, page in rows:
        depth = max(1, min(level, len(counts)+1))
        counts = counts[:depth]
        if len(counts) < depth:
            counts.append(0)
        counts[-1] += 1
        number = ".".join(map(str, counts))
        if depth <= 2:
            area = title if depth == 1 else chapter
            if depth == 1:
                chapter = title
            topics.append(dict(id="t"+number, title=title, area=area, chapter=counts[0],
                               overview=depth == 1, keywords=title, refs=[], also=[]))
        topic = topics[-1]
        topic["refs"].append(number)
        entries.append(dict(number=number, title=title, pdf_page=page, print_page=None,
                            role="章节" if depth == 1 else "小节", source=source, topic_id=topic["id"]))
    return entries, topics, source


def build(path, folder, key, title=None, author=None):
    target = folder / "book.pdf"
    with pdf.open(str(path)) as src:
        if src.needs_pass or not len(src):
            raise ValueError("文件已加密或没有可读页面")
        if src.is_pdf:
            shutil.copyfile(path, target)
        elif path.suffix.lower() == ".epub":
            src.layout(width=480, height=680, fontsize=12)
            with pdf.open("pdf", src.convert_to_pdf()) as converted:
                converted.set_metadata({k: src.metadata.get(k) or "" for k in ("title", "author")})
                converted.set_toc(src.get_toc())
                converted.save(str(target))
        else:
            raise ValueError("文件不是 PDF")
    with pdf.open(str(target)) as doc:
        entries, topics, source = split(doc.get_toc(), len(doc))
        first = doc[0]
        scale = 540 / max(first.rect.width, first.rect.height)
        first.get_pixmap(matrix=pdf.Matrix(scale, scale), alpha=False).save(str(folder/"cover.jpg"))
        texts = [" ".join(p.get_text().split()) for p in doc]
        name = (doc.metadata.get("title") or "").strip()
        if re.fullmatch(r"(第\s*\d+\s*章|chapter\s*\d+|untitled|无标题)", name, re.I):
            name = ""
        meta = dict(id=key, book=title or name or path.stem,
                    author=author or (doc.metadata.get("author") or "").strip() or "作者未标注",
                    pages=len(doc), outline=source, searchable=any(texts), pdf_sha256=digest(target),
                    relation="阅读顺序")
    data = dict(schema=1, meta=meta, entries=entries, topics=topics,
                areas=list(dict.fromkeys(t["area"] for t in topics)),
                prior=[[]]+[[i] for i in range(len(topics)-1)], examples=[])
    validate(data, key)
    write_json(folder / "pages.json", texts)
    write_json(folder / "book.json", data)
    return meta


def add(path, title=None, author=None):
    key = digest(path)
    dest = LIBRARY / key
    if dest.exists():
        return "已在书架", read_pack(dest)["meta"]
    with tempfile.TemporaryDirectory(dir=LIBRARY) as temp:
        folder = Path(temp) / key
        folder.mkdir()
        meta = build(path, folder, key, title, author)
        if digest(path) != key:
            raise ValueError("导入时源文件发生变动，请稍后重试")
        folder.rename(dest)
    return "已上架", meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument("--title", help="首次导入时指定书名")
    parser.add_argument("--author", help="首次导入时指定作者")
    args = parser.parse_args()
    if (args.title or args.author) and (len(args.paths) != 1 or not args.paths[0].is_file()):
        parser.error("指定书名或作者时请传入单个文件")
    inbox = ROOT / "inbox"
    LIBRARY.mkdir(parents=True, exist_ok=True)
    if not args.paths:
        inbox.mkdir(exist_ok=True)
    failed = False
    for item in args.paths or [inbox]:
        files = sorted(p for p in item.iterdir() if p.is_file() and p.suffix.lower() in (".pdf", ".epub")) if item.is_dir() else [item]
        if not files:
            print("请放入 PDF 或 EPUB", item)
        for path in files:
            try:
                if path.suffix.lower() not in (".pdf", ".epub"):
                    raise ValueError("仅支持 PDF 和 EPUB")
                status, meta = add(path, args.title, args.author)
                print(status, meta["book"], meta["pages"], "页", meta["outline"],
                      "" if meta["searchable"] else "无文字层，需 OCR", meta["id"])
            except Exception as error:
                failed = True
                print("失败", path, error)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
