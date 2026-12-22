"""Local Thonny integration. Never import or execute a student program."""
import ast
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
DEFAULT_FOLDER = Path.home() / "Documents" / "XRP Programs"
SETTINGS = Path.home() / ".wellington-xrp" / "settings.json"


def load_settings(path=SETTINGS):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {key: Path(value) for key, value in data.items()
                if key in ("thonny", "folder") and isinstance(value, str)
                and "\0" not in value and Path(value).is_absolute()}
    except (OSError, ValueError, AttributeError):
        return {}


def save_settings(settings, path=SETTINGS):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, default=str, indent=2), encoding="utf-8")


def executable(location, platform=sys.platform):
    path = Path(location)
    if platform == "darwin" and path.suffix.lower() == ".app":
        path = path / "Contents" / "MacOS" / "thonny"
    name = "thonny.exe" if platform == "win32" else "thonny"
    if (path.is_absolute() and path.name.lower() == name and path.is_file()
            and os.access(path, os.X_OK)):
        return path
    raise ValueError("Choose thonny.exe on Windows or Thonny.app on macOS.")


def discover(configured=None, platform=sys.platform):
    candidates = [configured] if configured else []
    if platform == "win32":
        for key, suffix in (("LOCALAPPDATA", "Programs/Thonny"),
                            ("ProgramFiles", "Thonny"), ("ProgramFiles(x86)", "Thonny")):
            if os.getenv(key):
                candidates.append(Path(os.environ[key]) / suffix / "thonny.exe")
    elif platform == "darwin":
        candidates.extend([Path("/Applications/Thonny.app"), Path.home() / "Applications/Thonny.app"])
    # Search explicit PATH entries, avoiding an implicit current-directory lookup.
    name = "thonny.exe" if platform == "win32" else "thonny"
    candidates.extend(Path(entry) / name for entry in os.get_exec_path()
                      if Path(entry).is_absolute())
    for location in candidates:
        try:
            return executable(location, platform)
        except (ValueError, OSError):
            continue
    return None


def outside_examples(path, examples=EXAMPLES):
    resolved = Path(path).resolve()
    original = examples.resolve()
    if original == resolved or original in resolved.parents:
        raise ValueError("Choose a student folder outside the original examples folder.")
    return resolved


def launch(location, program=None, platform=sys.platform):
    args = [str(executable(location, platform))]
    if program is not None:
        path = outside_examples(program)
        if not path.is_file() or path.suffix.lower() != ".py":
            raise ValueError("Select an existing Python (.py) file.")
        args.append(str(path))
    return subprocess.Popen(args)


@dataclass(frozen=True)
class Example:
    path: Path
    title: str
    description: str
    category: str
    helpers: tuple


def discover_examples(folder=EXAMPLES):
    """Read docstrings and local imports without running MicroPython."""
    files = {p.stem: p for p in sorted(folder.glob("*.py"))
             if p.is_file() and not p.is_symlink() and not p.name.startswith("_")}
    entries = []
    for stem, path in files.items():
        description = category = ""
        imports = set()
        try:
            tree = ast.parse(path.read_bytes())
            lines = (ast.get_docstring(tree) or "").splitlines()
            description = lines[0] if lines else ""
            for line in lines:
                if line.startswith("Category:"):
                    category = line.partition(":")[2].strip()
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    imports.add(node.module)
                elif isinstance(node, ast.Import):
                    imports.update(alias.name for alias in node.names)
        except (OSError, SyntaxError, ValueError):
            pass
        # Keep the shared experiment dependency visible even in incomplete ZIPs.
        local = imports.intersection(set(files) | {"one_meter"}) - {stem}
        helpers = tuple(folder / (name + ".py") for name in sorted(local))
        title = stem.replace("_", " ").title()
        entries.append(Example(path, title, description, category, helpers))
    return entries


def create_copy(example, folder, name, examples=EXAMPLES):
    folder = outside_examples(folder, examples)
    name = name.strip()
    if not name or any(ch in name for ch in '/\\:*?"<>|') or name.startswith("."):
        raise ValueError("Enter a filename without a folder, for example my_drive.py.")
    if not Path(name).suffix:
        name += ".py"
    if Path(name).suffix.lower() != ".py":
        raise ValueError("Use a Python filename ending in .py.")
    target = folder / name
    folder.mkdir(parents=True, exist_ok=True)
    if target.exists() or any(p.name.casefold() == name.casefold() for p in example.helpers):
        raise FileExistsError(f"{name} is already used. Choose another filename.")
    for helper in example.helpers:
        if not helper.is_file() or helper.is_symlink():
            raise ValueError(f"Missing supporting file {helper.name}. Extract the full project.")
        dest = folder / helper.name
        if dest.exists():
            if dest.is_symlink() or dest.read_bytes() != helper.read_bytes():
                raise FileExistsError(f"{helper.name} differs. Choose another student folder.")
            continue
        with helper.open("rb") as src, dest.open("xb") as out:
            shutil.copyfileobj(src, out)
    with example.path.open("rb") as src, target.open("xb") as out:
        shutil.copyfileobj(src, out)
    return target
