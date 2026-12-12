# model.py
from dataclasses import dataclass, field

@dataclass
class Wezel:
    id: str
    x: float                 # metry, oś Y w górę (jak w matematyce i w SUMO)
    y: float
    rodzaj: str = "brak"     # "brak", "swiatla", "pierwszenstwo", "stop", "stop_wszystkie"

@dataclass
class Droga:
    id: str
    od: str                  # id węzła początkowego
    do: str                  # id węzła końcowego
    ksztalt: list = field(default_factory=list)  # punkty pośrednie krzywej [(x, y), ...]
    pasy_tam: int = 1        # pasy w kierunku od → do
    pasy_powrot: int = 1     # pasy w kierunku do → od (0 = jednokierunkowa)
    predkosc_kmh: int = 50
    glowna: bool = False     # True = droga z pierwszeństwem

@dataclass
class Projekt:
    version: int = 1
    wezly: list = field(default_factory=list)
    drogi: list = field(default_factory=list)