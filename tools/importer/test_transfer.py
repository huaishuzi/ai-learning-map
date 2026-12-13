import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import import_books
from test_bookpack import sample
from transfer import export_book, receive, verify


class TransferTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.receiver = self.root / "接收书库"
        self.package = self.root / "测试 教材.lmap"
        with patch("import_books.LIBRARY", self.root):
            _, meta = import_books.add(sample(self.root, 3))
        self.source = self.root / meta["id"]
        self.dest = self.receiver / meta["id"]
        (self.source / "private.txt").write_text("not shared")
        export_book(self.source, self.package)

    def test_roundtrip(self):
        self.assertEqual(receive(self.package, self.receiver)[0], "已上架")
        self.assertEqual(verify(self.source), verify(self.dest))
        self.assertFalse((self.dest / "private.txt").exists())
        self.assertEqual(receive(self.package, self.receiver)[0], "已在书架")
        with self.assertRaises(FileExistsError):
            export_book(self.source, self.package)

    def test_invalid_package(self):
        for extra in (False, True):
            bad = self.root / "bad.lmap"
            with ZipFile(self.package) as original, ZipFile(bad, "w") as out:
                for name in original.namelist():
                    data = original.read(name)
                    if not extra and name == "pages.json":
                        data += b" "
                    out.writestr(name, data)
                if extra:
                    out.writestr("../outside.txt", b"bad")
            with self.assertRaises(ValueError):
                receive(bad, self.receiver)
            self.assertEqual(list(self.receiver.iterdir()), [])

    def test_explicit_update(self):
        receive(self.package, self.receiver)
        path = self.source / "book.json"
        data = json.loads(path.read_text(encoding="utf8"))
        data["topics"][0]["summary"] = "精编内容"
        path.write_text(json.dumps(data), encoding="utf8")
        new = self.root / "新版.lmap"
        export_book(self.source, new)
        with self.assertRaises(ValueError):
            receive(new, self.receiver)
        self.assertNotIn("summary", verify(self.dest)[0]["topics"][0])
        self.assertEqual(receive(new, self.receiver, update=True)[0], "已更新地图")
        self.assertEqual(verify(self.dest)[0], data)
        self.assertEqual(len(list(self.dest.glob("*.bak"))), 1)
        data["topics"].reverse()
        data["areas"] = list(dict.fromkeys(t["area"] for t in data["topics"]))
        path.write_text(json.dumps(data), encoding="utf8")
        changed = self.root / "不同顺序.lmap"
        export_book(self.source, changed)
        with self.assertRaises(ValueError):
            receive(changed, self.receiver, update=True)
