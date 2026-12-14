"""Portable Learning Map books. Receiving a package uses only Python 3.11+."""
import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from bookpack import ID, LIBRARY, ROOT, catalog, digest, read_pack

FORMAT = "learning-map/1"
LIMITS = {"book.pdf": 2048, "cover.jpg": 16, "pages.json": 128,
          "book.json": 32, "manifest.json": 1}  # MiB
FILES = tuple(name for name in LIMITS if name != "manifest.json")


def verify(folder):
    for name in FILES:
        path = folder / name
        if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= LIMITS[name] * 2**20:
            raise ValueError(f"缺少资源、链接或文件过大 {name}")
    data = read_pack(folder)
    meta = data["meta"]
    if meta["relation"] not in ("阅读顺序", "知识关系"):
        raise ValueError("未知地图类型")
    pages = json.loads((folder / "pages.json").read_text(encoding="utf8"))
    if not isinstance(pages, list) or len(pages) != meta["pages"] or not all(isinstance(p, str) for p in pages):
        raise ValueError("逐页索引与页数不一致")
    with (folder / "book.pdf").open("rb") as f:
        if b"%PDF-" not in f.read(1024):
            raise ValueError("无效 PDF")
    with (folder / "cover.jpg").open("rb") as f:
        if f.read(2) != b"\xff\xd8":
            raise ValueError("无效封面")
    hashes = {name: digest(folder / name) for name in FILES}
    if hashes["book.pdf"] != meta["pdf_sha256"]:
        raise ValueError("原书校验失败")
    return data, hashes


def export_book(folder, target):
    if folder.is_symlink() or not ID.fullmatch(folder.name):
        raise ValueError("请选择已入库的书籍")
    if target.suffix.lower() != ".lmap":
        raise ValueError("输出文件需要 .lmap 后缀")
    data, hashes = verify(folder)
    manifest = dict(format=FORMAT, id=folder.name, sha256=hashes)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        staged = Path(temp) / "book.lmap"
        with ZipFile(staged, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            for name in FILES:
                archive.write(folder / name, name,
                              compress_type=ZIP_DEFLATED if name.endswith(".json") else ZIP_STORED)
        if any(digest(folder / n) != hashes[n] for n in FILES):
            raise ValueError("导出过程中书包发生变化，请重试")
        # Exclusive creation protects an earlier export with the same name.
        with staged.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    return data["meta"]


def receive(path, library, update=False):
    library.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=library) as temp:
        with ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) != len(LIMITS) or set(archive.namelist()) != set(LIMITS):
                raise ValueError("书包文件不完整、重复或包含额外路径")
            for item in entries:
                if (item.file_size > LIMITS[item.filename] * 2**20 or item.flag_bits & 1
                        or item.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                    raise ValueError("书包过大、已加密或压缩格式不支持")
            manifest = json.loads(archive.read("manifest.json"))
            key = manifest["id"]
            if manifest["format"] != FORMAT or not ID.fullmatch(key):
                raise ValueError("不支持的书包版本或编号")
            staged = Path(temp) / key
            staged.mkdir()
            for name in FILES:
                with archive.open(name) as src, (staged / name).open("xb") as dst:
                    shutil.copyfileobj(src, dst)
        data, hashes = verify(staged)
        if hashes != manifest["sha256"]:
            raise ValueError("内容校验失败，请重新获取书包")
        dest = library / key
        if dest.is_symlink():
            raise ValueError("书库目标不能是链接")
        if not dest.exists():
            staged.rename(dest)
            return "已上架", data["meta"]
        old, current = verify(dest)
        if current == hashes:
            return "已在书架", old["meta"]
        if not update:
            raise ValueError("已有同一本书的不同版本，未覆盖。确认要更新知识地图时加 --update")
        if any(hashes[n] != current[n] for n in FILES if n != "book.json"):
            raise ValueError("原书、封面或全文不同，不能仅更新地图")
        old_ids = [t["id"] for t in old["topics"]]
        if old_ids != [t["id"] for t in data["topics"]][:len(old_ids)]:
            raise ValueError("旧主题下标改变，无法安全更新")
        backup = dest / ("book." + current["book.json"][:12] + ".bak")
        if not backup.exists() and not backup.is_symlink():
            shutil.copyfile(dest / "book.json", backup)
        if backup.is_symlink() or digest(backup) != current["book.json"]:
            raise ValueError("旧地图备份失败")
        (staged / "book.json").replace(dest / "book.json")
        return "已更新地图", data["meta"]


def main():
    parser = argparse.ArgumentParser(description="将已上架的一本书导出为 .lmap 文件")
    parser.add_argument("book", nargs="?", help="完整书籍 ID 或唯一书名")
    parser.add_argument("-o", "--output", type=Path, help="指定新的 .lmap 文件名")
    args = parser.parse_args()
    books = catalog(None)["items"]
    if not books:
        parser.error("本地书库为空，请先导入 PDF 或 EPUB")
    if args.book:
        matches = [m for m in books if args.book in (m["id"], m["book"])]
        if len(matches) != 1:
            parser.error("未找到唯一书目，请用完整书籍 ID")
        meta = matches[0]
    else:
        for index, item in enumerate(books, 1):
            print(index, item["book"], item["pages"], "页", item["relation"], item["id"][:8])
        choice = input("输入序号导出完整原书与地图，回车取消 > ").strip()
        if not choice:
            return
        if not choice.isdecimal() or not 1 <= int(choice) <= len(books):
            parser.error("序号无效")
        meta = books[int(choice)-1]
    folder = LIBRARY / meta["id"]
    title = re.sub(r'[^\w .-]', "_", meta["book"])[:60].strip(". ") or "book"
    target = args.output or ROOT / "exports" / f"{title}-{meta['id'][:8]}-{digest(folder/'book.json')[:8]}.lmap"
    try:
        export_book(folder, target)
    except FileExistsError:
        parser.error(f"文件已存在，未覆盖，请检查已有文件或用 -o 指定新文件名 {target}")
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
    print("已导出", target.resolve())
    print("含完整原书、封面、全文及地图。仅分享有分发权限的书籍。")


if __name__ == "__main__":
    main()
