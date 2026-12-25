"""Reusable Application Card widget supporting Grid and List modes."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from core.desktop_entry import DesktopApp
from ui.icon_helper import resolve_app_icon


class AppCard(QFrame):
    """Displays a DesktopApp with Launch button and rich context menu."""

    launch_requested = pyqtSignal(object)
    details_requested = pyqtSignal(object)
    favorite_toggled = pyqtSignal(object, bool)
    uninstall_requested = pyqtSignal(object, bool)  # app, purge
    open_location_requested = pyqtSignal(object)

    def __init__(
        self,
        app: DesktopApp,
        is_favorite: bool = False,
        icon_size: int = 48,
        show_description: bool = True,
        show_category_badge: bool = True,
        list_mode: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.app = app
        self.is_favorite = is_favorite
        self.setObjectName("Card")
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self.setToolTip(app.comment or app.generic_name or app.name)

        icon = resolve_app_icon(app.icon)
        self.icon_label = QLabel()
        self.icon_label.setPixmap(icon.pixmap(icon_size, icon_size))
        self.icon_label.setFixedSize(icon_size + 4, icon_size + 4)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.name_label = QLabel(app.name)
        self.name_label.setStyleSheet("font-weight: 600; font-size: 14px;")
        self.name_label.setWordWrap(not list_mode)

        desc_text = app.comment or app.generic_name or "Linux Desktop Application"
        if len(desc_text) > 90 and not list_mode:
            desc_text = desc_text[:87] + "..."
        self.desc_label = QLabel(desc_text)
        self.desc_label.setObjectName("MutedText")
        self.desc_label.setWordWrap(not list_mode)
        self.desc_label.setVisible(show_description)

        self.cat_label = QLabel(app.primary_category)
        self.cat_label.setStyleSheet(
            "font-size: 11px; color: #6C8CFF; background-color: rgba(108, 140, 255, 0.14); "
            "border-radius: 6px; padding: 2px 8px;"
        )
        self.cat_label.setVisible(show_category_badge)

        self.launch_btn = QPushButton("Launch")
        self.launch_btn.setObjectName("PrimaryButton")
        self.launch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.launch_btn.clicked.connect(lambda: self.launch_requested.emit(self.app))

        if list_mode:
            self._build_list_layout()
        else:
            self._build_grid_layout()

    def _build_grid_layout(self) -> None:
        self.setMinimumWidth(205)
        self.setMinimumHeight(190)
        self.setMaximumHeight(215)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.addWidget(self.icon_label)
        top_row.addStretch()
        top_row.addWidget(self.cat_label, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top_row)

        layout.addWidget(self.name_label)
        layout.addWidget(self.desc_label)
        layout.addStretch()

        btn_row = QHBoxLayout()
        options_btn = QPushButton("Options")
        options_btn.clicked.connect(lambda: self.details_requested.emit(self.app))
        btn_row.addWidget(options_btn)
        btn_row.addWidget(self.launch_btn, 1)
        layout.addLayout(btn_row)

    def _build_list_layout(self) -> None:
        self.setFixedHeight(72)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(14)

        layout.addWidget(self.icon_label)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.name_label.setMinimumWidth(0)
        self.desc_label.setMinimumWidth(0)
        text_col.addWidget(self.name_label)
        text_col.addWidget(self.desc_label)
        layout.addLayout(text_col, 1)

        layout.addWidget(self.cat_label)

        options_btn = QPushButton("Options")
        options_btn.clicked.connect(lambda: self.details_requested.emit(self.app))
        layout.addWidget(options_btn)
        layout.addWidget(self.launch_btn)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.launch_requested.emit(self.app)
        super().mouseDoubleClickEvent(event)

    def _show_context_menu(self, pos) -> None:
        menu = QMenu(self)

        open_act = QAction("Open", self)
        open_act.triggered.connect(lambda: self.launch_requested.emit(self.app))
        menu.addAction(open_act)

        fav_text = "Remove from Favorites" if self.is_favorite else "Add to Favorites"
        fav_act = QAction(fav_text, self)
        fav_act.triggered.connect(lambda: self.favorite_toggled.emit(self.app, not self.is_favorite))
        menu.addAction(fav_act)

        details_act = QAction("View Details", self)
        details_act.triggered.connect(lambda: self.details_requested.emit(self.app))
        menu.addAction(details_act)

        if self.app.package_name:
            uninstall_act = QAction(f"Uninstall ({self.app.package_name})...", self)
            uninstall_act.triggered.connect(lambda: self.uninstall_requested.emit(self.app, False))
            menu.addAction(uninstall_act)

            purge_act = QAction(f"Purge ({self.app.package_name})...", self)
            purge_act.triggered.connect(lambda: self.uninstall_requested.emit(self.app, True))
            menu.addAction(purge_act)

        menu.addSeparator()
        loc_act = QAction("Open Desktop Entry Location", self)
        loc_act.triggered.connect(lambda: self.open_location_requested.emit(self.app))
        menu.addAction(loc_act)

        menu.exec(self.mapToGlobal(pos))
