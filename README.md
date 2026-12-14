# Junctio

Desktopowy symulator skrzyżowania. Użytkownik rysuje drogi i skrzyżowania, ustawia znaki i fazy świateł, a ruch pojazdów liczy SUMO. Na koniec ogląda statystyki i porównuje warianty.

## Uruchomienie

```
pip install -r requirements.txt
python main.py --demo
```

| Polecenie | Co uruchamia |
|---|---|
| `python main.py --demo` | GUI z przykładowymi danymi (pokaz wszystkich ekranów) |
| `python main.py` | GUI z podłączonymi modułami; brakujące zastępują atrapy |
| `python -m junctio.sterowanie.demo_sumo` | weryfikacja faz świateł i eksport do SUMO (konsola) |

## Funkcje
- edytor skrzyżowania: węzły, drogi na krzywych Béziera, zoom i przesuwanie widoku,
- fazy świateł z kontrolą kolizji kierunków (żółte 3 s, wszystkie czerwone 2 s),
- symulacja ruchu w SUMO (model jazdy IDM): start, pauza, krok, prędkość,
- statystyki z wykresami,
- zapis i odczyt projektu w JSON.

## Struktura projektu

```
Junctio/
├── main.py            start aplikacji: python main.py [--demo]
├── requirements.txt   zależności (PySide6, SUMO)
├── docs/              dokumentacja modułów
└── junctio/
    ├── contracts.py   porty: umowa między GUI a modułami
    ├── model.py       wspólny model danych (węzły, drogi, projekt)
    ├── gui/           okno, strony, kanwa, motywy (PySide6)
    ├── geometria/     rysowanie dróg i węzłów, krzywe Béziera
    ├── silnik/        symulacja ruchu w SUMO (TraCI)
    └── sterowanie/    fazy świateł, weryfikacja, eksport do SUMO
```

## Technologie

Python 3, PySide6 (Qt), SUMO 1.28 (`eclipse-sumo`, `traci`, `sumolib`), JSON i XML, Figma (projekt interfejsu).

## Architektura

GUI rozmawia z modułami wyłącznie przez porty z `junctio/contracts.py`. Każdy moduł ma jeden adapter, który dziedziczy po swoim porcie. Gdy modułu brakuje, `junctio/gui/src/wiring.py` podstawia atrapę, więc aplikacja zawsze się uruchamia.

```
GUI ──► contracts.py ──► adapter modułu ──► kod modułu
```

## Dokumentacja

- [Instrukcja obsługi](docs/instrukcja.md)
- [SUMO w projekcie](docs/sumo.md)
- [Znaki drogowe w SUMO](docs/znaki_sumo.md)
- [Port Sterowania](docs/port_sterowania.md)

## Zespół

| Rola | Osoba |
|---|---|
| Lider | Kacper Jurkowski |
| Geometria | Mateusz Woźniak |
| Silnik | Bartosz Kamiński |
| Sterowanie | Maciej Polanowski |
| GUI | Jan Hulbój |
