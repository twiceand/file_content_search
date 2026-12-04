import os
import sqlite3
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

from .extract import SUPPORTED_EXTENSIONS, extract_text


INDEX_WORKERS = 4
MAX_PENDING_FILES = INDEX_WORKERS * 2


def data_path() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        raise RuntimeError("未设置 LOCALAPPDATA，无法确定本地数据目录")
    return Path(base) / "PythonDocFetcher"


def data_dir() -> Path:
    directory = data_path()
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def normalize(text: str) -> str:
    return text.translate(str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"))


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS roots (
            id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT NOT NULL UNIQUE
        );
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY, root_id INTEGER NOT NULL REFERENCES roots(id) ON DELETE CASCADE,
            path TEXT NOT NULL UNIQUE, size INTEGER NOT NULL, modified_ns INTEGER NOT NULL,
            text TEXT NOT NULL, normalized TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS document_fts USING fts5(
            normalized, content='documents', content_rowid='id',
            tokenize='trigram case_sensitive 1'
        );
        CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN
            INSERT INTO document_fts(rowid, normalized) VALUES (new.id, new.normalized);
        END;
        CREATE TRIGGER IF NOT EXISTS documents_ad AFTER DELETE ON documents BEGIN
            INSERT INTO document_fts(document_fts, rowid, normalized)
            VALUES('delete', old.id, old.normalized);
        END;
        CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
            INSERT INTO document_fts(document_fts, rowid, normalized)
            VALUES('delete', old.id, old.normalized);
            INSERT INTO document_fts(rowid, normalized) VALUES (new.id, new.normalized);
        END;
        CREATE TABLE IF NOT EXISTS issues (
            root_id INTEGER NOT NULL REFERENCES roots(id) ON DELETE CASCADE,
            path TEXT NOT NULL, message TEXT NOT NULL, PRIMARY KEY(root_id, path)
        );
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """)
    db.commit()
    return db


def canonical(path: str) -> str:
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def add_root(db: sqlite3.Connection, path: str) -> None:
    path = canonical(path)
    if not os.path.isdir(path):
        raise ValueError("所选目录不存在或不可访问")
    for row in db.execute("SELECT path FROM roots"):
        try:
            common = os.path.commonpath([path, row["path"]])
        except ValueError:
            continue
        if common in (path, row["path"]):
            raise ValueError("该目录与现有索引目录重复或包含关系")
    with db:
        db.execute("INSERT INTO roots(path) VALUES (?)", (path,))


def remove_root(db: sqlite3.Connection, root_id: int) -> None:
    with db:
        db.execute("DELETE FROM roots WHERE id=?", (root_id,))


def set_setting(db: sqlite3.Connection, key: str, value: str) -> None:
    with db:
        db.execute("INSERT INTO settings(key,value) VALUES (?,?) "
                   "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def get_setting(db: sqlite3.Connection, key: str, default: str = "") -> str:
    row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def extract_stable(path: str, size: int, modified_ns: int) -> str:
    text = extract_text(Path(path))
    after = os.stat(path)
    if (size, modified_ns) != (after.st_size, after.st_mtime_ns):
        raise OSError("读取期间文件发生变化，将在下次扫描重试")
    return text


def scan_root(db: sqlite3.Connection, root_id: int, root_path: str, should_stop=lambda: False) -> None:
    existing = {row["path"]: (row["size"], row["modified_ns"])
                for row in db.execute("SELECT path,size,modified_ns FROM documents WHERE root_id=?", (root_id,))}
    seen = set()
    failed_dirs = []
    issues = {}

    def walk_error(error: OSError) -> None:
        path = canonical(error.filename or root_path)
        failed_dirs.append(path)
        issues[path] = str(error)

    if not os.path.isdir(root_path):
        failed_dirs.append(root_path)
        issues[root_path] = "目录不存在或不可访问；保留原索引"
    else:
        pending = {}
        executor = ThreadPoolExecutor(max_workers=INDEX_WORKERS, thread_name_prefix="doc-index")

        def drain() -> bool:
            while pending and not should_stop():
                done, _ = wait(pending, timeout=0.1, return_when=FIRST_COMPLETED)
                if should_stop():
                    return False
                if not done:
                    continue
                with db:
                    if not db.execute("SELECT 1 FROM roots WHERE id=?", (root_id,)).fetchone():
                        return False
                    for future in done:
                        path, size, modified_ns = pending.pop(future)
                        try:
                            text = future.result()
                        except Exception as exc:
                            issues[path] = f"{type(exc).__name__}: {exc}"
                            continue
                        db.execute(
                            "INSERT INTO documents(root_id,path,size,modified_ns,text,normalized) "
                            "VALUES (?,?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET "
                            "root_id=excluded.root_id,size=excluded.size,modified_ns=excluded.modified_ns,"
                            "text=excluded.text,normalized=excluded.normalized",
                            (root_id, path, size, modified_ns, text, normalize(text)),
                        )
                return True
            return not should_stop()

        try:
            for current, dirs, files in os.walk(root_path, followlinks=False, onerror=walk_error):
                if should_stop():
                    return
                dirs[:] = [
                    name for name in dirs
                    if not os.path.islink(os.path.join(current, name))
                    and not os.path.isjunction(os.path.join(current, name))
                ]
                for name in files:
                    if should_stop():
                        return
                    path = canonical(os.path.join(current, name))
                    if os.path.islink(os.path.join(current, name)) or Path(path).suffix.lower() not in SUPPORTED_EXTENSIONS:
                        continue
                    seen.add(path)
                    try:
                        stat = os.stat(path)
                    except OSError as exc:
                        issues[path] = f"{type(exc).__name__}: {exc}"
                        continue
                    if existing.get(path) == (stat.st_size, stat.st_mtime_ns):
                        continue
                    while len(pending) >= MAX_PENDING_FILES:
                        if not drain():
                            return
                    future = executor.submit(extract_stable, path, stat.st_size, stat.st_mtime_ns)
                    pending[future] = (path, stat.st_size, stat.st_mtime_ns)
            while pending:
                if not drain():
                    return
        finally:
            executor.shutdown(wait=True, cancel_futures=True)

    if should_stop():
        return
    if not os.path.isdir(root_path) and root_path not in failed_dirs:
        failed_dirs.append(root_path)
        issues[root_path] = "扫描期间目录不可访问；保留原索引"
    with db:
        if not db.execute("SELECT 1 FROM roots WHERE id=?", (root_id,)).fetchone():
            return
        db.execute("DELETE FROM issues WHERE root_id=?", (root_id,))
        db.executemany("INSERT INTO issues(root_id,path,message) VALUES (?,?,?)",
                       ((root_id, path, message) for path, message in issues.items()))
        for path in existing.keys() - seen:
            if not any(path == directory or path.startswith(directory + os.sep) for directory in failed_dirs):
                db.execute("DELETE FROM documents WHERE root_id=? AND path=?", (root_id, path))


def search(db: sqlite3.Connection, query: str, root_id: int | None = None,
           extension: str = "", minimum: int | None = None, maximum: int | None = None,
           limit: int | None = None, offset: int = 0):
    needle = normalize(query)
    if not needle:
        return []
    clauses = ["instr(d.normalized, ?) > 0"]
    params = [needle]
    if len(needle) >= 3:
        clauses.append("d.id IN (SELECT rowid FROM document_fts WHERE document_fts MATCH ?)")
        params.append('"' + needle.replace('"', '""') + '"')
    if root_id is not None:
        clauses.append("d.root_id=?")
        params.append(root_id)
    if extension:
        clauses.append("lower(d.path) LIKE ? ESCAPE '\\'")
        escaped = extension.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        params.append("%" + escaped)
    if minimum is not None:
        clauses.append("d.size>=?")
        params.append(minimum)
    if maximum is not None:
        clauses.append("d.size<=?")
        params.append(maximum)
    sql = ("SELECT d.id,d.path,d.size,d.modified_ns FROM documents d WHERE "
           + " AND ".join(clauses) + " ORDER BY d.path")
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    return db.execute(sql, params).fetchall()
