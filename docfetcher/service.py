import logging
import msvcrt
import os
import subprocess
import sys
import threading
import time
import winreg
from pathlib import Path

from .index import connect, data_dir, get_setting, scan_root, set_setting


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "PythonDocFetcher"
ROOT = Path(__file__).resolve().parent.parent


def background_command():
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    if not pythonw.exists():
        raise FileNotFoundError(f"未找到后台程序所需的 {pythonw}")
    return [str(pythonw), str(ROOT / "background.py")]


def autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, RUN_NAME)
    except FileNotFoundError:
        return False
    return value == subprocess.list2cmdline(background_command())


def set_autostart(enabled: bool) -> None:
    command = subprocess.list2cmdline(background_command())
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            current, _ = winreg.QueryValueEx(key, RUN_NAME)
        except FileNotFoundError:
            current = None
        if current is not None and current != command:
            raise RuntimeError("同名启动项已被其他程序使用，未修改")
        if enabled:
            winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, command)
        elif current is not None:
            winreg.DeleteValue(key, RUN_NAME)


def start_background() -> None:
    subprocess.Popen(background_command(), cwd=str(ROOT),
                     creationflags=subprocess.CREATE_NO_WINDOW,
                     close_fds=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def is_running(db) -> bool:
    try:
        return time.time() - float(get_setting(db, "heartbeat", "0")) < 12
    except ValueError:
        return False


def heartbeat(db_path: Path, stop: threading.Event) -> None:
    db = None
    try:
        db = connect(db_path)
        while not stop.is_set():
            set_setting(db, "heartbeat", str(time.time()))
            if get_setting(db, "stop", "0") == "1":
                stop.set()
                break
            stop.wait(2)
    except Exception as exc:
        logging.exception("后台心跳失败，索引进程将停止")
        if db is not None:
            try:
                set_setting(db, "background_error", f"后台心跳失败: {type(exc).__name__}: {exc}")
            except Exception:
                logging.exception("无法保存后台心跳错误")
        stop.set()
    finally:
        if db is not None:
            db.close()


def main() -> None:
    directory = data_dir()
    logging.basicConfig(filename=str(directory / "background.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    lock_file = (directory / "background.lock").open("a+b")
    lock_file.seek(0)
    try:
        msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock_file.close()
        return
    db = None
    stop = threading.Event()
    thread = None
    try:
        db_path = directory / "index.sqlite3"
        db = connect(db_path)
        set_setting(db, "stop", "0")
        set_setting(db, "background_error", "")
        set_setting(db, "heartbeat", str(time.time()))
        thread = threading.Thread(target=heartbeat, args=(db_path, stop), daemon=True)
        thread.start()
        refresh = get_setting(db, "refresh")
        while not stop.is_set():
            roots = db.execute("SELECT id,path FROM roots ORDER BY path").fetchall()
            for root in roots:
                if stop.is_set():
                    break
                set_setting(db, "progress", root["path"])
                scan_root(db, root["id"], root["path"], stop.is_set)
            set_setting(db, "progress", "")
            for _ in range(5):
                if stop.wait(1):
                    break
                current = get_setting(db, "refresh")
                if current != refresh:
                    refresh = current
                    break
    except Exception as exc:
        logging.exception("后台索引进程异常退出")
        if db is not None:
            try:
                set_setting(db, "background_error", f"{type(exc).__name__}: {exc}")
            except Exception:
                logging.exception("无法保存后台错误状态")
    finally:
        stop.set()
        if thread:
            thread.join(timeout=10)
        if db is not None:
            try:
                set_setting(db, "heartbeat", "0")
                set_setting(db, "progress", "")
            finally:
                db.close()
        lock_file.seek(0)
        msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
        lock_file.close()


if __name__ == "__main__":
    main()
