import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import import_books as importer
from bookpack import read_pack, validate, catalog


def sample(folder, count):
    path = folder / f"Book{count}.pdf"
    with importer.pdf.open() as doc:
        for n in range(count):
            doc.new_page().insert_text((80, 120), f"Book{count} data{n}")
        if count == 3:
            doc.set_toc([[1, "Start", 1], [2, "Test", 2], [1, "End", 3]])
        doc.set_metadata({"title": path.stem})
        doc.save(str(path))
    return path


class ImportTests(unittest.TestCase):
    def test_books(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            with patch("import_books.LIBRARY", root), patch("bookpack.LIBRARY", root):
                a = sample(root, 3)
                _, meta = importer.add(a)
                self.assertEqual(importer.add(a.rename(root/"renamed.pdf"))[0], "已在书架")
                data = read_pack(root/meta["id"])
                self.assertEqual(data["entries"][1]["number"], "1.1")
                data["entries"][1]["pdf_page"] = 4
                with self.assertRaises(ValueError):
                    validate(data, meta["id"])
                _, other = importer.add(sample(root, 21))
                self.assertEqual(catalog("")["active"], catalog("unknown")["active"])
                result = catalog(other["id"])
                self.assertEqual(len(result["items"]), 2)
                self.assertEqual(result["active"]["entries"][1]["pdf_page"], 21)
                (root/other["id"]/"cover.jpg").unlink()
                self.assertEqual(len(catalog("")["items"]), 1)
                self.assertEqual(catalog(other["id"])["active"]["meta"]["id"], meta["id"])
                (root/meta["id"]/"cover.jpg").unlink()
                self.assertEqual(catalog(""), {"items": [], "active": None})

    def test_epub(self):
        with tempfile.TemporaryDirectory() as name, patch("import_books.LIBRARY", Path(name)):
            path = Path(name)/"demo.epub"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("mimetype", "application/epub+zip")
                z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="book.opf"/></rootfiles></container>')
                z.writestr("book.opf", '<package version="3.0"><metadata><dc:title xmlns:dc="http://purl.org/dc/elements/1.1/">Sample</dc:title></metadata><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/></spine></package>')
                z.writestr("a.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml"><body><p>Hello world</p></body></html>')
            _, meta = importer.add(path)
            self.assertTrue(meta["searchable"])
            self.assertEqual(meta["pages"], 1)


if __name__ == "__main__":
    unittest.main()
