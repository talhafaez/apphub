"""Custom ON/OFF pill toggle switch widget."""

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QCheckBox


class ToggleSwitch(QCheckBox):
    """Modern ON/OFF pill toggle switch preserving full QCheckBox API."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(56, 26)

    def sizeHint(self) -> QSize:
        return QSize(56, 26)

    def hitButton(self, pos) -> bool:
        return self.contentsRect().contains(pos)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        radius = rect.height() / 2.0
        checked = self.isChecked()

        # Track
        if not self.isEnabled():
            track_color = QColor("#1E222B")
            border_color = QColor("#2A303D")
        elif checked:
            track_color = QColor("#6C8CFF")
            border_color = QColor("#6C8CFF")
        else:
            track_color = QColor("#262B36")
            border_color = QColor("#3A4254")

        painter.setPen(border_color)
        painter.setBrush(track_color)
        painter.drawRoundedRect(rect, radius, radius)

        # ON / OFF text inside track
        font = QFont(self.font())
        font.setPointSize(7)
        font.setBold(True)
        painter.setFont(font)
        if checked:
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(QRectF(6, 0, self.width() - 28, self.height()), Qt.AlignmentFlag.AlignCenter, "ON")
        else:
            painter.setPen(QColor("#A0A6B5"))
            painter.drawText(QRectF(22, 0, self.width() - 28, self.height()), Qt.AlignmentFlag.AlignCenter, "OFF")

        # Sliding circular knob
        knob_d = rect.height() - 6.0
        knob_y = rect.y() + 3.0
        knob_x = (rect.right() - knob_d - 3.0) if checked else (rect.x() + 3.0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#F5F6FA") if self.isEnabled() else QColor("#5C6273"))
        painter.drawEllipse(QRectF(knob_x, knob_y, knob_d, knob_d))
