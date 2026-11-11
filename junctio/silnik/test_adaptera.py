"""
Test adaptera bez GUI. 
Najpierw wygeneruj sieć:  py junctio/silnik/przyklad/skrzyzowanie_4_wloty/generuj_siec.py
Uruchom:  python junctio/silnik/test_adaptera.py
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))   # tu leży contracts.py
sys.path.insert(0, str(ROOT.parent))                    # żeby działało `import silnik`

from silnik.sumo_engine import SumoEngine  # noqa: E402

CFG = ROOT / "przyklad" / "skrzyzowanie_4_wloty" / "skrzyzowanie_4_wloty.sumocfg"


def symuluj(engine, sekundy):
    """Udaje timer GUI: co ~33 ms woła advance() z rzeczywistym dt."""
    start = last = time.perf_counter()
    while time.perf_counter() - start < sekundy:
        time.sleep(0.033)
        teraz = time.perf_counter()
        engine.advance(min(teraz - last, 0.25))
        last = teraz


e = SumoEngine(CFG)
try:
    problemy = e.check_ready()
    assert not problemy, problemy
    print("check_ready OK")

    e.start()
    assert e.status().running
    symuluj(e, 8)
    s = e.status()
    print("po 8 s:", s)
    assert 7.0 <= s.time_s <= 9.0, "czas symulacji powinien iść jak czas rzeczywisty"

    auta = e.vehicles()
    print(len(auta), "pojazdów, pierwszy:", auta[0] if auta else None)
    assert auta, "po 8 s powinny jeździć jakieś pojazdy"
    print(e.statistics().summary)

    e.pause()
    t = e.status().time_s
    symuluj(e, 1)
    assert e.status().time_s == t, "w pauzie czas stoi"
    print("pauza OK")

    e.set_speed(5.0)
    e.start()
    symuluj(e, 2)
    assert e.status().time_s - t >= 7.0, "przy 5x w 2 s powinno minąć ok. 10 s"
    print("przyspieszenie OK:", e.status())

    e.reset()
    assert e.status().time_s == 0 and not e.status().running
    print("reset OK")

    e.step()
    assert abs(e.status().time_s - 0.1) < 1e-6
    print("step OK")

    print("\nWSZYSTKO DZIAŁA")
finally:
    e.close()