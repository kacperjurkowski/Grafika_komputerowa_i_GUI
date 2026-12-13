import sys
from PySide6.QtWidgets import QApplication
from adapter import GeometryPort

app = QApplication.instance() or QApplication(sys.argv)
port = GeometryPort()

# 1. Dodawanie węzłów (add_node)
w1 = port.add_node(0, 0)
w2 = port.add_node(100, 0, rodzaj="swiatla")
assert len(port.projekt.wezly) == 2

# 2. Dodawanie drogi z krzywą Béziera 3. stopnia (add_road -> Droga.ksztalt)
droga = port.add_road(w1.id, w2.id, ksztalt=[(25.0, 40.0), (75.0, -40.0)])
assert droga.ksztalt == [(25.0, 40.0), (75.0, -40.0)]

# 3. Wykrywanie obiektów pod kursorem (hit_test)
assert port.hit_test(0, 0) == {"type": "node", "id": w1.id}
assert port.hit_test(50, 0) == {"type": "road", "id": droga.id}
assert port.hit_test(500, 500) is None

# 4. Odczyt i zmiana właściwości (properties, set_property)
assert port.properties(droga.id)["predkosc_kmh"] == 50
assert port.set_property(droga.id, "predkosc_kmh", 70) is True
assert port.properties(droga.id)["predkosc_kmh"] == 70

# 5. Przesuwanie węzła (move_node)
assert port.move_node(w2.id, 120, 30) is True
assert port.properties(w2.id)["x"] == 120.0

# 6. Usuwanie elementów (delete)
assert port.delete(droga.id) is True
assert len(port.projekt.drogi) == 0
assert port.delete(w1.id) is True
assert len(port.projekt.wezly) == 1

print("OK: Wszystkie funkcje GeometryPort i Droga.ksztalt działają poprawnie!")