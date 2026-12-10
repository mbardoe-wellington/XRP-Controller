"""Launch the Wellington XRP Driver Station on the laptop."""

from pathlib import Path
import runpy
import sys


if __name__ == "__main__":
    laptop_dir = Path(__file__).resolve().parent / "laptop"
    sys.path.insert(0, str(laptop_dir))
    runpy.run_path(str(laptop_dir / "xrp_controller.py"), run_name="__main__")
