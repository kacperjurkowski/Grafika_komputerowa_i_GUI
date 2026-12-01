import sys
import math
from enum import Enum, auto
from typing import Optional, Tuple

from PySide6.QtWidgets import QApplication, QMainWindow, QGraphicsScene, QGraphicsView
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QPen, QBrush, QPainterPath

try:
    from model import Wezel, Projekt
    from config import Config, Style, GeometryUtils
    from adapter import GeometryPort
except ImportError:
    from .model import Wezel, Projekt
    from .config import Config, Style, GeometryUtils
    from .adapter import GeometryPort


# ==============================================================================
# 1. WIDOK I KONTROLER
# ==============================================================================

class DrawingState(Enum):
    """Fazy maszyny stanów określające aktualny tryb pracy edytora."""
    IDLE = auto()
    DRAGGING_TARGET = auto()
    ADJUSTING_CURVE_1 = auto()
    ADJUSTING_CURVE_2 = auto()
    MOVING_NODE = auto()


class RoadEditorView(QGraphicsView):
    """Główny widok graficzny obsługujący interakcję użytkownika za pośrednictwem GeometryPort."""

    def __init__(self, adapter: GeometryPort, parent: Optional[QMainWindow] = None) -> None:
        """Inicjalizuje widok edytora powiązany z adapterem geometrii."""
        super().__init__(adapter.scene, parent)
        self.adapter = adapter

        self.setRenderHint(self.renderHints().Antialiasing)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)

        self._state: DrawingState = DrawingState.IDLE
        self._start_node: Optional[Wezel] = None
        self._end_node: Optional[Wezel] = None
        self._temp_start_pos: Optional[Tuple[float, float]] = None
        self._moving_node_id: Optional[str] = None
        self._press_pos: Optional[Tuple[float, float]] = None

        self._ctrl_point_1: Optional[Tuple[float, float]] = None
        self._ctrl_point_1_scene: Optional[QPointF] = None

        self._preview_path_item = None
        self._preview_handle_item = None
        self._preview_c1_item = None
        self._snap_highlight_item = None

    def keyPressEvent(self, event) -> None:
        """Obsługuje skróty klawiszowe (Esc anuluje akcję, Delete usuwa wskazany obiekt)."""
        if event.key() == Qt.Key_Escape:
            self._cancel_drawing()
        elif event.key() == Qt.Key_Delete and self._state == DrawingState.IDLE:
            cursor_scene = self.mapToScene(self.mapFromGlobal(self.cursor().pos()))
            wx, wy = self.adapter.screen_to_world(cursor_scene)
            hit = self.adapter.hit_test(wx, wy)
            if hit:
                self.adapter.delete(hit["id"])

        super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:
        """Kieruje obsługę wciśnięcia przycisku myszy na podstawie bieżącego stanu."""
        if event.button() == Qt.RightButton:
            self._cancel_drawing()
            return super().mousePressEvent(event)

        if event.button() != Qt.LeftButton:
            return super().mousePressEvent(event)

        scene_pos = self.mapToScene(event.pos())
        wx, wy = self.adapter.screen_to_world(scene_pos)

        if self._state == DrawingState.IDLE and (event.modifiers() & Qt.ControlModifier):
            hit = self.adapter.hit_test(wx, wy)
            if hit and hit["type"] == "node":
                self._moving_node_id = hit["id"]
                self._state = DrawingState.MOVING_NODE
                return super().mousePressEvent(event)

        if self._state == DrawingState.IDLE:
            self._handle_press_idle(wx, wy)
        elif self._state == DrawingState.ADJUSTING_CURVE_1:
            self._handle_press_curve_1(scene_pos, wx, wy)
        elif self._state == DrawingState.ADJUSTING_CURVE_2:
            self._handle_press_curve_2(scene_pos, wx, wy)

        super().mousePressEvent(event)

    def _handle_press_idle(self, wx: float, wy: float) -> None:
        """Inicjalizuje proces rysowania nowej drogi po kliknięciu obszaru roboczego (Faza 1)."""
        existing_node = self.adapter.find_node_near(wx, wy)
        if existing_node:
            self._start_node = existing_node
            self._temp_start_pos = None
        else:
            self._start_node = None
            self._temp_start_pos = (round(wx, 2), round(wy, 2))

        self._state = DrawingState.DRAGGING_TARGET
        self._press_pos = (wx, wy)

        self._preview_path_item = self.scene().addPath(
            QPainterPath(), QPen(Style.PREVIEW_LINE, 2, Qt.DashLine)
        )
        self._preview_handle_item = self.scene().addPath(
            QPainterPath(), QPen(Style.PREVIEW_HANDLE, 1.5, Qt.DotLine)
        )

    def _handle_press_curve_1(self, scene_pos: QPointF, wx: float, wy: float) -> None:
        """Zatwierdza pierwszy punkt kontrolny krzywej Béziera 3. stopnia (Faza 3)."""
        self._ctrl_point_1 = (round(wx, 2), round(wy, 2))
        self._ctrl_point_1_scene = scene_pos

        r = Config.HANDLE_RADIUS
        self._preview_c1_item = self.scene().addEllipse(
            scene_pos.x() - r,
            scene_pos.y() - r,
            r * 2,
            r * 2,
            QPen(Style.PREVIEW_HANDLE, 1.5),
            QBrush(Style.PREVIEW_HANDLE),
        )
        self._state = DrawingState.ADJUSTING_CURVE_2

    def _handle_press_curve_2(self, scene_pos: QPointF, wx: float, wy: float) -> None:
        """Zatwierdza drugi punkt kontrolny i zapisuje drogę w Droga.ksztalt (Faza 4)."""
        p0 = self.adapter.world_to_screen(self._start_node.x, self._start_node.y)
        p3 = self.adapter.world_to_screen(self._end_node.x, self._end_node.y)

        d1 = GeometryUtils.point_to_line_distance(self._ctrl_point_1_scene, p0, p3)
        d2 = GeometryUtils.point_to_line_distance(scene_pos, p0, p3)

        if d1 <= Config.MIN_CURVE_DEVIATION and d2 <= Config.MIN_CURVE_DEVIATION:
            ksztalt = []
        else:
            ksztalt = [self._ctrl_point_1, (round(wx, 2), round(wy, 2))]

        self.adapter.add_road(
            od=self._start_node.id,
            do=self._end_node.id,
            ksztalt=ksztalt,
        )
        self._cancel_drawing()

    def mouseMoveEvent(self, event) -> None:
        """Obsługuje przesuwanie wskaźnika myszy z uwzględnieniem aktualnego stanu."""
        scene_pos = self.mapToScene(event.pos())
        wx, wy = self.adapter.screen_to_world(scene_pos)

        if self._state == DrawingState.MOVING_NODE and self._moving_node_id:
            self.adapter.move_node(self._moving_node_id, wx, wy)
        elif self._state == DrawingState.DRAGGING_TARGET and self._preview_path_item:
            self._handle_move_dragging(scene_pos, wx, wy)
        elif self._state == DrawingState.ADJUSTING_CURVE_1 and self._preview_path_item:
            self._handle_move_curve_1(scene_pos)
        elif self._state == DrawingState.ADJUSTING_CURVE_2 and self._preview_path_item:
            self._handle_move_curve_2(scene_pos)

        super().mouseMoveEvent(event)

    def _get_start_screen_point(self) -> QPointF:
        """Zwraca pozycję startową rysowanej drogi we współrzędnych sceny."""
        if self._start_node is not None:
            return self.adapter.world_to_screen(self._start_node.x, self._start_node.y)
        return self.adapter.world_to_screen(*self._temp_start_pos)

    def _handle_move_dragging(self, scene_pos: QPointF, wx: float, wy: float) -> None:
        """Aktualizuje podgląd odcinka podczas wyznaczania punktu docelowego (Faza 2)."""
        start_pt = self._get_start_screen_point()
        target_node = self.adapter.find_node_near(wx, wy)

        if target_node and target_node != self._start_node:
            end_pt = self.adapter.world_to_screen(target_node.x, target_node.y)
            self._show_snap_highlight(end_pt)
        else:
            end_pt = scene_pos
            self._hide_snap_highlight()

        path = QPainterPath(start_pt)
        path.lineTo(end_pt)
        self._preview_path_item.setPath(path)
        self._preview_handle_item.setPath(QPainterPath())

    def _handle_move_curve_1(self, scene_pos: QPointF) -> None:
        """Aktualizuje podgląd krzywej Béziera 3. stopnia podczas ustawiania pierwszego uchwytu."""
        self._hide_snap_highlight()

        p0 = self.adapter.world_to_screen(self._start_node.x, self._start_node.y)
        p3 = self.adapter.world_to_screen(self._end_node.x, self._end_node.y)

        path = QPainterPath(p0)
        path.cubicTo(scene_pos, scene_pos, p3)
        self._preview_path_item.setPath(path)

        handle_path = QPainterPath(p0)
        handle_path.lineTo(scene_pos)
        handle_path.lineTo(p3)
        self._preview_handle_item.setPath(handle_path)

    def _handle_move_curve_2(self, scene_pos: QPointF) -> None:
        """Aktualizuje podgląd krzywej Béziera 3. stopnia podczas ustawiania drugiego uchwytu."""
        p0 = self.adapter.world_to_screen(self._start_node.x, self._start_node.y)
        p3 = self.adapter.world_to_screen(self._end_node.x, self._end_node.y)
        c1 = self._ctrl_point_1_scene

        path = QPainterPath(p0)
        path.cubicTo(c1, scene_pos, p3)
        self._preview_path_item.setPath(path)

        handle_path = QPainterPath(p0)
        handle_path.lineTo(c1)
        handle_path.lineTo(scene_pos)
        handle_path.lineTo(p3)
        self._preview_handle_item.setPath(handle_path)

    def mouseReleaseEvent(self, event) -> None:
        """Obsługuje zwolnienie lewego przycisku myszy w stanie przyciągania lub przesuwania węzła."""
        if event.button() == Qt.LeftButton:
            if self._state == DrawingState.MOVING_NODE:
                self._moving_node_id = None
                self._state = DrawingState.IDLE
            elif self._state == DrawingState.DRAGGING_TARGET:
                scene_pos = self.mapToScene(event.pos())
                wx, wy = self.adapter.screen_to_world(scene_pos)
                self._handle_release_dragging(wx, wy)

        super().mouseReleaseEvent(event)

    def _handle_release_dragging(self, wx: float, wy: float) -> None:
        """Zatwierdza węzły skrajne drogi i przechodzi w tryb wyginania krzywej 3. stopnia."""
        drag_distance = math.hypot(wx - self._press_pos[0], wy - self._press_pos[1])

        if drag_distance < Config.MIN_DRAG_DISTANCE:
            if self._start_node is None and self._temp_start_pos is not None:
                self.adapter.add_node(*self._temp_start_pos)
            self._cancel_drawing()
            return

        if self._start_node is None and self._temp_start_pos is not None:
            self._start_node = self.adapter.add_node(*self._temp_start_pos)

        existing_node = self.adapter.find_node_near(wx, wy)
        if existing_node and existing_node.id != self._start_node.id:
            self._end_node = existing_node
        else:
            self._end_node = self.adapter.add_node(wx, wy)

        self._hide_snap_highlight()
        self._state = DrawingState.ADJUSTING_CURVE_1

    def _cancel_drawing(self) -> None:
        """Przerywa bieżącą akcję, czyści pomocnicze elementy interfejsu i resetuje maszynę stanów."""
        if self._preview_path_item:
            self.scene().removeItem(self._preview_path_item)
            self._preview_path_item = None
        if self._preview_handle_item:
            self.scene().removeItem(self._preview_handle_item)
            self._preview_handle_item = None
        if self._preview_c1_item:
            self.scene().removeItem(self._preview_c1_item)
            self._preview_c1_item = None

        self._hide_snap_highlight()

        self._state = DrawingState.IDLE
        self._start_node = None
        self._end_node = None
        self._temp_start_pos = None
        self._moving_node_id = None
        self._press_pos = None
        self._ctrl_point_1 = None
        self._ctrl_point_1_scene = None

        self.adapter.redraw()

    def _show_snap_highlight(self, pt: QPointF) -> None:
        """Wyświetla lub aktualizuje graficzne wyróżnienie magnetycznego przyciągania do węzła."""
        r = Config.SNAP_RADIUS_METERS
        if not self._snap_highlight_item:
            self._snap_highlight_item = self.scene().addEllipse(
                pt.x() - r,
                pt.y() - r,
                r * 2,
                r * 2,
                QPen(Style.SNAP_BORDER, 1.5, Qt.DashLine),
                QBrush(Style.SNAP_FILL),
            )
        else:
            self._snap_highlight_item.setRect(pt.x() - r, pt.y() - r, r * 2, r * 2)

    def _hide_snap_highlight(self) -> None:
        """Ukrywa obramowanie wokół aktywnego magnetycznie węzła."""
        if self._snap_highlight_item:
            self.scene().removeItem(self._snap_highlight_item)
            self._snap_highlight_item = None


# ==============================================================================
# 2. ENTRY POINT APLIKACJI
# ==============================================================================

class MainWindow(QMainWindow):
    """Główne okno aplikacji integrujące model projektu, adapter GeometryPort i widok."""

    def __init__(self) -> None:
        """Inicjalizuje główne okno, scenę oraz adapter geometrii."""
        super().__init__()
        self.setWindowTitle("Intersection Simulator - Professional Road Editor")
        self.resize(1100, 750)

        self.projekt = Projekt()

        self.scene = QGraphicsScene(self)
        self.scene.setSceneRect(-1000, -1000, 2000, 2000)

        self.geometry_port = GeometryPort(self.projekt, self.scene)
        self.editor_view = RoadEditorView(self.geometry_port, self)
        self.setCentralWidget(self.editor_view)

        self._initialize_grid()

    def _initialize_grid(self) -> None:
        """Rysuje siatkę odniesienia i główne osie układu współrzędnych."""
        grid_pen = QPen(Style.GRID_LINE, 0.5, Qt.DotLine)
        for i in range(-1000, 1001, 50):
            self.scene.addLine(i, -1000, i, 1000, grid_pen)
            self.scene.addLine(-1000, i, 1000, i, grid_pen)

        axis_pen = QPen(Style.AXIS_LINE, 1.5)
        self.scene.addLine(-1000, 0, 1000, 0, axis_pen)
        self.scene.addLine(0, -1000, 0, 1000, axis_pen)


if __name__ == "__main__":
    app = QApplication(sys.argv)

    window = MainWindow()
    window.setStyleSheet(f"QMainWindow {{ background-color: {Style.BG_WINDOW}; }}")
    window.scene.setBackgroundBrush(QBrush(Style.BG_SCENE))

    window.show()
    sys.exit(app.exec())