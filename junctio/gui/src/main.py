"""Junctio – entry-point dla frontendu aplikacji.

Uruchomienie:  python main.py           (uruchomienie z podłączalnymi modułami  - docelowo)
               python main.py --demo    (uruchomienie dema                      - atrapa danych do oglądania GUI)
Podłączanie prawdziwych modułów: wiring.py.
"""

import ctypes
import sys
from pathlib import Path

from PySide6.QtGui     import QFont, QIcon
from PySide6.QtWidgets import QApplication

from assets.theme import styles, fonts, colors
from window import MainWindow
from wiring import create_backend

""" Ustawienie katalogu z ikonami, nazw ikon aplikacji oraz IP aplikacji. """
ICON_DIR = Path(__file__).resolve().parent.parent / "images" / "icons"
ICON_NAMES = ("Juntio_Icon.ico", "Juntio_Icon.svg")
APP_ID = "junctio.simulator.1"                       


def load_app_icon():
    """ Zwraca QIcon z folderu images/icons niezależnie od katalogu roboczego (pusty QIcon, gdy brak pliku). """
    for name in ICON_NAMES:
        path = ICON_DIR / name
        if path.is_file():
            return QIcon(str(path))
    print(f"[Junctio] Nie znaleziono ikony aplikacji w: {ICON_DIR} (szukano: {', '.join(ICON_NAMES)})")
    return QIcon()


def main():
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)

    app = QApplication(sys.argv)
    app.setWindowIcon(load_app_icon())

    fonts.load_fonts()                              # po utworzeniu QApplication
    font = QFont(fonts.FONTS["regular"])
    font.setPointSizeF(10.5)
    app.setFont(font)

    app.setStyleSheet(styles.build(colors.LIGHT))   # po load_fonts()

    win = MainWindow(create_backend(demo="--demo" in sys.argv))
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()