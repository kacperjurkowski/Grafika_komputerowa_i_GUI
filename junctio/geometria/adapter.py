import uuid
import math
from dataclasses import asdict
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtWidgets import QGraphicsScene, QGraphicsItem
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QPen, QBrush, QPainterPath, QPainterPathStroker

try:
    from model import Wezel, Droga, Projekt
    from config import Config, Style, ZLayer
except ImportError:
    from .model import Wezel, Droga, Projekt
    from .config import Config, Style, ZLayer


# ==============================================================================
# ADAPTER GEOMETRII (GEOMETRY PORT)
# ==============================================================================

class GeometryPort:
    """Adapter odbierający polecenia od GUI i wykonujący operacje na modelu geometrii."""

    _NODE_FIELDS = {"x", "y", "rodzaj"}
    _ROAD_FIELDS = {"od", "do", "ksztalt", "pasy_tam", "pasy_powrot", "predkosc_kmh", "glowna"}

    def __init__(
        self,
        projekt: Optional[Projekt] = None,
        scene: Optional[QGraphicsScene] = None,
    ) -> None:
        """Inicjalizuje adapter powiązany z modelem projektu oraz sceną Qt."""
        self.projekt: Projekt = projekt if projekt is not None else Projekt()
        self._scene: QGraphicsScene = scene if scene is not None else QGraphicsScene()
        self._rendered_items: List[QGraphicsItem] = []
        self.redraw()

    @property
    def scene(self) -> QGraphicsScene:
        """Zwraca scenę graficzną zarządzaną przez adapter."""
        return self._scene

    def world_to_screen(self, x: float, y: float) -> QPointF:
        """Konwertuje współrzędne świata (metry, oś Y w górę) na układ sceny Qt."""
        return QPointF(x, -y)

    def screen_to_world(self, screen_pos: QPointF) -> Tuple[float, float]:
        """Konwertuje współrzędne ekranowe sceny Qt na układ kartezjański świata."""
        return screen_pos.x(), -screen_pos.y()

    def get_node(self, node_id: str) -> Optional[Wezel]:
        """Wyszukuje węzeł po identyfikatorze."""
        for wezel in self.projekt.wezly:
            if wezel.id == node_id:
                return wezel
        return None

    def get_road(self, road_id: str) -> Optional[Droga]:
        """Wyszukuje drogę po identyfikatorze."""
        for droga in self.projekt.drogi:
            if droga.id == road_id:
                return droga
        return None

    def find_node_near(self, world_x: float, world_y: float, radius: float = Config.SNAP_RADIUS_METERS) -> Optional[Wezel]:
        """Zwraca najbliższy węzeł znajdujący się w zadanym promieniu przyciągania."""
        closest_node: Optional[Wezel] = None
        min_distance: float = radius

        for wezel in self.projekt.wezly:
            dist = math.hypot(wezel.x - world_x, wezel.y - world_y)
            if dist <= min_distance:
                min_distance = dist
                closest_node = wezel

        return closest_node

    def hit_test(self, x: float, y: float) -> Optional[Dict[str, str]]:
        """Sprawdza trafienie w węzeł lub drogę pod współrzędnymi świata (x, y)."""
        for wezel in reversed(self.projekt.wezly):
            if math.hypot(wezel.x - x, wezel.y - y) <= Config.HIT_NODE_RADIUS:
                return {"type": "node", "id": wezel.id}

        screen_pt = self.world_to_screen(x, y)
        stroker = QPainterPathStroker()
        stroker.setCapStyle(Qt.RoundCap)
        stroker.setJoinStyle(Qt.RoundJoin)

        for droga in reversed(self.projekt.drogi):
            n1 = self.get_node(droga.od)
            n2 = self.get_node(droga.do)
            if not n1 or not n2:
                continue

            path = self._build_road_path(droga, n1, n2)
            total_lanes = max(1, droga.pasy_tam + droga.pasy_powrot)
            width_px = total_lanes * Config.LANE_WIDTH_PX
            stroker.setWidth(max(width_px + 4.0, 12.0))

            if stroker.createStroke(path).contains(screen_pt):
                return {"type": "road", "id": droga.id}

        return None

    def add_node(self, x: float, y: float, rodzaj: str = "brak") -> Wezel:
        """Tworzy nowy węzeł w modelu projektu i aktualizuje scenę."""
        wezel = Wezel(
            id=f"w_{uuid.uuid4().hex[:8]}",
            x=round(float(x), 2),
            y=round(float(y), 2),
            rodzaj=rodzaj,
        )
        self.projekt.wezly.append(wezel)
        self.redraw()
        return wezel

    def move_node(self, node_id: str, x: float, y: float) -> bool:
        """Przesuwa istniejący węzeł na nowe współrzędne i odświeża geometrię dróg."""
        wezel = self.get_node(node_id)
        if not wezel:
            return False

        wezel.x = round(float(x), 2)
        wezel.y = round(float(y), 2)
        self.redraw()
        return True

    def add_road(
        self,
        od: str,
        do: str,
        ksztalt: Optional[List[Tuple[float, float]]] = None,
        pasy_tam: int = 1,
        pasy_powrot: int = 1,
        predkosc_kmh: int = 50,
        glowna: bool = False,
    ) -> Droga:
        """Dodaje nowy odcinek drogi z punktami krzywej Béziera 3. stopnia i odświeża scenę."""
        if not self.get_node(od) or not self.get_node(do):
            raise ValueError(f"Nieprawidłowe identyfikatory węzłów: od={od!r}, do={do!r}")

        normalized_shape: List[Tuple[float, float]] = [
            (round(float(px), 2), round(float(py), 2)) for px, py in (ksztalt or [])
        ]

        droga = Droga(
            id=f"r_{uuid.uuid4().hex[:8]}",
            od=od,
            do=do,
            ksztalt=normalized_shape,
            pasy_tam=int(pasy_tam),
            pasy_powrot=int(pasy_powrot),
            predkosc_kmh=int(predkosc_kmh),
            glowna=bool(glowna),
        )
        self.projekt.drogi.append(droga)
        self.redraw()
        return droga

    def delete(self, element_id: str) -> bool:
        """Usuwa drogę lub węzeł (wraz z podpiętymi drogami) o podanym identyfikatorze."""
        droga = self.get_road(element_id)
        if droga:
            self.projekt.drogi.remove(droga)
            self.redraw()
            return True

        wezel = self.get_node(element_id)
        if wezel:
            self.projekt.wezly.remove(wezel)
            self.projekt.drogi = [
                d for d in self.projekt.drogi if d.od != element_id and d.do != element_id
            ]
            self.redraw()
            return True

        return False

    def properties(self, element_id: str) -> Optional[Dict[str, Any]]:
        """Zwraca słownik właściwości węzła lub drogi o wskazanym identyfikatorze."""
        wezel = self.get_node(element_id)
        if wezel:
            return asdict(wezel)

        droga = self.get_road(element_id)
        if droga:
            return asdict(droga)

        return None

    def set_property(self, element_id: str, key: str, value: Any) -> bool:
        """Modyfikuje pojedynczą właściwość węzła lub drogi i przerysowuje scenę."""
        wezel = self.get_node(element_id)
        if wezel:
            if key not in self._NODE_FIELDS:
                return False
            if key in {"x", "y"}:
                value = round(float(value), 2)
            setattr(wezel, key, value)
            self.redraw()
            return True

        droga = self.get_road(element_id)
        if droga:
            if key not in self._ROAD_FIELDS:
                return False
            if key == "ksztalt":
                value = [(round(float(px), 2), round(float(py), 2)) for px, py in value]
            elif key in {"pasy_tam", "pasy_powrot", "predkosc_kmh"}:
                value = int(value)
            elif key == "glowna":
                value = bool(value)
            setattr(droga, key, value)
            self.redraw()
            return True

        return False

    def redraw(self) -> None:
        """Odświeża scenę poprzez usunięcie wyrenderowanych elementów i ponowne narysowanie projektu."""
        for item in self._rendered_items:
            if item.scene() == self._scene:
                self._scene.removeItem(item)
        self._rendered_items.clear()

        for droga in self.projekt.drogi:
            n1 = self.get_node(droga.od)
            n2 = self.get_node(droga.do)
            if n1 and n2:
                self._draw_road(droga, n1, n2)

        self._update_node_visibility()

    def _build_road_path(self, droga: Droga, source: Wezel, target: Wezel) -> QPainterPath:
        """Buduje ścieżkę QPainterPath dla odcinka prostego lub krzywej Béziera 3. stopnia."""
        p0 = self.world_to_screen(source.x, source.y)
        p3 = self.world_to_screen(target.x, target.y)
        path = QPainterPath(p0)

        if len(droga.ksztalt) >= 2:
            c1 = self.world_to_screen(droga.ksztalt[0][0], droga.ksztalt[0][1])
            c2 = self.world_to_screen(droga.ksztalt[1][0], droga.ksztalt[1][1])
            path.cubicTo(c1, c2, p3)
        elif len(droga.ksztalt) == 1:
            c1 = self.world_to_screen(droga.ksztalt[0][0], droga.ksztalt[0][1])
            path.quadTo(c1, p3)
        else:
            path.lineTo(p3)

        return path

    def _draw_road(self, droga: Droga, source: Wezel, target: Wezel) -> None:
        """Buduje wielowarstwową reprezentację graficzną jezdni na scenie."""
        path = self._build_road_path(droga, source, target)
        total_lanes = max(1, droga.pasy_tam + droga.pasy_powrot)
        width_px = total_lanes * Config.LANE_WIDTH_PX

        edge_pen = QPen(Style.ROAD_EDGE, width_px + 4.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        edge_item = self._scene.addPath(path, edge_pen)
        edge_item.setZValue(ZLayer.ROAD_EDGE)
        self._rendered_items.append(edge_item)

        base_pen = QPen(Style.ROAD_BASE, width_px, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        base_item = self._scene.addPath(path, base_pen)
        base_item.setZValue(ZLayer.ROAD_BASE)
        self._rendered_items.append(base_item)

        divider_pen = QPen(Style.ROAD_DIVIDER, 1.5, Qt.DashLine, Qt.FlatCap, Qt.RoundJoin)
        divider_item = self._scene.addPath(path, divider_pen)
        divider_item.setZValue(ZLayer.ROAD_DIVIDER)
        self._rendered_items.append(divider_item)

    def _update_node_visibility(self) -> None:
        """Zarządza widocznością węzłów na scenie."""
        connections: Dict[str, int] = {wezel.id: 0 for wezel in self.projekt.wezly}
        for droga in self.projekt.drogi:
            if droga.od in connections:
                connections[droga.od] += 1
            if droga.do in connections:
                connections[droga.do] += 1

        for wezel in self.projekt.wezly:
            if connections.get(wezel.id, 0) != 2 or wezel.rodzaj != "brak":
                self._draw_node_marker(wezel)

    def _draw_node_marker(self, wezel: Wezel) -> None:
        """Rysuje graficzną reprezentację (znacznik) węzła."""
        pt = self.world_to_screen(wezel.x, wezel.y)
        r = Config.NODE_RADIUS
        fill_color = Style.NODE_TYPE_COLORS.get(wezel.rodzaj, Style.NODE_MARKER)
        marker = self._scene.addEllipse(
            pt.x() - r,
            pt.y() - r,
            r * 2,
            r * 2,
            QPen(Style.NODE_BORDER, 1.5),
            QBrush(fill_color),
        )
        marker.setZValue(ZLayer.NODE)
        self._rendered_items.append(marker)