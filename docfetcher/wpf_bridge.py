import json
import sys
import time
import traceback

from .index import add_root, connect, data_dir, get_setting, remove_root, search, set_setting
from .service import autostart_enabled, is_running, set_autostart, start_background


class Bridge:
    def __init__(self):
        self.db = connect(data_dir() / "index.sqlite3")

    def roots(self):
        return [dict(row) for row in self.db.execute("SELECT id,path FROM roots ORDER BY path")]

    def status(self):
        return {
            "running": is_running(self.db),
            "progress": get_setting(self.db, "progress"),
            "error": get_setting(self.db, "background_error"),
            "issue_count": self.db.execute("SELECT COUNT(*) FROM issues").fetchone()[0],
        }

    def start(self):
        if not is_running(self.db):
            start_background()

    def refresh(self):
        self.start()
        set_setting(self.db, "refresh", str(time.time_ns()))

    def dispatch(self, method, params):
        if method == "initialize":
            result = {"roots": self.roots(), "autostart": autostart_enabled()}
            self.start()
            return result
        if method == "roots":
            return self.roots()
        if method == "status":
            return self.status()
        if method == "add":
            errors = []
            added = False
            for path in params["paths"]:
                try:
                    add_root(self.db, path)
                    added = True
                except (OSError, ValueError) as exc:
                    errors.append(f"{path}\n{exc}")
            if added:
                self.refresh()
            return {"roots": self.roots(), "errors": errors}
        if method == "remove":
            remove_root(self.db, params["id"])
            return self.roots()
        if method == "refresh":
            self.refresh()
            return None
        if method == "start":
            self.start()
            return None
        if method == "stop":
            if not is_running(self.db):
                raise ValueError("后台未运行。")
            set_setting(self.db, "stop", "1")
            return None
        if method == "autostart":
            set_autostart(params["enabled"])
            return autostart_enabled()
        if method == "issues":
            errors = [dict(row) for row in self.db.execute("SELECT path,message FROM issues ORDER BY path")]
            return {"issues": errors, "background_error": get_setting(self.db, "background_error")}
        if method == "search":
            return [dict(row) for row in search(
                self.db, params["query"], params.get("root_id"), params.get("extension", ""),
                params.get("minimum"), params.get("maximum"))]
        if method == "document":
            row = self.db.execute("SELECT text FROM documents WHERE id=?", (params["id"],)).fetchone()
            if row is None:
                raise ValueError("文件已从索引移除，请重新搜索。")
            return row["text"]
        raise ValueError(f"不支持的操作：{method}")


def main():
    bridge = Bridge()
    try:
        for line in sys.stdin:
            try:
                request = json.loads(line)
                result = bridge.dispatch(request["method"], request.get("params", {}))
                response = {"ok": True, "result": result}
            except Exception as exc:
                traceback.print_exc(file=sys.stderr)
                response = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
            print(json.dumps(response, ensure_ascii=False), flush=True)
    finally:
        bridge.db.close()


if __name__ == "__main__":
    main()
