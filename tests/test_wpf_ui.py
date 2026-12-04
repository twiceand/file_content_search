import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from docfetcher.index import add_root, connect, scan_root, set_setting


ROOT = Path(__file__).resolve().parent.parent


class WpfUITests(unittest.TestCase):
    def test_wpf_window_search_and_preview(self):
        project = ROOT / "tests" / "WpfSmoke" / "WpfSmoke.csproj"
        env = os.environ.copy()
        env["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
        env["DOTNET_SKIP_FIRST_TIME_EXPERIENCE"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        build = subprocess.run(["dotnet", "build", str(project)], cwd=ROOT, env=env,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            docs = base / "documents"
            docs.mkdir()
            dropped = base / "drop directory"
            dropped.mkdir()
            (docs / "example.txt").write_text("Alpha 中文 content", encoding="utf-8")
            store = base / "local" / "PythonDocFetcher"
            store.mkdir(parents=True)
            db = connect(store / "index.sqlite3")
            try:
                add_root(db, str(docs))
                root = db.execute("SELECT id,path FROM roots").fetchone()
                scan_root(db, root["id"], root["path"])
                set_setting(db, "heartbeat", str(time.time()))
            finally:
                db.close()
            env["LOCALAPPDATA"] = str(base / "local")
            env["DOCFETCHER_PYTHON"] = sys.executable
            env["DOCFETCHER_ROOT"] = str(ROOT)
            env["TEST_DROP_DIR"] = str(dropped)
            executable = project.parent / "bin" / "Debug" / "net10.0-windows" / "WpfSmoke.exe"
            result = subprocess.run([str(executable)], cwd=ROOT, env=env, capture_output=True,
                                    text=True, encoding="utf-8", errors="replace", timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("WPF layout median:", result.stdout)


if __name__ == "__main__":
    unittest.main()
