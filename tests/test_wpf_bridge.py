import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from docfetcher.index import add_root, connect, scan_root
from docfetcher.wpf_bridge import Bridge


ROOT = Path(__file__).resolve().parent.parent


class WpfBridgeTests(unittest.TestCase):
    def test_stdio_search_preview_and_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            docs = base / "文档 with spaces"
            docs.mkdir()
            (docs / "example.txt").write_text("Alpha 中文 content", encoding="utf-8")
            store = base / "local" / "PythonDocFetcher"
            store.mkdir(parents=True)
            db = connect(store / "index.sqlite3")
            add_root(db, str(docs))
            root = db.execute("SELECT id,path FROM roots").fetchone()
            scan_root(db, root["id"], root["path"])
            document_id = db.execute("SELECT id FROM documents").fetchone()[0]
            db.close()
            requests = [
                {"method": "roots"},
                {"method": "search", "params": {"query": "alpha 中文", "root_id": root["id"]}},
                {"method": "document", "params": {"id": document_id}},
                {"method": "document", "params": {"id": 999999}},
                {"method": "issues"},
                {"method": "unknown"},
            ]
            env = os.environ.copy()
            env["LOCALAPPDATA"] = str(base / "local")
            env["PYTHONIOENCODING"] = "utf-8"
            result = subprocess.run(
                [sys.executable, "-u", "-m", "docfetcher.wpf_bridge"],
                input="".join(json.dumps(item, ensure_ascii=False) + "\n" for item in requests),
                text=True, encoding="utf-8", capture_output=True, cwd=ROOT, env=env, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            replies = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertEqual(len(replies), len(requests))
            self.assertEqual(replies[0]["result"][0]["id"], root["id"])
            self.assertEqual(replies[1]["result"][0]["id"], document_id)
            self.assertEqual(replies[2]["result"], "Alpha 中文 content")
            self.assertFalse(replies[3]["ok"])
            self.assertEqual(replies[4]["result"]["issues"], [])
            self.assertFalse(replies[5]["ok"])

    def test_add_and_remove_preserve_files(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            folder = base / "folder"
            folder.mkdir()
            file = base / "file.txt"
            file.write_text("unchanged", encoding="utf-8")
            with mock.patch.dict(os.environ, {"LOCALAPPDATA": str(base)}), \
                 mock.patch("docfetcher.wpf_bridge.start_background"), \
                 mock.patch("docfetcher.wpf_bridge.is_running", return_value=False):
                bridge = Bridge()
                try:
                    result = bridge.dispatch("add", {"paths": [str(folder), str(file), str(folder)]})
                    self.assertEqual(len(result["roots"]), 1)
                    self.assertEqual(len(result["errors"]), 2)
                    self.assertTrue(bridge.db.execute("SELECT value FROM settings WHERE key='refresh'").fetchone())
                    bridge.dispatch("remove", {"id": result["roots"][0]["id"]})
                    self.assertTrue(folder.is_dir())
                    self.assertEqual(file.read_text(encoding="utf-8"), "unchanged")
                finally:
                    bridge.db.close()


if __name__ == "__main__":
    unittest.main()
