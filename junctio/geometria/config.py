import math
from typing import Dict
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor


# ==============================================================================
# 1. KONFIGURACJA I STYLE
# ==============================================================================

class Config:
    """Fizyczne parametry konfiguracyjne aplikacji."""
    SNAP_RADIUS_METERS: float = 15.0
    HIT_NODE_RADIUS: float = 10.0
    MIN_DRAG_DISTANCE: float = 2.0
    MIN_CURVE_DEVIATION: float = 5.0
    LANE_WIDTH_PX: float = 8.0
    NODE_RADIUS: float = 6.0
    HANDLE_RADIUS: float = 4.5


class Style:
    """Definicje kolorów i stylów graficznych interfejsu."""
    ROAD_BASE = QColor("#2E3138")
    ROAD_EDGE = QColor("#525864")
    ROAD_DIVIDER = QColor("#FFFFFF")

    NODE_MARKER = QColor("#FF2E8A")
    NODE_BORDER = QColor("#FFFFFF")
    NODE_TYPE_COLORS: Dict[str, QColor] = {
        "brak": QColor("#FF2E8A"),
        "swiatla": QColor("#00E676"),
        "pierwszenstwo": QColor("#FFD000"),
        "stop": QColor("#FF3D00"),
        "stop_wszystkie": QColor("#D50000"),
    }

    PREVIEW_LINE = QColor("#00C2FF")
    PREVIEW_HANDLE = QColor("#FFD000")

    SNAP_FILL = QColor(0, 255, 102, 30)
    SNAP_BORDER = QColor("#00FF66")

    BG_WINDOW = "#1E1E24"
    BG_SCENE = QColor("#1A1A1E")
    GRID_LINE = QColor("#2B2E33")
    AXIS_LINE = QColor("#3F444E")


class ZLayer:
    """Wartości z-index ustalające kolejność renderowania elementów."""
    ROAD_EDGE: int = 1
    ROAD_BASE: int = 2
    ROAD_DIVIDER: int = 3
    NODE: int = 100


# ==============================================================================
# 2. METODY POMOCNICZE
# ==============================================================================

class GeometryUtils:
    """Statyczne metody do obliczeń geometrycznych i przestrzennych."""

    @staticmethod
    def distance(p1: QPointF, p2: QPointF) -> float:
        """Oblicza odległość euklidesową między dwoma punktami."""
        return math.hypot(p2.x() - p1.x(), p2.y() - p1.y())

    @staticmethod
    def point_to_line_distance(point: QPointF, line_start: QPointF, line_end: QPointF) -> float:
        """Oblicza najkrótszą odległość punktu od prostej wyznaczonej przez dwa inne punkty."""
        line_length = GeometryUtils.distance(line_start, line_end)
        if line_length == 0:
            return GeometryUtils.distance(point, line_start)

        numerator = abs(
            (line_end.y() - line_start.y()) * point.x()
            - (line_end.x() - line_start.x()) * point.y()
            + line_end.x() * line_start.y()
            - line_end.y() * line_start.x()
        )
        return numerator / line_length