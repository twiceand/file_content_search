import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from docfetcher.index import add_root, connect, get_setting, search, set_setting
from docfetcher.service import is_running


ROOT = Path(__file__).resolve().parent.parent


class BackgroundTests(unittest.TestCase):
    def test_background_updates_after_ui_exit_and_restart(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            docs = base / "docs"
            docs.mkdir()
            local = base / "local"
            local.mkdir()
            store = local / "PythonDocFetcher"
            store.mkdir()
            db = connect(store / "index.sqlite3")
            add_root(db, str(docs))
            file = docs / "test.txt"
            file.write_text("first term", encoding="utf-8")
            env = os.environ.copy()
            env["LOCALAPPDATA"] = str(local)
            process = None

            def start():
                return subprocess.Popen([sys.executable, str(ROOT / "background.py")],
                                        cwd=str(ROOT), env=env)

            def wait_for(predicate, description):
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    if predicate():
                        return
                    if process is not None and process.poll() is not None:
                        self.fail(f"后台意外退出: {get_setting(db, 'background_error')}")
                    time.sleep(0.1)
                self.fail(f"等待超时: {description}; {get_setting(db, 'background_error')}")

            try:
                process = start()
                wait_for(lambda: is_running(db) and bool(search(db, "first term")), "首次索引")
                duplicate = start()
                self.assertEqual(duplicate.wait(timeout=10), 0)
                from docfetcher.ui import Application

                with mock.patch("docfetcher.ui.data_dir", return_value=store), \
                     mock.patch("docfetcher.ui.autostart_enabled", return_value=False):
                    app = Application()
                    app.update()
                    app.close()
                file.write_text("updated term", encoding="utf-8")
                set_setting(db, "refresh", str(time.time_ns()))
                wait_for(lambda: bool(search(db, "updated term")), "修改文件")
                set_setting(db, "stop", "1")
                self.assertEqual(process.wait(timeout=15), 0)
                process = None
                file.unlink()
                (docs / "new.txt").write_text("offline change", encoding="utf-8")
                process = start()
                wait_for(lambda: bool(search(db, "offline change")) and
                         not search(db, "updated term"), "离线变化")
            finally:
                if process is not None and process.poll() is None:
                    set_setting(db, "stop", "1")
                    process.wait(timeout=15)
                db.close()


if __name__ == "__main__":
    unittest.main()
