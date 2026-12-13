"""Panel boczny: nawigacja, ustawienia i karta aktualnego projektu."""

# importy z pakietów standardowych

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QToolButton, QVBoxLayout,
                               QWidget)

# importy ikon i etykiet

from assets.theme import icons
from ui_common import label

ICONS = icons.ICONS

# gui/src/sidebar.py  ->  gui/images/icons/
ICON_DIR = Path(__file__).resolve().parent.parent / "images" / "icons"

_WARNED = set()


def icon_path(key, fallback=None):
    """Zwraca absolutną ścieżkę do ikony albo None.

    Wartość z ICONS może być ścieżką względną (zależną od katalogu roboczego), dlatego szukamy pliku
    po samej nazwie w ICON_DIR. `fallback` to nazwa pliku używana, gdy klucza nie ma w ICONS.
    Inline SVG (wartość zaczynająca się od "<") nie jest tu obsługiwany – zwracamy None.
    """
    val = ICONS.get(key) or fallback
    if not val:
        return None
    val = str(val)
    if val.lstrip().startswith("<"):
        return None
    for candidate in (ICON_DIR / Path(val).name, Path(val)):
        if candidate.is_file():
            return str(candidate)
    if val not in _WARNED:  # ostrzegamy raz na plik, żeby nie zalewać konsoli
        _WARNED.add(val)
        print(f"[Junctio] Nie znaleziono ikony '{key}': {val} (szukano w {ICON_DIR})")
    return None


"""Pojedyncza pozycja panelu bocznego (ikona + tekst + opcjonalna wartość po prawej)."""

class NavItem(QPushButton):

    def __init__(self, icon_key, text, value=None, checkable=True):
        super().__init__()
        self.setObjectName("nav")
        self.setCheckable(checkable)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(36)
        self._icon_key = icon_key

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(12)

        # Osobna etykieta na ikonę, aby nie nachodziła na tekst
        self.ico = QLabel()
        self.ico.setFixedSize(20, 20)
        self.ico.setScaledContents(True)

        path = icon_path(icon_key)
        if path:
            # QIcon renderuje SVG od razu w docelowym rozmiarze (ostrzej niż skalowanie QPixmap)
            self.ico.setPixmap(QIcon(path).pixmap(QSize(20, 20)))

        self.txt, self.val = QLabel(text), label(value or "", "muted")
        self.txt.setObjectName("navText")
        self.txt.setProperty("active", False)
        for w in (self.ico, self.txt, self.val):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)

        lay.addWidget(self.ico)
        lay.addWidget(self.txt)
        lay.addStretch()
        lay.addWidget(self.val)

        self.toggled.connect(self.set_active)

    def compact(self, on):
        self.txt.setVisible(not on)
        self.val.setVisible(not on and bool(self.val.text()))
        self.ico.setVisible(True)  # ikonę zostawiamy widoczną w trybie kompaktowym

    def set_active(self, active):
        self.txt.setProperty("active", active)
        self.txt.style().unpolish(self.txt)
        self.txt.style().polish(self.txt)

"""Pełny pasek boczny z grupami zakładek """

class Sidebar(QWidget):
    page = Signal(int)   # indeks wybranej strony
    info = Signal(str)   # kliknięto pozycję bez implementacji (np. Ustawienia)

    def __init__(self):
        super().__init__()
        self.setFixedWidth(254)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 12, 0, 25)
        v.setSpacing(0)

        self.head = head = QHBoxLayout()
        head.setSpacing(12)

        self.logo = QLabel()
        logo_path = icon_path("logo")
        if logo_path:
            self.logo.setPixmap(QPixmap(logo_path))

        self.brand = label("Junctio", "brand")

        # przycisk zwijania panelu (widoczny tylko w trybie rozwiniętym)
        self.toggle_btn = tb = QToolButton()
        tb.setObjectName("toggle")
        toggle_path = icon_path("panel", fallback="Zwijacz.svg")
        if toggle_path:
            tb.setIcon(QIcon(toggle_path))
        tb.setIconSize(QSize(22, 22))
        tb.setFixedSize(34, 34)
        tb.setCursor(Qt.PointingHandCursor)
        tb.clicked.connect(self.toggle)

        # strzałka rozwijająca panel -> po prawej stronie logo przy zwiniętym pasku
        self.expand_btn = eb = QToolButton()
        eb.setObjectName("expand")
        expand_path = icon_path("arrow")
        if expand_path:
            eb.setIcon(QIcon(expand_path))
        eb.setIconSize(QSize(16, 16))
        eb.setFixedSize(20, 34)
        eb.setCursor(Qt.PointingHandCursor)
        eb.clicked.connect(self.toggle)
        eb.hide()

        # kolejność ma znaczenie -> strzałka stoi bezpośrednio za logo
        head.addWidget(self.logo)
        head.addWidget(eb)
        head.addWidget(self.brand)
        head.addStretch()
        head.addWidget(tb)
        v.addLayout(head)
        v.addSpacing(32)
        v.addWidget(self._line())

        self.group, self.items, self.sections = QButtonGroup(self), [], []

        self.group.setExclusive(True)

        """ Grupy zakładek w pasku bocznym """

        groups = (("Projekt", [("folder", "Pliki projektu")]),
                  ("Tworzenie", [("editor", "Edytor skrzyżowania"), ("lights", "Fazy świateł")]),
                  ("Symulacja", [("play", "Symulacja"), ("stats", "Statystyki")]))
        for title, entries in groups:
            v.addSpacing(24)
            sec = label(title, "section")
            sec.setFixedHeight(16)
            self.sections.append(sec)
            v.addWidget(sec)
            v.addSpacing(8)
            for i, (ic, text) in enumerate(entries):
                if i:
                    v.addSpacing(8)
                it = NavItem(ic, text)
                self.group.addButton(it, len(self.items))
                self.items.append(it)
                v.addWidget(it)
        self.group.idClicked.connect(self.page)

        v.addStretch()
        v.addWidget(self._line())
        v.addSpacing(24)
        self.bottom = []

        """ Zakładki pomocnicze - informacje, ułatwienia dostępu """

        for i, (ic, text, val) in enumerate((("gear", "Ustawienia", None), ("palette", "Motyw", "Jasny"),
                                             ("lang", "Język", "PL"), ("help", "Pomoc", None))):
            if i:
                v.addSpacing(8)
            it = NavItem(ic, text, val, checkable=False)
            it.clicked.connect(lambda _=False, t=text: self.info.emit(t))
            self.bottom.append(it)
            v.addWidget(it)
        v.addSpacing(24)
        v.addWidget(self._line())
        v.addSpacing(24)

        card = QHBoxLayout()
        card.setContentsMargins(6, 0, 0, 0)
        card.setSpacing(12)
        box = QFrame()
        box.setObjectName("fileicon")
        box.setFixedSize(42, 42)
        bl = QHBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        fi = QLabel()
        fi.setFixedSize(42, 42)
        file_path = icon_path("file")
        if file_path:
            fi.setPixmap(QPixmap(file_path))
        fi.setAlignment(Qt.AlignCenter)
        bl.addWidget(fi)
        self.fname, self.fstat = label("", "small"), label("", "small")
        self.card_txt = QWidget()
        tl = QVBoxLayout(self.card_txt)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(2)
        tl.addWidget(self.fname)
        tl.addWidget(self.fstat)
        card.addWidget(box)
        card.addWidget(self.card_txt)
        card.addStretch()
        v.addLayout(card)

    @staticmethod
    def _line():
        ln = QFrame()
        ln.setObjectName("line")
        ln.setFixedHeight(1)
        return ln

    def set_current(self, idx):
        self.group.button(idx).setChecked(True)

    def set_file(self, name, status):
        self.fname.setText(name)
        self.fstat.setText(status)

    def toggle(self):
        compact = self.width() > 100
        self.setFixedWidth(60 if compact else 254)
        self.head.setSpacing(8 if compact else 12)

        for w in (self.brand, self.card_txt, *self.sections):
            w.setVisible(not compact)

        # zwinięty: logo + strzałka obok siebie; rozwinięty: logo + napis + przycisk zwijania
        self.toggle_btn.setVisible(not compact)
        self.expand_btn.setVisible(compact)
        self.head.setSpacing(0 if compact else 12)

        for it in (*self.items, *self.bottom):
            it.compact(compact)