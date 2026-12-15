# Junctio
Desktopowy symulator skrzyżowania: rysowanie dróg, znaków i sygnalizacji oraz symulacja ruchu z użyciem SUMO. Projekt zaliczeniowy z przedmiotu Grafika Komputerowa i GUI. 

## Struktura projektu

```
Junctio/
├── docs/
│   ├── sumo.md                                – SUMO w projekcie
│   ├── znaki_sumo.md                          – mapowanie znaków na typy węzłów SUMO
│   └── port_sterowania.md                     – opis portu Sterowania
├── junctio/
│   ├── contracts.py                           – porty: umowa między GUI a modułami
│   ├── model.py                               – wspólny model danych (Wezel, Droga, Projekt)
│   ├── gui/
│   │   ├── images/icons/                      – ikony SVG paska bocznego i aplikacji
│   │   └── src/
│   │       ├── main.py                        – start GUI
│   │       ├── window.py                      – okno główne, pliki projektu, skróty
│   │       ├── sidebar.py                     – lewy pasek nawigacji
│   │       ├── pages.py                       – strony: Pliki, Edytor, Fazy, Symulacja, Statystyki
│   │       ├── canvas.py                      – rysowanie sceny, mysz, zoom
│   │       ├── session.py                     – warstwa pośrednia GUI ↔ moduły, zegar symulacji
│   │       ├── wiring.py                      – podpinanie adapterów modułów
│   │       ├── stubs.py                       – atrapy modułów
│   │       ├── demo_backend.py                – dane pokazowe dla trybu --demo
│   │       ├── ui_common.py                   – wspólne widżety, formularz, wykres
│   │       └── assets/                        – czcionki Poppins, kolory, style, teksty
│   ├── geometria/
│   │   ├── main.py                            – samodzielny edytor dróg
│   │   ├── adapter.py                         – adapter geometrii
│   │   ├── config.py                          – stałe i style rysowania
│   │   └── tester_adapter.py                  – test adaptera
│   ├── silnik/
│   │   ├── EnginePort.py                      – adapter silnika SUMO (TraCI)
│   │   ├── run_sim.py                         – test symulacji w konsoli
│   │   ├── pojazdy.add.xml                    – typy pojazdów
│   │   ├── intersection.*                     – sieć testowa SUMO
│   │   └── przyklad/skrzyzowanie_4_wloty/     – przykładowe skrzyżowanie z 4 wlotami
│   └── sterowanie/
│       ├── port_sterowania.py                 – adapter Sterowania
│       ├── fazy.py                            – fazy i programy świateł
│       ├── ruchy.py                           – relacje (kierunki) na skrzyżowaniu
│       ├── eksport_sumo.py                    – eksport sieci do SUMO
│       ├── skrzyzowanie_sumo.py
│       ├── potok.py                           – eksport sieci razem z fazami
│       ├── przyklad.py                        – przykładowe skrzyżowanie
│       └── demo_sumo.py                       – pokaz weryfikacji faz w konsoli
├── main.py                                    – start aplikacji
├── requirements.txt
└── README.md
```

Pliki `__init__.py` oznaczają foldery jako pakiety Pythona i pominięto je w drzewie.

## 1. Instalacja

W głównym folderze projektu wykonaj:

```bash
python -m pip install -r requirements.txt
```

Instalowane są PySide6 6.12.0 (interfejs) oraz SUMO 1.28.0 (`eclipse-sumo`, `traci`, `sumolib`). SUMO instaluje się razem z pakietem pip, więc osobny instalator nie jest potrzebny. Projekt sprawdzono na Pythonie 3.13.

## 2. Uruchomienie

W głównym folderze projektu:

| Polecenie | Co uruchamia |
|---|---|
| `python main.py --demo` | GUI z danymi pokazowymi: wszystkie ekrany działają |
| `python main.py` | GUI z podłączonymi modułami; brakujące zastępują atrapy |
| `python -m junctio.sterowanie.demo_sumo` | weryfikacja przykładowych programów świateł i eksport do SUMO (konsola) |
| `cd junctio/geometria` → `python main.py` | samodzielny edytor dróg z krzywymi Béziera |

## 3. Obsługa aplikacji

### Ekrany

| Ekran | Co można zrobić |
|---|---|
| Pliki projektu | nowy projekt, otwórz, zapisz, zapisz jako, ostatnie projekty |
| Edytor skrzyżowania | dodawanie węzłów i dróg, zaznaczanie, przesuwanie, usuwanie, właściwości elementu |
| Fazy świateł | lista faz, czasy, kierunki z zielonym w fazie, dodawanie i usuwanie faz |
| Symulacja | start, pauza, krok, reset, prędkość symulacji |
| Statystyki | wskaźniki i wykresy (np. średnia prędkość w km/h w czasie) |

### Skróty

| Skrót | Działanie |
|---|---|
| `Ctrl+N` | nowy projekt |
| `Ctrl+O` | otwórz projekt |
| `Ctrl+S` | zapisz |
| `Ctrl+Shift+S` | zapisz jako |
| `Del` | usuń zaznaczony element |
| kółko myszy | przybliżanie i oddalanie |
| przeciąganie tła | przesuwanie widoku |

## 4. Architektura

GUI rozmawia z modułami wyłącznie przez porty z `junctio/contracts.py`. Każdy moduł ma jeden adapter, który dziedziczy po swoim porcie.

```
GUI ──→ contracts.py ──→ adapter modułu ──→ kod modułu
```

| Port | Moduł | Stan |
|---|---|---|
| `GeometryPort` | Geometria | adapter w trakcie dopasowania do kontraktu |
| `EnginePort` | Silnik | adapter gotowy, podłączanie do GUI w toku |
| `ControlPort` | Sterowanie | gotowy i podłączony |

Brakujący moduł `wiring.py` zastępuje atrapą ze `stubs.py`, więc aplikacja zawsze się uruchamia.

## 5. Konwencje

### Współrzędne i czas

- Współrzędne w metrach, oś Y w górę; kąty w radianach (0 = oś X, przeciwnie do ruchu wskazówek zegara).
- Czas symulacji napędza GUI, SUMO liczy z krokiem 0,1 s.
- Plik projektu to JSON, pliki sieci SUMO to XML.

### Znaki w węźle

| `Wezel.rodzaj` | Typ węzła w SUMO |
|---|---|
| `brak` | `right_before_left` |
| `swiatla` | `traffic_light` |
| `pierwszenstwo` | `priority` |
| `stop` | `priority_stop` |
| `stop_wszystkie` | `allway_stop` |

### Fazy świateł

```
zielone ──→ żółte (3 s) ──→ wszystkie czerwone (2 s) ──→ następna faza
```

- Id kierunku ma postać `"N→S"` (droga wlotowa → droga wylotowa), id fazy: `"P1"`, `"P2"`…
- Czas zielonego musi być większy od zera; Sterowanie ostrzega przy zielonym krótszym niż 5 s.
- Sterowanie sprawdza kolizje kierunków i odrzuca program, który pozwala na jednoczesny przejazd kolidujących relacji.

## 6. Uproszczenia przyjęte w projekcie

- **Tryb demo:** w `--demo` ruch pojazdów i wykres statystyk to dane pokazowe. Pojazdy nie reagują na światła; prawdziwy ruch liczy SUMO po podłączeniu Silnika.
- **Czasy żółtego i „wszystkich czerwonych”:** stałe (3 s i 2 s), nie edytuje się ich w module Sterowania.
- **Zielone warunkowe:** wyznacza je Sterowanie samodzielnie, użytkownik ich nie wybiera.
- **Jedna droga = dwa kierunki:** narysowana droga to jeden obiekt `Droga`; podział na kierunki (`<id>_tam`, `<id>_powrot`) robi eksport do SUMO.
- **Fazy poza modelem danych:** fazy przechowuje adapter Sterowania i zapisuje je w osobnej sekcji pliku projektu.
- **Jedna symulacja naraz:** TraCI utrzymuje jedno połączenie z SUMO, więc w aplikacji działa jeden silnik.
- **Poza zakresem prototypu:** zawracanie, zmiana pasa, rondo i widok 3D (planowane jako rozszerzenia), motywy ciemny i wysokiego kontrastu, język EN, eksport PNG/PDF.

## 7. Dokumentacja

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
