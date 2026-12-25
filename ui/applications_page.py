"""All Applications and Categories launcher page."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.app_discovery import AppDiscovery
from core.desktop_entry import STANDARD_CATEGORIES, DesktopApp
from ui.widgets.app_card import AppCard


class ApplicationsPage(QWidget):
    """Displays discovered desktop applications with category filter and Grid/List modes."""

    launch_requested = pyqtSignal(object)
    details_requested = pyqtSignal(object)
    favorite_toggled = pyqtSignal(object, bool)
    uninstall_requested = pyqtSignal(object, bool)
    open_location_requested = pyqtSignal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._apps: list[DesktopApp] = []
        self._favorite_ids: set[str] = set()
        self._search_query = ""
        self._view_mode = "grid"
        self._icon_size = 48
        self._show_descriptions = True
        self._show_category_badge = True
        self._last_cols = 4

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.count_label = QLabel("0 applications")
        self.count_label.setObjectName("MutedText")
        toolbar.addWidget(self.count_label)
        toolbar.addStretch()

        toolbar.addWidget(QLabel("Category:"))
        self.category_combo = QComboBox()
        self.category_combo.addItem("All Categories")
        for cat in STANDARD_CATEGORIES:
            self.category_combo.addItem(cat)
        self.category_combo.currentTextChanged.connect(lambda _: self._render())
        toolbar.addWidget(self.category_combo)

        layout.addLayout(toolbar)

        # Scroll area for cards
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(0, 0, 8, 8)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

    def set_apps(
        self,
        apps: list[DesktopApp],
        favorite_ids: set[str],
        icon_size: int = 48,
        show_descriptions: bool = True,
        show_category_badge: bool = True,
    ) -> None:
        self._apps = apps
        self._favorite_ids = favorite_ids
        self._icon_size = icon_size
        self._show_descriptions = show_descriptions
        self._show_category_badge = show_category_badge
        self._render()

    def set_search_query(self, query: str) -> None:
        self._search_query = query
        self._render()

    def set_category(self, category: str) -> None:
        idx = self.category_combo.findText(category)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)
        else:
            self.category_combo.setCurrentIndex(0)

    def set_view_mode(self, mode: str) -> None:
        self._view_mode = "list" if mode == "list" else "grid"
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

        selected_cat = self.category_combo.currentText()
        filtered = self._apps
        if selected_cat and selected_cat != "All Categories":
            filtered = [a for a in filtered if a.primary_category == selected_cat]

        if self._search_query.strip():
            filtered = AppDiscovery.rank_search(filtered, self._search_query)

        self.count_label.setText(f"{len(filtered)} application{'s' if len(filtered) != 1 else ''}")

        if not filtered:
            empty = QLabel("No matching applications found. Try clearing your search or changing category.")
            empty.setObjectName("MutedText")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(empty, 0, 0)
            return

        if self._view_mode == "list":
            self.grid.setColumnStretch(0, 1)
            for idx, app in enumerate(filtered):
                card = AppCard(
                    app,
                    is_favorite=(app.desktop_id in self._favorite_ids),
                    icon_size=min(self._icon_size, 36),
                    show_description=self._show_descriptions,
                    show_category_badge=self._show_category_badge,
                    list_mode=True,
                )
                self._wire_card(card)
                self.grid.addWidget(card, idx, 0)
            self.grid.setRowStretch(len(filtered), 1)
        else:
            cols = self._compute_grid_cols()
            self._last_cols = cols
            for col in range(cols):
                self.grid.setColumnStretch(col, 1)
            for idx, app in enumerate(filtered):
                card = AppCard(
                    app,
                    is_favorite=(app.desktop_id in self._favorite_ids),
                    icon_size=self._icon_size,
                    show_description=self._show_descriptions,
                    show_category_badge=self._show_category_badge,
                    list_mode=False,
                )
                self._wire_card(card)
                self.grid.addWidget(card, idx // cols, idx % cols)
            last_row = (len(filtered) - 1) // cols
            self.grid.setRowStretch(last_row + 1, 1)

    def _wire_card(self, card: AppCard) -> None:
        card.launch_requested.connect(self.launch_requested.emit)
        card.details_requested.connect(self.details_requested.emit)
        card.favorite_toggled.connect(self.favorite_toggled.emit)
        card.uninstall_requested.connect(self.uninstall_requested.emit)
        card.open_location_requested.connect(self.open_location_requested.emit)
