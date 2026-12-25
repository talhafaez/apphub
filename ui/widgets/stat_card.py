"""Dashboard statistics card widget."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout


class StatCard(QFrame):
    """Clickable dashboard metric card with clean minimal styling."""

    clicked = pyqtSignal()

    def __init__(
        self,
        title: str,
        value: str = "0",
        subtitle: str = "",
        accent: str = "#6C8CFF",
        icon: QIcon | None = None,
    ) -> None:
        super().__init__()
        self.setObjectName("StatCard")
        self.setMinimumHeight(112)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.setStyleSheet(
            "QFrame#StatCard { background-color: #20242D; border: 1px solid #2A303D; border-radius: 12px; }"
            "QFrame#StatCard:hover { background-color: #242934; border-color: #6C8CFF; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #A0A6B5; background: transparent;")
        top_row.addWidget(self.title_label, 1)

        if icon is not None:
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(30, 30)
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_lbl.setStyleSheet(
                "background-color: rgba(108, 140, 255, 0.10); border-radius: 8px;"
            )
            icon_lbl.setPixmap(icon.pixmap(16, 16))
            top_row.addWidget(icon_lbl)
        layout.addLayout(top_row)

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet("font-size: 28px; font-weight: 700; color: #F5F6FA; background: transparent;")
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setStyleSheet(f"font-size: 11px; font-weight: 500; color: {accent}; background: transparent;")

        layout.addWidget(self.value_label)
        if subtitle:
            layout.addWidget(self.subtitle_label)
        else:
            self.subtitle_label.hide()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def set_value(self, value: str, subtitle: str | None = None) -> None:
        self.value_label.setText(value)
        if subtitle is not None:
            self.subtitle_label.setText(subtitle)
            self.subtitle_label.setVisible(bool(subtitle))
