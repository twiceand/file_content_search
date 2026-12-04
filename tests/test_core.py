import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from pptx import Presentation
from pptx.util import Inches

from docfetcher.extract import extract_text
from docfetcher.index import add_root, connect, remove_root, scan_root, search


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.root = self.base / "docs"
        self.root.mkdir()
        self.db = connect(self.base / "index.sqlite3")
        add_root(self.db, str(self.root))
        self.row = self.db.execute("SELECT id,path FROM roots").fetchone()

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def scan(self):
        scan_root(self.db, self.row["id"], self.row["path"])

    def test_formats_and_search(self):
        (self.root / "sample.txt").write_text("Alpha 中文短句\n你好！", encoding="utf-8")
        (self.root / "sample.html").write_text(
            "<h1>HTML 内容</h1><script>hidden secret</script>", encoding="utf-8"
        )
        document = Document()
        document.add_paragraph("Word 中文文本")
        document.add_table(rows=1, cols=1).cell(0, 0).text = "表格内容"
        document.save(self.root / "sample.docx")
        workbook = Workbook()
        workbook.active["A1"] = "Excel 中文单元格"
        workbook.save(self.root / "sample.xlsx")
        workbook.close()
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.shapes.add_textbox(Inches(1), Inches(1), Inches(5), Inches(1)).text = "Slide 中文文本"
        presentation.save(self.root / "sample.pptx")
        writer = PdfWriter()
        page = writer.add_blank_page(width=200, height=200)
        font = writer._add_object(DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }))
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
        })
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 10 100 Td (PDF unique content) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
        with (self.root / "sample.pdf").open("wb") as file:
            writer.write(file)

        self.scan()
        for phrase in ("alpha", "中文", "中文短句", "你好！", "HTML 内容",
                       "Word 中文", "表格内容", "Excel 中文", "Slide 中文", "PDF unique"):
            with self.subTest(phrase=phrase):
                self.assertTrue(search(self.db, phrase))
        self.assertFalse(search(self.db, "hidden secret"))
        self.assertEqual(len(search(self.db, "中文", extension=".docx")), 1)
        self.assertEqual(len(search(self.db, "中文", root_id=-1)), 0)
        self.assertEqual(len(search(self.db, "alpha", minimum=999999)), 0)

    def test_updates_failures_deletion_and_remove_index(self):
        path = self.root / "file.txt"
        path.write_text("before", encoding="utf-8")
        self.scan()
        path.write_text("after changed", encoding="utf-8")
        self.scan()
        self.assertFalse(search(self.db, "before"))
        self.assertEqual(len(search(self.db, "after")), 1)
        with mock.patch("docfetcher.index.extract_text", side_effect=ValueError("broken")):
            path.write_text("new unreadable", encoding="utf-8")
            self.scan()
        self.assertEqual(len(search(self.db, "after")), 1)
        self.assertIn("broken", self.db.execute("SELECT message FROM issues").fetchone()[0])
        self.scan()
        self.assertEqual(len(search(self.db, "new unreadable")), 1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM issues").fetchone()[0], 0)
        renamed = self.root / "renamed.txt"
        path.rename(renamed)
        self.scan()
        self.assertEqual(Path(search(self.db, "new unreadable")[0]["path"]), renamed)
        path = renamed
        path.unlink()
        self.scan()
        self.assertFalse(search(self.db, "new unreadable"))
        path.write_text("keep original", encoding="utf-8")
        self.scan()
        remove_root(self.db, self.row["id"])
        self.assertTrue(path.exists())
        self.assertFalse(search(self.db, "keep original"))

    def test_unavailable_directory_and_incomplete_scan_keep_results(self):
        sub = self.root / "sub"
        sub.mkdir()
        path = sub / "x.txt"
        path.write_text("preserved", encoding="utf-8")
        self.scan()
        with mock.patch("docfetcher.index.os.walk") as walk:
            def failing_walk(root, followlinks, onerror):
                error = PermissionError("access denied")
                error.filename = str(sub)
                onerror(error)
                return iter([(str(self.root), ["sub"], [])])
            walk.side_effect = failing_walk
            self.scan()
        self.assertEqual(len(search(self.db, "preserved")), 1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM issues").fetchone()[0], 1)
        self.root.rename(self.base / "offline")
        self.scan()
        self.assertEqual(len(search(self.db, "preserved")), 1)

    def test_overlap_and_interrupted_scan(self):
        sub = self.root / "sub"
        sub.mkdir()
        with self.assertRaises(ValueError):
            add_root(self.db, str(sub))
        path = self.root / "x.txt"
        path.write_text("kept", encoding="utf-8")
        self.scan()
        path.unlink()
        scan_root(self.db, self.row["id"], self.row["path"], lambda: True)
        self.assertEqual(len(search(self.db, "kept")), 1)

    def test_literals_and_encoding(self):
        path = self.root / "gb.txt"
        path.write_bytes("中文 Alpha \"quote\" a_b%".encode("gb18030"))
        self.assertIn("中文", extract_text(path))
        self.scan()
        for phrase in ("中", "中文", "ALPHA", '"quote"', "a_b%", "文 Alpha"):
            with self.subTest(phrase=phrase):
                self.assertEqual(len(search(self.db, phrase)), 1)
        self.assertEqual(len(search(self.db, "alpha", extension=".txt")), 1)
        self.assertEqual(len(search(self.db, "alpha", extension="._%")), 0)


if __name__ == "__main__":
    unittest.main()
