import math

from PyQt5.QtCore import QPoint, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygon
from PyQt5.QtWidgets import QWidget

from utils.log import log
from utils.stealth import set_stealth_mode


class CatChessOverlay(QWidget):
    side_toggled_signal = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.draw_data = []
        self.is_flipped = False
        self.arrows_visible = True

        self._setup_geometry()
        self.show()

        hwnd = int(self.winId())
        if set_stealth_mode(hwnd):
            log("[*] Stealth mode: ON")
        else:
            log("[!] Stealth mode failed. Try running as Administrator.")

    def _setup_geometry(self):
        from PyQt5.QtWidgets import QApplication

        screen = QApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())

    def toggle_side(self):
        self.is_flipped = not self.is_flipped
        self.side_toggled_signal.emit(self.is_flipped)

    def toggle_arrows(self):
        self.arrows_visible = not self.arrows_visible
        self.update()

    def _arrow_parts(self, start, end, thickness):
        dx = end.x() - start.x()
        dy = end.y() - start.y()
        length = math.hypot(dx, dy)
        if length == 0:
            return None, None

        ux, uy = dx / length, dy / length
        px, py = -uy, ux
        head_len = max(14, thickness * 3)
        head_half = head_len * 0.45

        body_end = QPoint(
            int(end.x() - ux * head_len),
            int(end.y() - uy * head_len),
        )
        wing1 = QPoint(
            int(end.x() - ux * head_len + px * head_half),
            int(end.y() - uy * head_len + py * head_half),
        )
        wing2 = QPoint(
            int(end.x() - ux * head_len - px * head_half),
            int(end.y() - uy * head_len - py * head_half),
        )
        return body_end, QPolygon([end, wing1, wing2])

    def _draw_one_arrow(self, painter, start, end, color, thickness, dashed=False):
        body_end, arrowhead = self._arrow_parts(start, end, thickness)
        if body_end is None:
            return

        pen = QPen(color, thickness, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        if dashed:
            pen.setStyle(Qt.DashLine)
            pen.setDashPattern([5, 4])
        painter.setPen(pen)
        painter.drawLine(start, body_end)

        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawPolygon(arrowhead)

    def update_draw_data(self, data):
        self.draw_data = data
        self.update()

    def paintEvent(self, event):
        if not self.arrows_visible:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        for item in self.draw_data:
            start = item.get("start")
            end = item.get("end")
            if not isinstance(start, QPoint) or not isinstance(end, QPoint):
                continue
            self._draw_one_arrow(
                painter,
                start,
                end,
                QColor(item.get("color", "#ffffff")),
                item.get("thickness", 6),
                dashed=item.get("dashed", False),
            )
