"""Left sidebar navigation for AppHub."""

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ui.icon_helper import get_app_logo_icon, get_nav_icon

NAV_ITEMS = [
    ("dashboard", "Dashboard"),
    ("all_apps", "All Applications"),
    ("favorites", "Favorites"),
    ("recent", "Recently Used"),
    ("running", "Running Processes"),
    ("install", "Install Apps"),
    ("uninstall", "Manage Packages"),
    ("updates", "Updates"),
    ("settings", "Settings"),
    ("about", "About"),
]


class Sidebar(QWidget):
    """Left navigation sidebar."""

    page_selected = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self._buttons: dict[str, QPushButton] = {}
        self._active_key = "dashboard"

        self.setFixedWidth(228)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 14, 12, 14)
        layout.setSpacing(6)

        # Header / Brand
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)

        self.logo_label = QLabel()
        self.logo_label.setPixmap(get_app_logo_icon().pixmap(32, 32))
        self.logo_label.setFixedSize(34, 34)
        brand_row.addWidget(self.logo_label)

        brand_text_col = QVBoxLayout()
        brand_text_col.setSpacing(0)
        self.brand_title = QLabel("AppHub")
        self.brand_title.setObjectName("BrandTitle")
        self.brand_sub = QLabel("Linux Application Manager")
        self.brand_sub.setObjectName("BrandSubtitle")
        brand_text_col.addWidget(self.brand_title)
        brand_text_col.addWidget(self.brand_sub)
        brand_row.addLayout(brand_text_col, 1)

        layout.addLayout(brand_row)
        layout.addSpacing(10)

        for key, label in NAV_ITEMS:
            btn = QPushButton(f"  {label}")
            btn.setObjectName("SidebarItem")
            btn.setIcon(get_nav_icon(key))
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(label)
            btn.clicked.connect(lambda _checked=False, k=key: self.select_page(k))
            self._buttons[key] = btn
            layout.addWidget(btn)
            if key in ("running", "updates"):
                layout.addSpacing(8)

        layout.addStretch()
        self.set_active("dashboard")

    def select_page(self, key: str) -> None:
        self.set_active(key)
        self.page_selected.emit(key)

    def set_active(self, key: str) -> None:
        self._active_key = key
        for k, btn in self._buttons.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
