import ctypes
import os
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from tkinterdnd2 import COPY, DND_FILES, TkinterDnD

from .index import add_root, connect, data_dir, get_setting, normalize, remove_root, search, set_setting
from .service import autostart_enabled, is_running, set_autostart, start_background


def enable_high_dpi():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    user32.GetAwarenessFromDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user32.GetAwarenessFromDpiAwarenessContext.restype = ctypes.c_int
    user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user32.SetProcessDpiAwarenessContext.restype = ctypes.c_int
    context = user32.GetThreadDpiAwarenessContext()
    if not context:
        raise ctypes.WinError(ctypes.get_last_error())
    awareness = user32.GetAwarenessFromDpiAwarenessContext(context)
    if awareness < 0:
        raise ctypes.WinError(ctypes.get_last_error())
    if awareness == 0 and not user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
        raise ctypes.WinError(ctypes.get_last_error())


class Application(TkinterDnD.Tk):
    def __init__(self):
        enable_high_dpi()
        super().__init__()
        self.title("本地文档搜索")
        self.iconbitmap(str(Path(__file__).with_name("app.ico")))
        self.geometry("1250x760")
        self.minsize(850, 560)
        self.configure_theme()
        self.db_path = data_dir() / "index.sqlite3"
        self.db = connect(self.db_path)
        self.events = queue.Queue()
        self.generation = 0
        self.preview_generation = 0
        self.roots = []
        self.matches = []
        self.last_query = ""
        self.build()
        self.refresh_roots()
        self.update_status()
        self.events_timer = self.after(100, self.drain_events)
        self.protocol("WM_DELETE_WINDOW", self.close)
        if not is_running(self.db):
            self.start_worker()

    def configure_theme(self):
        self.configure(background="#1e1e1e")
        style = ttk.Style(self)
        style.theme_use("clam")
        font = ("Microsoft YaHei UI", 10)
        style.configure(".", font=font, background="#1e1e1e", foreground="#cccccc")
        style.configure("TFrame", background="#1e1e1e")
        style.configure("Sidebar.TFrame", background="#252526")
        style.configure("TLabel", background="#1e1e1e", foreground="#cccccc")
        style.configure("Section.TLabel", background="#252526", foreground="#bbbbbb",
                        font=("Microsoft YaHei UI", 10, "bold"), padding=(12, 9))
        style.configure("PanelTitle.TLabel", background="#252526", foreground="#cccccc",
                        font=("Microsoft YaHei UI", 10, "bold"), padding=(12, 8))
        style.configure("TButton", background="#3a3d41", foreground="#ffffff",
                        borderwidth=0, focuscolor="#007acc", padding=(10, 5))
        style.map("TButton", background=[("disabled", "#2d2d30"), ("pressed", "#505357"),
                                         ("active", "#4b4f54")],
                  foreground=[("disabled", "#777777")])
        style.configure("Accent.TButton", background="#007acc", foreground="#ffffff")
        style.map("Accent.TButton", background=[("disabled", "#2d2d30"), ("pressed", "#0062a3"),
                                                ("active", "#168bd2")],
                  foreground=[("disabled", "#777777")])
        style.configure("TEntry", fieldbackground="#3c3c3c", foreground="#f0f0f0",
                        insertcolor="#ffffff", bordercolor="#3c3c3c", lightcolor="#3c3c3c",
                        darkcolor="#3c3c3c", padding=5)
        style.map("TEntry", bordercolor=[("focus", "#007acc")],
                  lightcolor=[("focus", "#007acc")], darkcolor=[("focus", "#007acc")])
        style.configure("TCombobox", fieldbackground="#3c3c3c", background="#3c3c3c",
                        foreground="#f0f0f0", insertcolor="#ffffff", arrowcolor="#cccccc",
                        bordercolor="#3c3c3c",
                        lightcolor="#3c3c3c", darkcolor="#3c3c3c", padding=4)
        style.map("TCombobox", fieldbackground=[("readonly", "#3c3c3c")],
                  selectbackground=[("readonly", "#3c3c3c")],
                  selectforeground=[("readonly", "#f0f0f0")],
                  background=[("active", "#505050")])
        self.option_add("*TCombobox*Listbox.background", "#3c3c3c")
        self.option_add("*TCombobox*Listbox.foreground", "#f0f0f0")
        self.option_add("*TCombobox*Listbox.selectBackground", "#094771")
        self.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        style.configure("Treeview", background="#1e1e1e", fieldbackground="#1e1e1e",
                        foreground="#cccccc", borderwidth=0,
                        rowheight=tkfont.Font(root=self, font=font).metrics("linespace") + 8)
        style.map("Treeview", background=[("selected", "#094771")],
                  foreground=[("selected", "#ffffff")])
        style.configure("Treeview.Heading", background="#252526", foreground="#bbbbbb",
                        borderwidth=0, padding=(8, 6), font=("Microsoft YaHei UI", 10))
        style.map("Treeview.Heading", background=[("active", "#37373d")])
        style.configure("TScrollbar", background="#5a5a5a", troughcolor="#1e1e1e",
                        bordercolor="#1e1e1e", arrowcolor="#cccccc", relief="flat")
        style.map("TScrollbar", background=[("active", "#797979")])
        style.configure("TPanedwindow", background="#333333")
        style.configure("TCheckbutton", background="#1e1e1e", foreground="#cccccc",
                        indicatorcolor="#3c3c3c", focuscolor="#1e1e1e")
        style.map("TCheckbutton", background=[("active", "#1e1e1e")],
                  foreground=[("disabled", "#777777")],
                  indicatorcolor=[("selected", "#007acc"), ("pressed", "#168bd2")])

    def build(self):
        bar = ttk.Frame(self, padding=(12, 12, 12, 8))
        bar.pack(fill="x")
        self.query = tk.StringVar()
        entry = ttk.Entry(bar, textvariable=self.query)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda event: self.start_search())
        ttk.Button(bar, text="搜索", command=self.start_search, style="Accent.TButton").pack(side="left", padx=6)
        ttk.Button(bar, text="打开原文件", command=self.open_file).pack(side="left")

        filters = ttk.Frame(self, padding=(12, 0, 12, 10))
        filters.pack(fill="x")
        ttk.Label(filters, text="搜索目录").pack(side="left")
        self.root_filter = ttk.Combobox(filters, state="readonly", width=20)
        self.root_filter.pack(side="left", padx=5)
        ttk.Label(filters, text="类型").pack(side="left")
        self.extension = ttk.Combobox(filters, values=["全部", ".txt", ".md", ".html", ".pdf",
                                                       ".docx", ".xlsx", ".pptx"], width=7)
        self.extension.set("全部")
        self.extension.pack(side="left", padx=5)
        ttk.Label(filters, text="大小（字节）").pack(side="left")
        self.minimum = ttk.Entry(filters, width=7)
        self.minimum.pack(side="left", padx=3)
        ttk.Label(filters, text="至").pack(side="left")
        self.maximum = ttk.Entry(filters, width=7)
        self.maximum.pack(side="left", padx=3)

        layout = ttk.Panedwindow(self, orient="horizontal")
        layout.pack(fill="both", expand=True, padx=12)
        left = ttk.Frame(layout, width=250, style="Sidebar.TFrame")
        right = ttk.Panedwindow(layout, orient="vertical")
        layout.add(left, weight=1)
        layout.add(right, weight=4)
        heading = ttk.Label(left, text="索引目录 · 拖入添加", style="Section.TLabel")
        heading.pack(fill="x")
        self.root_list = tk.Listbox(left, exportselection=False, background="#252526",
                                    foreground="#cccccc", selectbackground="#094771",
                                    selectforeground="#ffffff", borderwidth=0, highlightthickness=0,
                                    activestyle="none", font=("Microsoft YaHei UI", 10))
        self.root_list.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        root_buttons = ttk.Frame(left, style="Sidebar.TFrame", padding=(8, 0, 8, 8))
        root_buttons.pack(fill="x")
        root_buttons.columnconfigure((0, 1), weight=1)
        ttk.Button(root_buttons, text="添加", command=self.add_directory, width=0).grid(
            row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(root_buttons, text="移除", command=self.remove_directory, width=0).grid(
            row=0, column=1, sticky="ew")
        ttk.Button(root_buttons, text="刷新索引", command=self.refresh_index, width=0).grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        for target in (left, heading, self.root_list, root_buttons, *root_buttons.winfo_children()):
            target.drop_target_register(DND_FILES)
            target.dnd_bind("<<DropEnter>>", lambda _: COPY)
            target.dnd_bind("<<DropPosition>>", lambda _: COPY)
            target.dnd_bind("<<Drop>>", self.drop_directories)

        results_frame = ttk.Frame(right)
        preview_frame = ttk.Frame(right)
        right.add(results_frame, weight=2)
        right.add(preview_frame, weight=3)
        ttk.Label(results_frame, text="搜索结果", style="PanelTitle.TLabel").pack(fill="x")
        results_body = ttk.Frame(results_frame)
        results_body.pack(fill="both", expand=True)
        self.results = ttk.Treeview(results_body, columns=("name", "path", "type", "size", "modified"),
                                    show="headings", selectmode="browse")
        for column, title, width in (("name", "文件名", 170), ("path", "路径", 370),
                                     ("type", "类型", 70), ("size", "大小", 80),
                                     ("modified", "修改时间", 145)):
            self.results.heading(column, text=title)
            self.results.column(column, width=width, stretch=column == "path")
        self.results.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(results_body, command=self.results.yview)
        scroll.pack(side="right", fill="y")
        self.results.configure(yscrollcommand=scroll.set)
        self.results.bind("<<TreeviewSelect>>", self.show_preview)
        self.results.bind("<Double-1>", lambda event: self.open_file())
        ttk.Label(preview_frame, text="文本预览  ·  原始排版请打开原文件",
                  style="PanelTitle.TLabel").pack(fill="x")
        self.preview = tk.Text(preview_frame, wrap="word", state="disabled",
                               background="#1e1e1e", foreground="#d4d4d4",
                               selectbackground="#264f78", selectforeground="#ffffff",
                               insertbackground="#ffffff", borderwidth=0, highlightthickness=0,
                               padx=12, pady=10, font=("Consolas", 11))
        self.preview.pack(side="left", fill="both", expand=True)
        preview_scroll = ttk.Scrollbar(preview_frame, command=self.preview.yview)
        preview_scroll.pack(side="right", fill="y")
        self.preview.configure(yscrollcommand=preview_scroll.set)
        self.preview.tag_configure("match", background="#9e6a03", foreground="#ffffff")

        controls = ttk.Frame(self, padding=(12, 8, 12, 10))
        controls.pack(side="bottom", fill="x", before=layout)
        self.status = tk.StringVar(value="正在启动")
        ttk.Label(controls, textvariable=self.status, width=20).pack(side="left", fill="x", expand=True)
        ttk.Button(controls, text="查看错误", command=self.show_issues).pack(side="left", padx=3)
        ttk.Button(controls, text="启动后台", command=self.start_worker).pack(side="left", padx=3)
        ttk.Button(controls, text="停止后台", command=self.stop_worker).pack(side="left", padx=3)
        self.autostart = tk.BooleanVar()
        try:
            self.autostart.set(autostart_enabled())
        except OSError as exc:
            messagebox.showerror("读取自启动失败", str(exc), parent=self)
        ttk.Checkbutton(controls, text="登录时启动后台", variable=self.autostart,
                        command=self.toggle_autostart).pack(side="left", padx=4)

    def refresh_roots(self):
        selected = self.root_filter.get()
        self.roots = self.db.execute("SELECT id,path FROM roots ORDER BY path").fetchall()
        self.root_list.delete(0, "end")
        for row in self.roots:
            self.root_list.insert("end", row["path"])
        choices = ["全部目录"] + [row["path"] for row in self.roots]
        self.root_filter["values"] = choices
        self.root_filter.set(selected if selected in choices else choices[0])

    def add_directory(self):
        path = filedialog.askdirectory(parent=self)
        if path:
            self.add_directories((path,))

    def drop_directories(self, event):
        try:
            paths = self.tk.splitlist(event.data)
        except tk.TclError as exc:
            messagebox.showerror("拖放失败", f"无法读取拖放的路径：{exc}", parent=self)
            return COPY
        if not paths:
            messagebox.showerror("拖放失败", "未收到文件夹路径。", parent=self)
            return COPY
        self.add_directories(paths)
        return COPY

    def add_directories(self, paths):
        errors = []
        added = False
        for path in paths:
            try:
                add_root(self.db, path)
                added = True
            except (OSError, ValueError) as exc:
                errors.append(f"{path}\n{exc}")
        if added:
            self.refresh_roots()
            self.refresh_index()
        if errors:
            messagebox.showerror("添加失败", "\n\n".join(errors), parent=self)

    def remove_directory(self):
        selection = self.root_list.curselection()
        if not selection:
            messagebox.showinfo("移除目录", "请先选择一个索引目录。", parent=self)
            return
        row = self.roots[selection[0]]
        if messagebox.askyesno("移除索引", f"移除索引目录？不会删除原文件。\n\n{row['path']}", parent=self):
            remove_root(self.db, row["id"])
            self.refresh_roots()
            self.start_search()

    def start_worker(self):
        if is_running(self.db):
            return
        try:
            start_background()
            self.status.set("后台启动中…")
        except OSError as exc:
            messagebox.showerror("后台启动失败", str(exc), parent=self)

    def stop_worker(self):
        if is_running(self.db):
            set_setting(self.db, "stop", "1")
            self.status.set("正在停止后台…")
        else:
            messagebox.showinfo("后台状态", "后台未运行。", parent=self)

    def refresh_index(self):
        if not is_running(self.db):
            self.start_worker()
        set_setting(self.db, "refresh", str(time.time_ns()))
        self.status.set("已请求重新检查索引")

    def toggle_autostart(self):
        try:
            set_autostart(self.autostart.get())
        except (OSError, RuntimeError) as exc:
            self.autostart.set(not self.autostart.get())
            messagebox.showerror("自启动设置失败", str(exc), parent=self)

    def update_status(self):
        running = is_running(self.db)
        progress = get_setting(self.db, "progress")
        error = get_setting(self.db, "background_error")
        count = self.db.execute("SELECT COUNT(*) FROM issues").fetchone()[0]
        if error:
            text = f"后台异常：{error}"
        elif running and progress:
            text = f"正在索引：{progress}"
        else:
            text = "后台运行中" if running else "后台未运行"
        if count:
            text += f"  |  {count} 个索引问题"
        self.status.set(text)
        self.status_timer = self.after(2000, self.update_status)

    def show_issues(self):
        issues = self.db.execute("SELECT path,message FROM issues ORDER BY path").fetchall()
        error = get_setting(self.db, "background_error")
        text = "\n\n".join(f"{row['path']}\n{row['message']}" for row in issues)
        if error:
            text = "后台错误：" + error + "\n\n" + text
        messagebox.showinfo("索引问题", text or "没有记录的问题。", parent=self)

    def start_search(self):
        query = self.query.get()
        try:
            low = int(self.minimum.get()) if self.minimum.get().strip() else None
            high = int(self.maximum.get()) if self.maximum.get().strip() else None
            if (low is not None and low < 0) or (high is not None and high < 0):
                raise ValueError("大小不能为负数")
            if low is not None and high is not None and low > high:
                raise ValueError("最小大小不能大于最大大小")
            extension = self.extension.get().strip().lower()
            if extension == "全部":
                extension = ""
            if extension and not extension.startswith("."):
                raise ValueError("文件类型应以点开头，例如 .pdf")
        except ValueError as exc:
            messagebox.showerror("搜索条件无效", str(exc), parent=self)
            return
        root_id = next((row["id"] for row in self.roots if row["path"] == self.root_filter.get()), None)
        self.generation += 1
        generation = self.generation
        self.last_query = query
        self.preview_generation += 1
        self.clear_preview()

        def work():
            db = None
            try:
                db = connect(self.db_path)
                rows = search(db, query, root_id, extension, low, high)
                self.events.put(("search", generation, rows, None))
            except Exception as exc:
                self.events.put(("search", generation, None, f"{type(exc).__name__}: {exc}"))
            finally:
                if db is not None:
                    db.close()
        threading.Thread(target=work, daemon=True).start()

    def show_preview(self, event=None):
        selection = self.results.selection()
        if not selection:
            return
        doc_id = int(selection[0])
        self.preview_generation += 1
        generation = self.preview_generation
        query = self.last_query

        def work():
            db = None
            try:
                db = connect(self.db_path)
                row = db.execute("SELECT text FROM documents WHERE id=?", (doc_id,)).fetchone()
                if row is None:
                    raise ValueError("文件已从索引移除，请重新搜索")
                self.events.put(("preview", generation, (row["text"], query), None))
            except Exception as exc:
                self.events.put(("preview", generation, None, f"{type(exc).__name__}: {exc}"))
            finally:
                if db is not None:
                    db.close()
        threading.Thread(target=work, daemon=True).start()

    def drain_events(self):
        try:
            while True:
                kind, generation, value, error = self.events.get_nowait()
                if generation != (self.generation if kind == "search" else self.preview_generation):
                    continue
                if error:
                    messagebox.showerror("操作失败", error, parent=self)
                elif kind == "search":
                    self.results.delete(*self.results.get_children())
                    self.matches = value
                    for row in value:
                        self.results.insert("", "end", iid=str(row["id"]), values=(
                            Path(row["path"]).name, row["path"], Path(row["path"]).suffix, row["size"],
                            time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(row["modified_ns"] / 1e9))))
                    self.title(f"本地文档搜索 — {len(value)} 个结果")
                else:
                    self.render_preview(*value)
        except queue.Empty:
            pass
        self.events_timer = self.after(100, self.drain_events)

    def clear_preview(self):
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.configure(state="disabled")

    def render_preview(self, text, query):
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        normalized = normalize(text)
        needle = normalize(query)
        position = 0
        while needle:
            found = normalized.find(needle, position)
            if found < 0:
                break
            self.preview.insert("end", text[position:found])
            self.preview.insert("end", text[found:found + len(needle)], "match")
            position = found + len(needle)
        self.preview.insert("end", text[position:])
        self.preview.configure(state="disabled")
        self.preview.see("1.0")

    def open_file(self):
        selection = self.results.selection()
        if not selection:
            messagebox.showinfo("打开文件", "请先选择搜索结果。", parent=self)
            return
        path = self.results.item(selection[0], "values")[1]
        try:
            os.startfile(path)
        except OSError as exc:
            messagebox.showerror("打开失败", str(exc), parent=self)

    def close(self):
        self.after_cancel(self.events_timer)
        self.after_cancel(self.status_timer)
        self.db.close()
        self.destroy()


def main():
    app = Application()
    app.mainloop()
