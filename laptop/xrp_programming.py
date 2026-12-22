"""Student programming tools for the driver station."""
import os
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText
import webbrowser

import xrp_thonny as tools


class ProgrammingTools:
    def __init__(self, root, menu, clear_keys):
        self.root = root
        self.clear_keys = clear_keys
        self.settings = tools.load_settings()
        self.browser = None
        items = tk.Menu(menu, tearoff=False)
        menu.add_cascade(label="Tools", menu=items)
        for label, action in [
            ("Open Thonny", self.open_thonny),
            ("Configure Thonny Location…", self.configure),
            ("Browse Examples…", self.browse),
            ("Open Examples Folder", lambda: self.folder(tools.EXAMPLES)),
            ("Open Student Program in Thonny…", self.select_program),
            ("Open Student Programs Folder", self.student_folder),
            ("Choose Student Programs Folder…", self.choose_folder),
        ]:
            items.add_command(label=label, command=lambda fn=action: self.run(fn))

    def run(self, action):
        self.clear_keys()
        try:
            action()
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("Programming tools", str(error), parent=self.root)

    @property
    def workspace(self):
        return tools.outside_examples(self.settings.get("folder", tools.DEFAULT_FOLDER))

    def remember(self, key, value):
        settings = dict(self.settings, **{key: value})
        tools.save_settings(settings)
        self.settings = settings

    def configure(self):
        location = filedialog.askopenfilename(
            parent=self.root, title="Choose Thonny.app or thonny.exe",
            initialdir="/Applications" if sys.platform == "darwin" else str(Path.home()))
        if location:
            path = tools.executable(location)
            self.remember("thonny", Path(location))
            return path

    def open_thonny(self, program=None):
        self.clear_keys()
        path = tools.discover(self.settings.get("thonny"))
        if not path:
            answer = messagebox.askyesnocancel(
                "Thonny not found",
                "Locate an installed copy of Thonny?\n\n"
                "Yes: choose Thonny.app or thonny.exe.\n"
                "No: visit https://thonny.org/ to download Thonny.\n"
                "Cancel: stay in the driver station.", parent=self.root)
            if answer is False:
                webbrowser.open("https://thonny.org/")
            if not answer:
                return
            path = self.configure()
            if not path:
                return
        try:
            process = tools.launch(path, program)
        except OSError as error:
            raise ValueError(f"Cannot open Thonny. Check Tools → Configure Thonny Location.\n{error}") from error
        self.root.after(1500, lambda: self.check_launch(process))

    def check_launch(self, process):
        if process.poll() not in (None, 0):
            messagebox.showerror("Thonny closed", "Try launching Thonny directly, then check "
                                 "Tools → Configure Thonny Location.", parent=self.root)

    def choose_folder(self):
        folder = filedialog.askdirectory(parent=self.root, title="Choose Student Programs Folder")
        if folder:
            self.remember("folder", tools.outside_examples(folder))

    def student_folder(self):
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.folder(self.workspace)

    def folder(self, path):
        self.clear_keys()
        if not path.is_dir():
            raise ValueError(f"Folder missing: {path}\nExtract the full project before opening examples.")
        if sys.platform == "win32":
            os.startfile(str(path))
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])

    def select_program(self):
        self.workspace.mkdir(parents=True, exist_ok=True)
        program = filedialog.askopenfilename(parent=self.root, initialdir=str(self.workspace),
                                             filetypes=[("Python programs", "*.py")])
        if program:
            if tools.EXAMPLES in Path(program).resolve().parents:
                self.browse()
            else:
                self.open_thonny(program)

    def copy(self, example, edit):
        name = simpledialog.askstring(
            "Create Student Copy", f"Filename in {self.workspace}", parent=self.browser,
            initialvalue="my_" + example.path.name)
        if not name:
            return
        target = tools.create_copy(example, self.workspace, name)
        self.note.set(f"Saved {target}")
        if edit or messagebox.askyesno("Student copy saved", f"{target}\n\nOpen in Thonny?",
                                       parent=self.browser):
            self.open_thonny(target)

    def browse(self):
        if self.browser and self.browser.winfo_exists():
            self.browser.lift()
            self.browser.focus_set()
            return
        entries = tools.discover_examples()
        if not entries:
            raise ValueError(f"No Python examples found in {tools.EXAMPLES}. Extract the full project.")
        window = self.browser = tk.Toplevel(self.root)
        window.title("XRP examples")
        self.note = tk.StringVar(value="Open in Thonny creates a personal copy first.")
        choices = ttk.Treeview(window, columns=("name", "file", "category"),
                               show="headings", height=8, selectmode="browse")
        for key, title in zip(choices["columns"], ("Example", "Filename", "Category")):
            choices.heading(key, text=title)
        for i, item in enumerate(entries):
            choices.insert("", "end", iid=str(i), values=(item.title, item.path.name, item.category))
        if not any(item.category for item in entries):
            choices.configure(displaycolumns=("name", "file"))
        choices.pack(fill="x", padx=10, pady=8)
        details = tk.Label(window, justify="left", anchor="w", wraplength=730)
        details.pack(fill="x", padx=10)
        bar = ttk.Frame(window)
        bar.pack(fill="x", padx=10, pady=8)
        tk.Label(window, textvariable=self.note, wraplength=730).pack()
        source = ScrolledText(window, state="disabled", wrap="none", height=10)

        def toggle_source():
            if source.winfo_manager():
                source.pack_forget()
                view.configure(text="View Source")
                window.geometry("800x410")
            else:
                window.geometry("800x580")
                source.pack(fill="both", expand=True, padx=10, pady=8)
                view.configure(text="Hide Source")
                source.focus_set()


        def selected():
            if not choices.selection():
                raise ValueError("Select an example first.")
            return entries[int(choices.selection()[0])]

        def display(event=None):
            if not choices.selection():
                return
            item = selected()
            info = item.description or "No description available."
            if item.helpers:
                info += "\nCopied alongside your program. Upload together: " + ", ".join(
                    path.name for path in item.helpers)
            details.configure(text=info)
            source.configure(state="normal")
            source.delete("1.0", "end")
            try:
                source.insert("1.0", item.path.read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeError) as error:
                source.insert("1.0", str(error))
            source.configure(state="disabled")

        window.geometry("800x410")
        view = ttk.Button(bar, text="View Source", command=toggle_source)
        view.pack(side="left", padx=3)
        for label, action in [
            ("Open in Thonny", lambda: self.copy(selected(), True)),
            ("Create Student Copy", lambda: self.copy(selected(), False)),
            ("Open Examples Folder", lambda: self.folder(tools.EXAMPLES)),
        ]:
            ttk.Button(bar, text=label, command=lambda fn=action: self.run(fn)).pack(side="left", padx=3)
        choices.bind("<<TreeviewSelect>>", display)
        choices.selection_set("0")
        choices.focus_set()
