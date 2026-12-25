"""Global search bar widget with clear action and keyboard focus support."""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QWidget


class SearchBar(QWidget):
    """Search input with clear button."""

    textChanged = pyqtSignal(str)
    submitted = pyqtSignal(str)

    def __init__(self, placeholder: str = "Search applications (Ctrl+K)...", parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.input = QLineEdit()
        self.input.setPlaceholderText(placeholder)
        self.input.setClearButtonEnabled(True)
        self.input.textChanged.connect(self.textChanged.emit)
        self.input.returnPressed.connect(lambda: self.submitted.emit(self.input.text()))
        layout.addWidget(self.input, 1)

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setFixedWidth(64)
        self.clear_btn.hide()
        self.clear_btn.clicked.connect(self.clear)
        self.input.textChanged.connect(lambda txt: self.clear_btn.setVisible(bool(txt)))
        layout.addWidget(self.clear_btn)

    def text(self) -> str:
        return self.input.text()

    def setText(self, text: str) -> None:
        self.input.setText(text)

    def clear(self) -> None:
        self.input.clear()

    def focus_input(self) -> None:
        self.input.setFocus()
        self.input.selectAll()
