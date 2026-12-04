import ctypes
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from docfetcher.index import add_root, canonical, scan_root
from docfetcher.ui import Application


class UITests(unittest.TestCase):
    def test_drag_and_drop_adds_directories_and_reports_invalid_items(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            first = base / "folder with spaces"
            second = base / "中文 {目录}"
            selected = base / "selected"
            first.mkdir()
            second.mkdir()
            selected.mkdir()
            file = base / "not a folder.txt"
            file.write_text("unchanged", encoding="utf-8")
            with mock.patch("docfetcher.ui.data_dir", return_value=base), \
                 mock.patch("docfetcher.ui.start_background"), \
                 mock.patch("docfetcher.ui.autostart_enabled", return_value=False), \
                 mock.patch("docfetcher.ui.messagebox.showerror") as showerror:
                app = Application()
                try:
                    app.update()
                    target = app.root_list
                    x = target.winfo_rootx() + 10
                    y = target.winfo_rooty() + 10
                    with mock.patch.object(app, "refresh_index") as refresh:
                        enter = app.tk.call("::tkdnd::olednd::HandleDragEnter", str(target),
                                            ("CF_HDROP",), ("copy", "move"), (), x, y, (), ())
                        dropped = app.tk.call("::tkdnd::olednd::HandleDrop", str(target), (), x, y,
                                              "CF_HDROP", (str(first), str(second), str(file), str(first)))
                    self.assertEqual(enter, "copy")
                    self.assertEqual(dropped, "copy")
                    self.assertEqual({row["path"] for row in app.roots},
                                     {canonical(str(first)), canonical(str(second))})
                    refresh.assert_called_once()
                    showerror.assert_called_once()
                    self.assertIn(str(file), showerror.call_args.args[1])
                    self.assertIn(str(first), showerror.call_args.args[1])
                    self.assertTrue(first.is_dir())
                    self.assertEqual(file.read_text(encoding="utf-8"), "unchanged")
                    showerror.reset_mock()
                    self.assertEqual(app.drop_directories(SimpleNamespace(data="{invalid")), "copy")
                    showerror.assert_called_once()
                    showerror.reset_mock()
                    with mock.patch("docfetcher.ui.filedialog.askdirectory", return_value=str(selected)), \
                         mock.patch.object(app, "refresh_index") as refresh:
                        app.add_directory()
                    self.assertIn(canonical(str(selected)), {row["path"] for row in app.roots})
                    refresh.assert_called_once()
                    showerror.assert_not_called()
                finally:
                    app.close()

    def test_dpi_awareness_in_fresh_process(self):
        code = """
import ctypes
import tempfile
from pathlib import Path
from unittest import mock
from docfetcher.ui import Application

with tempfile.TemporaryDirectory() as temp:
    with mock.patch("docfetcher.ui.data_dir", return_value=Path(temp)), \\
         mock.patch("docfetcher.ui.start_background"), \\
         mock.patch("docfetcher.ui.autostart_enabled", return_value=False):
        app = Application()
        try:
            app.geometry("850x560")
            app.update()
            def check_controls(widget):
                for child in widget.winfo_children():
                    if child.winfo_class() in ("TButton", "TCheckbutton", "TEntry", "TCombobox"):
                        assert child.winfo_ismapped(), str(child)
                        assert child.winfo_width() >= child.winfo_reqwidth(), str(child)
                    check_controls(child)
            check_controls(app)
            app.update_idletasks()
            user32 = ctypes.WinDLL("user32")
            user32.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p
            user32.GetAwarenessFromDpiAwarenessContext.argtypes = [ctypes.c_void_p]
            user32.GetAwarenessFromDpiAwarenessContext.restype = ctypes.c_int
            awareness = user32.GetAwarenessFromDpiAwarenessContext(
                user32.GetThreadDpiAwarenessContext())
            user32.GetParent.argtypes = [ctypes.c_void_p]
            user32.GetParent.restype = ctypes.c_void_p
            user32.GetDpiForWindow.argtypes = [ctypes.c_void_p]
            user32.GetDpiForWindow.restype = ctypes.c_uint
            dpi = user32.GetDpiForWindow(user32.GetParent(app.winfo_id()))
            assert awareness > 0, f"DPI awareness: {awareness}"
            assert dpi > 0 and abs(app.winfo_fpixels("1i") - dpi) < 2, (
                f"Tk DPI: {app.winfo_fpixels('1i')}, window DPI: {dpi}")
        finally:
            app.close()
"""
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_search_result_and_highlight(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            docs = base / "docs"
            docs.mkdir()
            (docs / "sample.txt").write_text("前文 Alpha 中文 Alpha 后文", encoding="utf-8")
            with mock.patch("docfetcher.ui.data_dir", return_value=base), \
                 mock.patch("docfetcher.ui.start_background"), \
                 mock.patch("docfetcher.ui.autostart_enabled", return_value=False):
                app = Application()
                try:
                    app.update_idletasks()
                    user32 = ctypes.windll.user32
                    user32.GetParent.argtypes = [ctypes.c_void_p]
                    user32.GetParent.restype = ctypes.c_void_p
                    user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                                   ctypes.c_size_t, ctypes.c_ssize_t]
                    user32.SendMessageW.restype = ctypes.c_ssize_t
                    window = user32.GetParent(app.winfo_id())
                    self.assertTrue(user32.SendMessageW(window, 0x7F, 0, 0))
                    self.assertTrue(user32.SendMessageW(window, 0x7F, 1, 0))
                    add_root(app.db, str(docs))
                    row = app.db.execute("SELECT id,path FROM roots").fetchone()
                    scan_root(app.db, row["id"], row["path"])
                    app.refresh_roots()
                    app.root_filter.current(1)
                    app.extension.set(".txt")
                    app.minimum.insert(0, "1")
                    app.query.set("alpha")
                    app.start_search()
                    deadline = time.monotonic() + 10
                    while not app.results.get_children() and time.monotonic() < deadline:
                        app.update()
                        time.sleep(0.02)
                    children = app.results.get_children()
                    self.assertEqual(len(children), 1)
                    app.results.selection_set(children[0])
                    app.show_preview()
                    deadline = time.monotonic() + 10
                    while not app.preview.tag_ranges("match") and time.monotonic() < deadline:
                        app.update()
                        time.sleep(0.02)
                    ranges = app.preview.tag_ranges("match")
                    self.assertEqual(len(ranges), 4)
                    self.assertEqual(app.preview.get(ranges[0], ranges[1]), "Alpha")
                    self.assertEqual(app.preview.get(ranges[2], ranges[3]), "Alpha")
                    with mock.patch("docfetcher.ui.os.startfile") as open_file:
                        app.open_file()
                    open_file.assert_called_once_with(app.results.item(children[0], "values")[1])
                finally:
                    app.close()


if __name__ == "__main__":
    unittest.main()
