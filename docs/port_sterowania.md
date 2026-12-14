# Adapter ControlPort (`port_sterowania.py`)

`PortSterowania` to implementacja `ControlPort` z `junctio/gui/src/contracts.py`.
Podłącza fazy świateł z `fazy.py` do GUI i podaje kolory sygnalizatorów z symulacji SUMO.

| Metoda kontraktu | Co robi |
|---|---|
| `signalized_nodes()` | węzły z rodzajem `swiatla`, przez które da się przejechać |
| `movements(węzeł)` | ruchy wlot → wylot z kierunkiem, np. `N → E (w lewo)`; liczone z modelu (`ruchy.py`), bez SUMO |
| `phases(węzeł)` | fazy w kolejności cyklu; `duration_s` to czas zielonego |
| `add_phase`, `remove_phase`, `update_phase` | edycja faz; zła wartość → `BackendError`  |
| `signal_heads()` | jeden sygnalizator na połączenie, na linii zatrzymania pasa, kolor z działającej symulacji |

Zasady:

- Użytkownik zaznacza tylko, które ruchy mają zielone. Zielone warunkowe (`g`) adapter
  daje sam lewoskrętom, które muszą przepuścić auta z naprzeciwka.
- Nowe skrzyżowanie ze światłami od razu dostaje domyślne fazy: wloty naprzeciw siebie
  razem, każdy inny wlot osobno (4 wloty: 2 fazy, skrzyżowanie T: 2 fazy). Domyślne
  fazy przechodzą weryfikację SUMO bez błędów.
- Ruchy liczone z modelu zgadzają się z połączeniami netconvert (sprawdzone na
  skrzyżowaniu z 4 wlotami i na T). Pełną weryfikację kolizji robi `sprawdz_programy()`.
- Stan czerwony z żółtym (`u`) GUI dostaje jako `"red"`, bo kontrakt ma 4 stany.

## Podłączenie

**GUI (`wiring.py`):**

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))   # katalog główny repo (pakiet junctio)
from junctio.sterowanie.port_sterowania import PortSterowania

control = PortSterowania(projekt=lambda: <aktualny model projektu od Geometrii>)
```

`projekt` to funkcja zwracająca obiekt z polami jak w `model.py` (`wezly`, `drogi`).
Adapter importuje kontrakty tak samo jak GUI (`from contracts import ...`), więc GUI
łapie jego `BackendError` i pokazuje komunikat w okienku.

**Silnik:**

```python
from junctio.sterowanie.potok import eksportuj_z_fazami

# check_ready():
problemy += control.bledy_do_startu()              # błędy programów świateł (pełna weryfikacja w SUMO)

# start():
wynik = eksportuj_z_fazami(projekt, control.programy(), katalog)
traci.start(["sumo", "-n", str(wynik.siec), ...])  # signal_heads() czyta z tego połączenia sam
```

Bez działającej symulacji `signal_heads()` zwraca pustą listę.

**Zapis projektu (`GeometryPort` w `contracts.py`):** fazy są trzymane w adapterze,
a nie w modelu, więc plik projektu sam ich nie zapisze. Implementacja `GeometryPort` powinna:

- w `save_project` dołożyć do pliku `control.zapisz()` (słownik gotowy do JSON), np. pod kluczem `"sterowanie"`,
- w `open_project` zawołać `control.wczytaj(dane.get("sterowanie"))`,
- w `new_project` zawołać `control.wczytaj(None)`, żeby nowy projekt zaczynał od domyślnych faz.


