"""Adapter ControlPort: podłącza fazy świateł z fazy.py do GUI.

GUI widzi sterowanie tylko przez metody ControlPort (junctio/gui/src/contracts.py):

    signalized_nodes()            skrzyżowania ze światłami
    movements(węzeł)              ruchy, którym można dać zielone (wlot → wylot)
    phases(węzeł)                 fazy w kolejności cyklu
    add_phase / remove_phase / update_phase
    signal_heads()                kolory sygnalizatorów odczytane z działającej symulacji SUMO

Jak to działa:
- Ruchy liczymy z modelu projektu (ruchy.py), bez uruchamiania SUMO, więc edycja faz
  w GUI jest natychmiastowa.
- Użytkownik zaznacza tylko, które ruchy mają zielone. Czy lewoskręt dostaje zielone
  warunkowe ('g'), adapter decyduje sam: tak, gdy w tej fazie jadą auta z naprzeciwka.
- Dla nowego skrzyżowania ze światłami adapter od razu proponuje domyślne fazy
  (wloty naprzeciw siebie razem, każdy inny wlot osobno).
- Pełną weryfikację z macierzą kolizji SUMO robi sprawdz_programy() (np. przed startem
  symulacji), bo wymaga uruchomienia netconvert.
- signal_heads() czyta stan świateł z połączenia traci, które otworzył Silnik
  (traci.start). Bez działającej symulacji zwraca pustą listę.

Projekt dostajemy jako funkcję, która zwraca aktualny model (Geometria), więc adapter
zawsze widzi bieżące węzły i drogi i nie zależy od tego, gdzie leży model.py.
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from typing import Callable

import traci
from traci.exceptions import FatalTraCIError, TraCIException

# GUI importuje kontrakty jako moduł `contracts` (z katalogu junctio/gui/src). Musimy użyć
# tego samego modułu, inaczej GUI nie złapie naszego BackendError i nie pokaże komunikatu.
try:
    from contracts import BackendError, ControlPort, MovementView, PhaseView, SignalHeadView
except ImportError:   # poza GUI, np. testy uruchamiane z katalogu głównego repo
    from junctio.gui.src.contracts import (BackendError, ControlPort, MovementView, PhaseView,
                                           SignalHeadView)

from .eksport_sumo import BladEksportu, droga_z_krawedzi
from .fazy import Faza, Problem, ProgramSwiatel
from .ruchy import Ruch, domyslne_grupy, podziel_na_zielone, ruchy_wezla

DOMYSLNE_ZIELONE_S = 20.0
ODSTEP_SYGNALIZATOROW_M = 2.5   # kilka sygnalizatorów na jednym pasie stoi w rzędzie co tyle metrów

# znak stanu SUMO → stan sygnalizatora w GUI ("red" | "yellow" | "green" | "off")
KOLORY_SUMO = {
    "G": "green", "g": "green",
    "y": "yellow", "Y": "yellow",
    "r": "red", "R": "red", "s": "red",
    "u": "red",          # czerwone z żółtym: kontrakt ma 4 stany, a jechać jeszcze nie wolno
    "o": "off", "O": "off",
}


@dataclass
class _Faza:
    """Faza tak, jak edytuje ją GUI: które ruchy mają zielone i jak długo."""
    id: str
    nazwa: str
    zielone_s: float
    ruchy: list = field(default_factory=list)   # [(wlot, wylot), ...]


class PortSterowania(ControlPort):

    def __init__(self, projekt: Callable[[], object], symulacja=traci):
        """projekt: funkcja zwracająca aktualny model projektu (np. od Geometrii).
        symulacja: połączenie traci; domyślnie to, które otwiera traci.start() w Silniku."""
        super().__init__()
        self._projekt = projekt
        self._symulacja = symulacja
        self._fazy: dict[str, list[_Faza]] = {}
        self._licznik: dict[str, int] = {}

    # pomocnicze

    def _ruchy(self, node_id: str) -> list[Ruch]:
        return ruchy_wezla(self._projekt(), node_id)

    def _ze_swiatlami(self) -> list[str]:
        """Węzły z rodzajem 'swiatla', przez które da się przejechać (mają jakiś ruch)."""
        projekt = self._projekt()
        return [w.id for w in projekt.wezly if w.rodzaj == "swiatla" and ruchy_wezla(projekt, w.id)]

    def _wezel(self, node_id: str) -> list[_Faza]:
        """Fazy węzła do zmiany; nieznany węzeł albo węzeł bez świateł → BackendError."""
        if node_id not in self._ze_swiatlami():
            raise BackendError(f"Węzeł „{node_id}” nie ma sygnalizacji świetlnej.")
        return self._fazy_wezla(node_id)

    def _fazy_wezla(self, node_id: str) -> list[_Faza]:
        if node_id not in self._fazy:   # pierwszy raz: domyślny program
            self._fazy[node_id] = []
            for grupa in domyslne_grupy(self._projekt(), node_id):
                self._dodaj(node_id, [r.relacja for r in grupa])
        return self._fazy[node_id]

    def _nowe_id(self, node_id: str) -> str:
        self._licznik[node_id] = self._licznik.get(node_id, 0) + 1
        return f"P{self._licznik[node_id]}"

    def _dodaj(self, node_id: str, ruchy: list) -> _Faza:
        fazy = self._fazy[node_id]
        nazwy = {f.nazwa for f in fazy}
        n = len(fazy) + 1
        while f"Faza {n}" in nazwy:
            n += 1
        faza = _Faza(self._nowe_id(node_id), f"Faza {n}", DOMYSLNE_ZIELONE_S, list(ruchy))
        fazy.append(faza)
        return faza

    def _faza(self, node_id: str, phase_id: str) -> _Faza:
        for f in self._wezel(node_id):
            if f.id == phase_id:
                return f
        raise BackendError(f"Węzeł „{node_id}” nie ma fazy o id „{phase_id}”.")

    @staticmethod
    def _aktualne(faza: _Faza, ruchy: dict) -> list[Ruch]:
        """Ruchy fazy, które nadal istnieją (drogę mogły w międzyczasie usunąć)."""
        return [ruchy[r] for r in faza.ruchy if r in ruchy]

    # ControlPort: odczyt

    def signalized_nodes(self) -> list:
        return [(nid, f"Węzeł {nid}") for nid in self._ze_swiatlami()]

    def movements(self, node_id: str) -> list:
        if node_id not in self._ze_swiatlami():
            return []
        return [MovementView(r.id, r.opis) for r in self._ruchy(node_id)]

    def phases(self, node_id: str) -> list:
        if node_id not in self._ze_swiatlami():
            return []
        ruchy = {r.relacja: r for r in self._ruchy(node_id)}
        return [PhaseView(f.id, f.nazwa, f.zielone_s, [r.id for r in self._aktualne(f, ruchy)])
                for f in self._fazy_wezla(node_id)]

    # ControlPort: zmiany

    def add_phase(self, node_id: str):
        self._wezel(node_id)
        self._dodaj(node_id, [])
        self.changed.emit()

    def remove_phase(self, node_id: str, phase_id: str):
        faza = self._faza(node_id, phase_id)
        self._fazy[node_id].remove(faza)
        self.changed.emit()

    def update_phase(self, node_id: str, phase_id: str, name=None, duration_s=None, movements=None):
        faza = self._faza(node_id, phase_id)
        nowa_nazwa, nowy_czas, nowe_ruchy = faza.nazwa, faza.zielone_s, faza.ruchy

        if name is not None:
            nowa_nazwa = str(name).strip()
            if not nowa_nazwa:
                raise BackendError("Nazwa fazy nie może być pusta.")
            if any(f.nazwa == nowa_nazwa and f.id != phase_id for f in self._fazy[node_id]):
                raise BackendError(f"Faza o nazwie „{nowa_nazwa}” już istnieje.")

        if duration_s is not None:
            try:
                nowy_czas = float(duration_s)
            except (TypeError, ValueError):
                raise BackendError("Czas fazy musi być liczbą.") from None
            if not nowy_czas > 0:
                raise BackendError("Czas zielonego musi być większy od zera.")

        if movements is not None:
            po_id = {r.id: r.relacja for r in self._ruchy(node_id)}
            nieznane = [m for m in movements if m not in po_id]
            if nieznane:
                raise BackendError(f"Nieznany ruch: {', '.join(map(str, nieznane))}.")
            nowe_ruchy = [po_id[m] for m in dict.fromkeys(movements)]   # bez powtórzeń

        # zmieniamy dopiero, gdy wszystkie pola są poprawne
        faza.nazwa, faza.zielone_s, faza.ruchy = nowa_nazwa, nowy_czas, nowe_ruchy
        self.changed.emit()

    # ControlPort: symulacja

    def signal_heads(self) -> list:
        """Sygnalizatory ze stanem z działającej symulacji SUMO.

        Jeden sygnalizator na połączenie (pas wlotu → wylot), na linii zatrzymania pasa.
        Kilka połączeń z jednego pasa stoi w rzędzie, cofnięte co ODSTEP_SYGNALIZATOROW_M.
        """
        sim = self._symulacja
        try:
            if hasattr(sim, "isLoaded") and not sim.isLoaded():
                return []
            w_symulacji = set(sim.trafficlight.getIDList())
            wynik = []
            for nid in self._ze_swiatlami():
                if nid in w_symulacji:   # id programu świateł w SUMO = id węzła
                    wynik += self._sygnalizatory(sim, nid)
            return wynik
        except (FatalTraCIError, TraCIException):
            return []   # symulacja się zakończyła albo jeszcze nie ruszyła

    @staticmethod
    def _sygnalizatory(sim, nid: str) -> list:
        stan = sim.trafficlight.getRedYellowGreenState(nid)
        polaczenia = sim.trafficlight.getControlledLinks(nid)   # [indeks] → [(pas wlotu, pas wylotu, przez)]
        ksztalty, na_pasie, wynik = {}, {}, []
        for indeks, linki in enumerate(polaczenia):
            if not linki:
                continue
            pas = linki[0][0]
            if pas not in ksztalty:
                ksztalty[pas] = sim.lane.getShape(pas)
            (x1, y1), (x2, y2) = ksztalty[pas][-2:]          # ostatni odcinek pasa przed linią zatrzymania
            dlugosc = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1.0
            cofniecie = ODSTEP_SYGNALIZATOROW_M * na_pasie.get(pas, 0)
            na_pasie[pas] = na_pasie.get(pas, 0) + 1
            x = x2 - (x2 - x1) / dlugosc * cofniecie
            y = y2 - (y2 - y1) / dlugosc * cofniecie
            znak = stan[indeks] if indeks < len(stan) else "O"
            wynik.append(SignalHeadView(f"{nid}-{indeks}", x, y, KOLORY_SUMO.get(znak, "off")))
        return wynik

    # dla Silnika i eksportu

    def program(self, node_id: str) -> ProgramSwiatel:
        """Program świateł węzła w postaci z fazy.py (do eksportu i weryfikacji)."""
        ruchy = {r.relacja: r for r in self._ruchy(node_id)}
        fazy = []
        for f in self._wezel(node_id):
            zielone, warunkowe = podziel_na_zielone(self._aktualne(f, ruchy))
            fazy.append(Faza(f.nazwa, zielone=zielone, warunkowe=warunkowe, zielone_s=f.zielone_s))
        return ProgramSwiatel(node_id, fazy)

    def programy(self) -> list[ProgramSwiatel]:
        """Programy wszystkich skrzyżowań ze światłami, np. dla potok.eksportuj_z_fazami."""
        return [self.program(nid) for nid in self._ze_swiatlami()]

    def sprawdz_programy(self, katalog=None) -> list[Problem]:
        """Pełna weryfikacja w SUMO (netconvert + macierz kolizji). Trwa chwilę.

        katalog: gdzie zapisać pliki SUMO; domyślnie katalog tymczasowy.
        """
        from .potok import eksportuj_z_fazami   # tutaj, żeby sam import adaptera był lekki

        programy = self.programy()
        puste = [Problem("blad", f"węzeł „{p.wezel}” nie ma żadnej fazy") for p in programy if not p.fazy]
        if puste:
            return puste
        try:
            if katalog is not None:
                return eksportuj_z_fazami(self._projekt(), programy, katalog).problemy
            with tempfile.TemporaryDirectory() as tmp:
                return eksportuj_z_fazami(self._projekt(), programy, tmp).problemy
        except BladEksportu as e:
            return [Problem("blad", str(e))]

    def bledy_do_startu(self) -> list[str]:
        """Błędy, przez które nie wolno startować symulacji (do EnginePort.check_ready)."""
        return [f"Sygnalizacja: {p}" for p in self.sprawdz_programy() if p.poziom == "blad"]

    # ------------------------------------------------------------ zapis w pliku projektu

    def zapisz(self) -> dict:
        """Stan faz do zapisania w pliku projektu (JSON)."""
        return {"wersja": 1, "wezly": {
            nid: [{"id": f.id, "nazwa": f.nazwa, "zielone_s": f.zielone_s, "ruchy": [list(r) for r in f.ruchy]}
                  for f in fazy]
            for nid, fazy in self._fazy.items()}}

    def wczytaj(self, dane: dict | None):
        """Odtwarza fazy z pliku projektu. None albo {} = brak zapisanych faz (będą domyślne)."""
        fazy, licznik = {}, {}
        try:
            for nid, lista in ((dane or {}).get("wezly") or {}).items():
                fazy[nid] = [_Faza(str(f["id"]), str(f["nazwa"]), float(f["zielone_s"]),
                                   [(str(a), str(b)) for a, b in f.get("ruchy", [])]) for f in lista]
                numery = [int(f.id[1:]) for f in fazy[nid] if f.id[1:].isdigit()]
                licznik[nid] = max(numery, default=0)
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            raise BackendError(f"Nie można wczytać faz świateł z pliku: {e}") from None
        self._fazy, self._licznik = fazy, licznik
        self.changed.emit()
