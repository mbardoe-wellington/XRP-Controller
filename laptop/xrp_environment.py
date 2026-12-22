"""Laptop startup checks. Importing this module never opens a window."""
import platform
import sys
from pathlib import Path


class StartupError(Exception):
    pass


def python_status(version):
    if version[:2] < (3, 8):
        return "FAIL"
    return "PASS" if version[:2] == (3, 12) else "WARNING"


def translated():
    if sys.platform == "darwin" and platform.machine() == "x86_64":
        import subprocess
        try:
            return subprocess.check_output(
                ["/usr/sbin/sysctl", "-n", "sysctl.proc_translated"],
                stderr=subprocess.DEVNULL, timeout=0.5).strip() == b"1"
        except (OSError, subprocess.SubprocessError):
            pass
    return False


def report(app_version, versions=None, error=None):
    # Avoid platform.platform() and external probes during normal startup.
    interpreter = sys.executable or "unknown"
    try:
        interpreter = interpreter.replace(str(Path.home()), "~", 1)
    except RuntimeError:
        pass
    lines = [
        f"Wellington XRP Driver Station {app_version}",
        f"{python_status(sys.version_info)} Python {sys.version.split()[0]} "
        "(3.12 recommended, 3.8 minimum)",
        f"Interpreter: {interpreter}",
        "Virtual environment: " + ("yes" if sys.prefix != sys.base_prefix else "no"),
        f"System: {platform.system()} {platform.mac_ver()[0] or platform.version()}",
        f"Python architecture: {platform.machine() or 'unknown'}",
    ]
    if translated():
        lines.append("WARNING Running under Rosetta. Prefer native ARM64 Python.")
    if versions:
        lines.append("PASS Tcl {} / Tk {} (both require 8.6+)".format(*versions))
    else:
        lines.append("Tcl/Tk: unavailable or unchecked (both require 8.6+)")
    try:
        from importlib.metadata import version
        lines.append(f"Bleak: {version('bleak')}")
    except (ImportError, OSError, ValueError):
        lines.append("Bleak version unavailable")
    if error:
        lines.append(f"FAIL {error}")
    else:
        lines.append("PASS Tkinter window and Bleak imports")
    return "\n".join(lines)


def check_tk(tk):
    versions = (tk.call("info", "patchlevel"), tk.call("package", "provide", "Tk"))
    if any(not v or int(tk.call("package", "vcompare", v, "8.6")) < 0 for v in versions):
        raise StartupError("Detected Tcl {} and Tk {}. Both require 8.6 or newer. "
                           "Install Python 3.12 with current Tk support.".format(*versions))
    return versions


def initialize():
    if python_status(sys.version_info) == "FAIL":
        raise StartupError("Python 3.8 or newer required. Install Python 3.12.")
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, scrolledtext
    except (ImportError, OSError) as exc:
        raise StartupError(f"Cannot load Tkinter ({exc}). Install Python with Tcl/Tk support.") from exc

    root = None
    try:
        root = tk.Tk()
        versions = check_tk(root.tk)
    except (tk.TclError, OSError, StartupError) as exc:
        if root is not None:
            root.destroy()
        if isinstance(exc, StartupError):
            raise
        raise StartupError(f"Cannot open the Tkinter window ({exc}). Check your graphical "
                           "desktop and run python -m tkinter. Repair Python's Tk support if needed.") from exc
    return root, versions


def start(app_version):
    root = versions = None
    try:
        root, versions = initialize()
        try:
            from bleak import BleakClient, BleakScanner
        except (ImportError, OSError) as exc:
            reason = ("Bleak is missing" if getattr(exc, "name", None) == "bleak"
                      and isinstance(exc, ModuleNotFoundError) else "Cannot load Bleak or a dependency")
            raise StartupError(f"{reason} ({exc}). Activate the project environment and run "
                               "python -m pip install -r requirements.txt in the project folder. "
                               "Check that your IDE uses the same interpreter.") from exc
        return root, versions
    except StartupError as exc:
        if root is not None:
            root.destroy()
        print(report(app_version, versions, exc), file=sys.stderr)
        raise SystemExit(1) from None


def copy_report(window, text):
    import tkinter as tk
    try:
        window.clipboard_clear()
        window.clipboard_append(text)
    except tk.TclError:
        return "Copy failed. Select the text and copy manually."
    return "Diagnostics copied."


def show_diagnostics(root, text):
    import tkinter as tk
    window = tk.Toplevel(root)
    window.title("System Diagnostics")
    body = tk.Text(window, wrap="word", width=68, height=15, padx=10, pady=10)
    body.insert("1.0", text)
    body.configure(state="disabled")
    body.pack(fill="both", expand=True)
    status = tk.Label(window)
    status.pack()
    tk.Button(window, text="Copy Diagnostics",
              command=lambda: status.configure(text=copy_report(window, text))).pack(side="left", padx=8, pady=8)
    tk.Button(window, text="Close", command=window.destroy).pack(side="right", padx=8)
    window.bind("<Escape>", lambda event: window.destroy())
    body.focus_set()
    return window
