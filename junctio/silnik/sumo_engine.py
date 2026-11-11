"""Silnik symulacji ruchu oparty na SUMO (TraCI).

Implementuje EnginePort z contracts.py. GUI zna tylko ten interfejs: nie importuje traci,
a ten plik nie importuje niczego z Qt.

Uwaga: TraCI jest jednowątkowe i trzyma jedno globalne połączenie, więc w procesie może
działać tylko jeden SumoEngine, a wszystkie metody trzeba wołać z jednego wątku
(GUI woła je z timera Qt, więc to jest spełnione).
"""
from __future__ import annotations

import math
import shutil
from contextlib import contextmanager
from pathlib import Path

import traci
from traci.exceptions import FatalTraCIError, TraCIException

from junctio.silnik.contracts import BackendError, EnginePort, Series, SimStatus, StatsSnapshot, VehicleView

MAX_KROKOW_NA_WYWOLANIE = 100   # zabezpieczenie: jedno advance() nie wykona więcej kroków
PROBKA_CO_S = 1.0               # co ile s symulacji dopisujemy punkt do wykresów
MAX_PUNKTOW_WYKRESU = 600       # tyle ostatnich punktów trzymamy
SRODEK_POJAZDU = True           # SUMO podaje środek PRZODU pojazdu; True = przeliczamy na środek

# typ z pojazdy.add.xml -> (kind dla GUI, kolor lub None)
# GUI zna dziś tylko "car" | "truck" | "bus", więc motocykl i rower wyróżniamy kolorem.
TYPY = {
    "osobowy":  ("car",   None),
    "dlugi":    ("truck", None),
    "motocykl": ("car",   "#f59e0b"),
    "rower":    ("car",   "#22c55e"),
}


class SumoEngine(EnginePort):
    def __init__(self, cfg):
        super().__init__()
        self._cfg = Path(cfg)
        self._speed = 1.0
        self._connected = False
        self._running = False
        self._reset_state()

    # ------------------------------------------------------------------ połączenie

    def _reset_state(self):
        self._acc = 0.0               # czas symulacji do "wykonania", zostaje między advance()
        self._dt = 0.1                # krok SUMO, po starcie odczytany z konfiguracji
        self._entered = 0
        self._left = 0
        self._next_sample = 0.0
        self._avg_series = []         # [(t, średnia prędkość km/h)]
        self._count_series = []       # [(t, liczba pojazdów)]

    def _connect(self):
        self._reset_state()
        try:
            traci.start(["sumo", "-c", str(self._cfg), "--no-step-log", "true", "--no-warnings", "true"])
        except Exception as e:  # traci.start rzuca różne wyjątki (brak pliku, błąd konfiguracji...)
            raise BackendError(f"Nie udało się uruchomić SUMO: {e}") from e
        self._connected = True
        self._dt = traci.simulation.getDeltaT()

    def _disconnect(self):
        if self._connected:
            try:
                traci.close()
            except Exception:
                pass
        self._connected = False
        self._running = False

    def close(self):
        """Zamyka SUMO. Wołaj przy zamykaniu aplikacji, inaczej proces 'sumo' zostaje w tle."""
        self._disconnect()

    @contextmanager
    def _guard(self):
        """Błąd połączenia z SUMO zamienia na BackendError (GUI pokaże go użytkownikowi)."""
        try:
            yield
        except (FatalTraCIError, TraCIException) as e:
            self._disconnect()
            raise BackendError(f"Połączenie z SUMO zostało przerwane: {e}") from e

    # ------------------------------------------------------------------ EnginePort

    def check_ready(self) -> list:
        problemy = []
        if shutil.which("sumo") is None:
            problemy.append("Nie znaleziono programu SUMO (zainstaluj: pip install -r requirements.txt).")
        if not self._cfg.is_file():
            problemy.append(f"Brak pliku konfiguracji SUMO: {self._cfg}")
        return problemy

    def start(self):
        if not self._connected:
            self._connect()
        self._running = True
        self.status_changed.emit()

    def pause(self):
        self._running = False
        self.status_changed.emit()

    def reset(self):
        self._disconnect()
        self._connect()               # nowe SUMO od t = 0, w pauzie
        self.status_changed.emit()

    def step(self):
        if not self._connected:
            self._connect()
        self._krok_sumo()
        self.status_changed.emit()

    def set_speed(self, factor: float):
        self._speed = max(0.1, min(float(factor), 20.0))
        self.status_changed.emit()

    def advance(self, real_dt: float):
        if not (self._connected and self._running):
            return
        self._acc += real_dt * self._speed
        n = int(self._acc / self._dt)
        self._acc -= n * self._dt
        for _ in range(min(n, MAX_KROKOW_NA_WYWOLANIE)):
            self._krok_sumo()

    def status(self) -> SimStatus:
        if not self._connected:
            return SimStatus(0.0, False, self._speed, 0)
        with self._guard():
            return SimStatus(traci.simulation.getTime(), self._running, self._speed,
                             traci.vehicle.getIDCount())

    def vehicles(self) -> list:
        if not self._connected:
            return []
        wynik = []
        with self._guard():
            for vid in traci.vehicle.getIDList():
                dlugosc = traci.vehicle.getLength(vid)
                x, y = traci.vehicle.getPosition(vid)
                # SUMO: 0° = północ, zgodnie z zegarem. Kontrakt: 0 rad = oś X, przeciwnie do zegara.
                heading = math.radians(90.0 - traci.vehicle.getAngle(vid))
                if SRODEK_POJAZDU:
                    x -= math.cos(heading) * dlugosc / 2
                    y -= math.sin(heading) * dlugosc / 2
                kind, kolor = TYPY.get(traci.vehicle.getTypeID(vid), ("car", None))
                wynik.append(VehicleView(vid, x, y, heading, dlugosc, traci.vehicle.getWidth(vid),
                                         kind, kolor))
        return wynik

    def statistics(self) -> StatsSnapshot:
        if not self._connected:
            return StatsSnapshot()
        with self._guard():
            t = traci.simulation.getTime()
            predkosci = [traci.vehicle.getSpeed(v) for v in traci.vehicle.getIDList()]
        srednia = 3.6 * sum(predkosci) / len(predkosci) if predkosci else 0.0
        stojace = sum(1 for p in predkosci if p < 0.1)
        summary = [
            ("Czas symulacji", f"{t:.1f} s"),
            ("Pojazdy w sieci", str(len(predkosci))),
            ("Wjechało", str(self._entered)),
            ("Wyjechało", str(self._left)),
            ("Średnia prędkość", f"{srednia:.1f} km/h"),
            ("Pojazdy stojące", str(stojace)),
        ]
        series = [Series("Średnia prędkość", "km/h", list(self._avg_series)),
                  Series("Pojazdy w sieci", "szt.", list(self._count_series))]
        return StatsSnapshot(summary, series)

    # ------------------------------------------------------------------ wnętrze

    def _krok_sumo(self):
        with self._guard():
            traci.simulationStep()
            self._entered += traci.simulation.getDepartedNumber()
            self._left += traci.simulation.getArrivedNumber()
            self._probkuj()

    def _probkuj(self):
        """Raz na PROBKA_CO_S sekund symulacji dopisuje punkt do wykresów."""
        t = traci.simulation.getTime()
        if t < self._next_sample:
            return
        ids = traci.vehicle.getIDList()
        predkosci = [traci.vehicle.getSpeed(v) for v in ids]
        srednia = 3.6 * sum(predkosci) / len(predkosci) if predkosci else 0.0
        self._avg_series.append((t, srednia))
        self._count_series.append((t, len(ids)))
        del self._avg_series[:-MAX_PUNKTOW_WYKRESU]
        del self._count_series[:-MAX_PUNKTOW_WYKRESU]
        self._next_sample = t + PROBKA_CO_S