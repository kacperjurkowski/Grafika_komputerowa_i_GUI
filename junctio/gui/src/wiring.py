""" API do łączenia modułów backendowych z frontem GUI. 
    Po implementacji modułów należy zamienić atrapy z pliku stubs.py na docelowe moduły.
    Gdy moduł jest gotowy, należy go zaimportować i podstawić w funkcji create_backend().
"""

# importy bibliotek standardowych
import importlib
import sys
from pathlib import Path
from types import SimpleNamespace

# import funkcji budującej backend z hookami oraz atrap testowych
from contracts  import Backend, ControlPort
from stubs      import NullControl, NullEngine, NullGeometry

# Katalog główny repozytorium (src -> gui -> junctio -> repo). GUI startuje z junctio/gui/src, więc bez tego
# Python nie znalazłby pakietu `junctio` z modułami Sterowania.
REPO_ROOT = Path(__file__).resolve().parents[3]

# Adapter ControlPort dostarczony przez Sterowanie: (moduł, klasa). Ścieżkę modułu trzeba dopasować do repozytorium.
CONTROL_ADAPTER = ("junctio.sterowanie.port", "PortSterowania")

# Nazwa atrybutu (albo metody) modułu Geometrii, który zwraca bieżący model projektu.
# Adapter Sterowania liczy z niego ruchy, więc podstawiona Geometria musi go udostępniać.
GEOMETRY_MODEL_ATTR = "projekt"


def _model_provider(geometry):
    """ Zwraca funkcję dającą bieżący model projektu; adapter Sterowania woła ją przy każdej operacji. """
    if not geometry.available:      # bez Geometrii nie ma modelu: pusty projekt = brak skrzyżowań ze światłami
        pusty = SimpleNamespace(wezly=[], drogi=[])
        return lambda: pusty
    if not hasattr(geometry, GEOMETRY_MODEL_ATTR):
        raise TypeError(f"Geometria musi udostępniać bieżący model projektu jako „{GEOMETRY_MODEL_ATTR}” "
                        f"(atrybut albo metodę) – patrz GEOMETRY_MODEL_ATTR w wiring.py.")

    def model():
        value = getattr(geometry, GEOMETRY_MODEL_ATTR)
        return value() if callable(value) else value
    return model


def _load_control(geometry) -> ControlPort:
    """ Tworzy adapter sterowania albo atrapę, gdy modułu (lub SUMO) jeszcze nie ma. """
    module_name, class_name = CONTROL_ADAPTER
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as e:
        missing = e.name or ""
        if module_name == missing or module_name.startswith(missing + "."):    # nie istnieje sam moduł lub jego pakiet
            print(f"[Junctio] Nie znaleziono modułu sterowania „{module_name}” - używam atrapy "
                  f"(sprawdź CONTROL_ADAPTER w wiring.py).")
            return NullControl()
        if missing in ("traci", "sumolib"):                                    # adapter wymaga zainstalowanego SUMO
            print(f"[Junctio] Sterowanie wymaga pakietu „{missing}” (SUMO) - używam atrapy.")
            return NullControl()
        raise                                                                  # inny brak = prawdziwy błąd w adapterze
    adapter = getattr(module, class_name, None)
    if adapter is None:
        raise AttributeError(f"Moduł „{module_name}” nie zawiera klasy „{class_name}” (CONTROL_ADAPTER w wiring.py).")
    control = adapter(_model_provider(geometry))
    if not isinstance(control, ControlPort):
        raise TypeError(f"{module_name}.{class_name} musi dziedziczyć po contracts.ControlPort")
    return control


def create_backend(demo=False) -> Backend:
    if demo:  # program testowy
        from demo_backend import create_demo_backend
        return create_demo_backend()

    geometry    = NullGeometry()
    engine      = NullEngine()
    control     = _load_control(geometry)       # po podstawieniu Geometrii adapter dostaje jej model projektu
    return Backend(geometry, engine, control)