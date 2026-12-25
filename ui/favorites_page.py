"""Favorites page displaying pinned applications in Grid or List view."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.desktop_entry import DesktopApp
from ui.widgets.app_card import AppCard


class FavoritesPage(QWidget):
    """Displays favorite applications using the same Grid/List cards as All Applications."""

    launch_requested = pyqtSignal(object)
    details_requested = pyqtSignal(object)
    favorite_toggled = pyqtSignal(object, bool)
    uninstall_requested = pyqtSignal(object, bool)
    open_location_requested = pyqtSignal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._apps: list[DesktopApp] = []
        self._view_mode = "grid"
        self._icon_size = 48
        self._show_descriptions = True
        self._show_category_badge = True
        self._last_cols = 4

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("Favorite Applications")
        title.setObjectName("SectionTitle")
        header.addWidget(title)
        header.addStretch()

        self.count_label = QLabel("0 favorites")
        self.count_label.setObjectName("MutedText")
        header.addWidget(self.count_label)
        layout.addLayout(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(0, 0, 8, 8)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

    def set_favorites(
        self,
        favorite_apps: list[DesktopApp],
        view_mode: str = "grid",
        icon_size: int = 48,
        show_descriptions: bool = True,
        show_category_badge: bool = True,
    ) -> None:
        self._apps = favorite_apps
        self._view_mode = "list" if view_mode == "list" else "grid"
        self._icon_size = icon_size
        self._show_descriptions = show_descriptions
        self._show_category_badge = show_category_badge
        self._render()

    def _compute_grid_cols(self) -> int:
        return max(1, min(5, max(1, (self.width() - 60) // 235)))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._view_mode == "grid":
            new_cols = self._compute_grid_cols()
            if new_cols != self._last_cols and self._apps:
                self._last_cols = new_cols
                self._render()

    def _clear_grid(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _render(self) -> None:
        self._clear_grid()
        for col in range(6):
            self.grid.setColumnStretch(col, 0)
        for row in range(self.grid.rowCount() + 2):
            self.grid.setRowStretch(row, 0)

        self.count_label.setText(f"{len(self._apps)} favorite{'s' if len(self._apps) != 1 else ''}")

        if not self._apps:
            empty = QLabel("No favorite applications yet. Right-click any application or open Options to add it to Favorites.")
            empty.setObjectName("MutedText")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setWordWrap(True)
            self.grid.addWidget(empty, 0, 0)
            return

        if self._view_mode == "list":
            self.grid.setColumnStretch(0, 1)
            for idx, app in enumerate(self._apps):
                card = AppCard(
                    app,
                    is_favorite=True,
                    icon_size=min(self._icon_size, 36),
                    show_description=self._show_descriptions,
                    show_category_badge=self._show_category_badge,
                    list_mode=True,
                )
                self._wire_card(card)
                self.grid.addWidget(card, idx, 0)
            self.grid.setRowStretch(len(self._apps), 1)
        else:
            cols = self._compute_grid_cols()
            self._last_cols = cols
            for col in range(cols):
                self.grid.setColumnStretch(col, 1)
            for idx, app in enumerate(self._apps):
                card = AppCard(
                    app,
                    is_favorite=True,
                    icon_size=self._icon_size,
                    show_description=self._show_descriptions,
                    show_category_badge=self._show_category_badge,
                    list_mode=False,
                )
                self._wire_card(card)
                self.grid.addWidget(card, idx // cols, idx % cols)
            last_row = (len(self._apps) - 1) // cols
            self.grid.setRowStretch(last_row + 1, 1)

    def _wire_card(self, card: AppCard) -> None:
        card.launch_requested.connect(self.launch_requested.emit)
        card.details_requested.connect(self.details_requested.emit)
        card.favorite_toggled.connect(self.favorite_toggled.emit)
        card.uninstall_requested.connect(self.uninstall_requested.emit)
        card.open_location_requested.connect(self.open_location_requested.emit)
