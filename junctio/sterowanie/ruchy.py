"""Ruchy przez skrzyżowanie liczone prosto z modelu, bez uruchamiania SUMO.

Ruch to jedna relacja: wjazd drogą `wlot`, wyjazd drogą `wylot`. Lista ruchów
odpowiada połączeniom, które netconvert tworzy z opcją --no-turnarounds: każdy wlot
z każdym wylotem oprócz tej samej drogi (bez zawracania). Dokładną listę i macierz
kolizji i tak sprawdza potem SUMO (potok.eksportuj_z_fazami).

Kierunek (prosto, w lewo, w prawo) wynika z kąta między kierunkiem jazdy przy
wjeździe a kierunkiem przy wyjeździe. Oś Y jest w górę, więc kąt dodatni to skręt w lewo.

Moduł działa z każdym obiektem projektu, który ma pola z model.py
(wezly: id, x, y, rodzaj; drogi: id, od, do, ksztalt, pasy_tam, pasy_powrot, glowna).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import combinations

PROSTO = "prosto"
W_LEWO = "w lewo"
W_PRAWO = "w prawo"

PROG_PROSTO_DEG = 30.0       # |kąt skrętu| do tej wartości to jazda prosto
PROG_NAPRZECIW_DEG = 135.0   # wloty o kierunkach różniących się bardziej są naprzeciw siebie


@dataclass(frozen=True)
class Ruch:
    wlot: str          # id drogi, którą auto wjeżdża
    wylot: str         # id drogi, którą auto wyjeżdża
    kierunek: str      # PROSTO | W_LEWO | W_PRAWO
    kat_wlotu: float   # kierunek jazdy przy wjeździe [stopnie], 0 = na wschód, 90 = na północ

    @property
    def relacja(self) -> tuple[str, str]:
        return (self.wlot, self.wylot)

    @property
    def id(self) -> str:
        return f"{self.wlot}→{self.wylot}"

    @property
    def opis(self) -> str:
        return f"{self.wlot} → {self.wylot} ({self.kierunek})"


# ---------------------------------------------------------------- geometria

def _punkty(droga, wezly: dict) -> list[tuple[float, float]]:
    a, b = wezly[droga.od], wezly[droga.do]
    return [(a.x, a.y), *[tuple(p) for p in droga.ksztalt], (b.x, b.y)]


def _wektor_od(punkty: list, start: int, krok: int) -> tuple[float, float] | None:
    """Wektor od punktu `start` do pierwszego różnego punktu w kierunku `krok`."""
    x0, y0 = punkty[start]
    i = start + krok
    while 0 <= i < len(punkty):
        dx, dy = punkty[i][0] - x0, punkty[i][1] - y0
        if math.hypot(dx, dy) > 1e-9:
            return dx, dy
        i += krok
    return None


def _kat(wektor: tuple[float, float]) -> float:
    return math.degrees(math.atan2(wektor[1], wektor[0])) % 360


def _kat_skretu(wjazd: tuple[float, float], wyjazd: tuple[float, float]) -> float:
    """Kąt od kierunku wjazdu do kierunku wyjazdu, w stopniach (-180, 180]; dodatni = w lewo."""
    iloczyn_wekt = wjazd[0] * wyjazd[1] - wjazd[1] * wyjazd[0]
    iloczyn_skal = wjazd[0] * wyjazd[0] + wjazd[1] * wyjazd[1]
    return math.degrees(math.atan2(iloczyn_wekt, iloczyn_skal))


def kierunek_skretu(kat_deg: float) -> str:
    if abs(kat_deg) <= PROG_PROSTO_DEG:
        return PROSTO
    return W_LEWO if kat_deg > 0 else W_PRAWO


def z_naprzeciwka(kat_a: float, kat_b: float) -> bool:
    """Czy dwa wloty są naprzeciw siebie (kierunki jazdy różnią się o więcej niż 135°)."""
    roznica = abs(kat_a - kat_b) % 360
    return min(roznica, 360 - roznica) > PROG_NAPRZECIW_DEG


# ---------------------------------------------------------------- ruchy

def wloty_i_wyloty(projekt, wezel_id: str):
    """Wloty i wyloty węzła: [(id drogi, wektor kierunku jazdy przy węźle, czy główna)].

    Wlot: wektor kierunku jazdy tuż przed węzłem. Wylot: wektor tuż za węzłem.
    """
    wezly = {w.id: w for w in projekt.wezly}
    wloty, wyloty = [], []
    for d in projekt.drogi:
        if wezel_id not in (d.od, d.do) or d.od not in wezly or d.do not in wezly:
            continue
        p = _punkty(d, wezly)
        if d.do == wezel_id:     # koniec drogi w węźle
            if d.pasy_tam and (v := _wektor_od(p, len(p) - 1, -1)):
                wloty.append((d.id, (-v[0], -v[1]), d.glowna))     # jazda od przedostatniego punktu do węzła
            if d.pasy_powrot and (v := _wektor_od(p, len(p) - 1, -1)):
                wyloty.append((d.id, v, d.glowna))                 # jazda od węzła w stronę początku drogi
        else:                    # początek drogi w węźle
            if d.pasy_tam and (v := _wektor_od(p, 0, 1)):
                wyloty.append((d.id, v, d.glowna))
            if d.pasy_powrot and (v := _wektor_od(p, 0, 1)):
                wloty.append((d.id, (-v[0], -v[1]), d.glowna))
    return wloty, wyloty


def ruchy_wezla(projekt, wezel_id: str) -> list[Ruch]:
    """Wszystkie ruchy przez węzeł: każdy wlot z każdym wylotem, bez zawracania."""
    wloty, wyloty = wloty_i_wyloty(projekt, wezel_id)
    wynik = []
    for wlot, wjazd, _ in wloty:
        for wylot, wyjazd, _ in wyloty:
            if wlot == wylot:
                continue   # zawracanie jest w bonusach, netconvert dostaje --no-turnarounds
            wynik.append(Ruch(wlot, wylot, kierunek_skretu(_kat_skretu(wjazd, wyjazd)), round(_kat(wjazd), 1)))
    return wynik


def podziel_na_zielone(ruchy: list[Ruch]) -> tuple[list[list[str]], list[list[str]]]:
    """Dzieli ruchy jednej fazy na pełne zielone (G) i zielone warunkowe (g).

    Warunkowe dostaje lewoskręt, gdy w tej samej fazie jadą prosto albo w prawo auta
    z wlotu naprzeciwko: lewoskręt musi je przepuścić. Reszta ma pełne zielone.
    Zgodność z regułami SUMO sprawdza potem fazy.sprawdz_program.
    """
    zielone, warunkowe = [], []
    for r in ruchy:
        ustepuje = r.kierunek == W_LEWO and any(
            o.wlot != r.wlot and o.kierunek in (PROSTO, W_PRAWO) and z_naprzeciwka(r.kat_wlotu, o.kat_wlotu)
            for o in ruchy)
        (warunkowe if ustepuje else zielone).append([r.wlot, r.wylot])
    return zielone, warunkowe


def domyslne_grupy(projekt, wezel_id: str) -> list[list[Ruch]]:
    """Domyślny podział ruchów na fazy: wloty naprzeciw siebie jadą razem, każdy inny wlot osobno.

    Na skrzyżowaniu z 4 wlotami daje 2 fazy (oś po osi), na skrzyżowaniu T dwie fazy:
    droga główna i wlot boczny. Fazy z drogą główną idą pierwsze.
    """
    wloty, _ = wloty_i_wyloty(projekt, wezel_id)
    ruchy = ruchy_wezla(projekt, wezel_id)
    katy = {wlot: _kat(wjazd) for wlot, wjazd, _ in wloty}
    glowne = {wlot for wlot, _, g in wloty if g}

    pary = sorted(
        ((a, b) for a, b in combinations(katy, 2) if z_naprzeciwka(katy[a], katy[b])),
        key=lambda ab: -min(abs(katy[ab[0]] - katy[ab[1]]) % 360, 360 - abs(katy[ab[0]] - katy[ab[1]]) % 360))
    grupy, uzyte = [], set()
    for a, b in pary:
        if a not in uzyte and b not in uzyte:
            grupy.append([a, b])
            uzyte |= {a, b}
    grupy += [[w] for w in katy if w not in uzyte]
    grupy.sort(key=lambda g: not (set(g) & glowne))   # stabilne: kolejność wlotów zostaje

    wynik = []
    for grupa in grupy:
        ruchy_grupy = [r for r in ruchy if r.wlot in grupa]
        if ruchy_grupy:
            wynik.append(ruchy_grupy)
    return wynik
