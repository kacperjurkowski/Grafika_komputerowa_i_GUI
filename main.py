import runpy
import sys
from pathlib import Path

GUI_SRC = Path(__file__).resolve().parent / "junctio" / "gui" / "src"

if __name__ == "__main__":
    sys.path.insert(0, str(GUI_SRC))     # GUI importuje swoje moduły (window, pages…) z junctio/gui/src
    runpy.run_path(str(GUI_SRC / "main.py"), run_name="__main__")