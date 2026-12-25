"""Top navigation bar with page title, global search, refresh, theme toggle, and notifications."""

from PyQt6.QtCore import QSize, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from ui.icon_helper import get_nav_icon
from ui.widgets.search_bar import SearchBar


class TopBar(QWidget):
    """Top application header bar."""

    sidebar_toggle_clicked = pyqtSignal()
    search_changed = pyqtSignal(str)
    refresh_clicked = pyqtSignal()
    settings_clicked = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(62)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 10, 20, 10)
        layout.setSpacing(12)

        self.sidebar_btn = QPushButton()
        self.sidebar_btn.setIcon(get_nav_icon("sidebar_toggle"))
        self.sidebar_btn.setIconSize(QSize(18, 18))
        self.sidebar_btn.setFixedSize(36, 36)
        self.sidebar_btn.setToolTip("Collapse / Hide Sidebar (Ctrl+B)")
        self.sidebar_btn.clicked.connect(self.sidebar_toggle_clicked.emit)
        layout.addWidget(self.sidebar_btn)

        self.page_icon = QLabel()
        self.page_icon.setFixedSize(24, 24)
        self.page_icon.setPixmap(get_nav_icon("dashboard").pixmap(22, 22))
        layout.addWidget(self.page_icon)

        self.page_title = QLabel("Dashboard")
        self.page_title.setObjectName("PageTitle")
        self.page_title.setMinimumWidth(110)
        layout.addWidget(self.page_title)

        self.search_bar = SearchBar("Search installed apps, categories, executables (Ctrl+K)...")
        self.search_bar.setMinimumWidth(160)
        self.search_bar.textChanged.connect(self.search_changed.emit)
        layout.addWidget(self.search_bar, 1)

        self.refresh_btn = QPushButton("↻ Refresh")
        self.refresh_btn.setToolTip("Refresh Applications (Ctrl+R)")
        self.refresh_btn.clicked.connect(self.refresh_clicked.emit)
        layout.addWidget(self.refresh_btn)

        self.settings_btn = QPushButton()
        self.settings_btn.setIcon(get_nav_icon("settings"))
        self.settings_btn.setIconSize(QSize(18, 18))
        self.settings_btn.setFixedSize(36, 36)
        self.settings_btn.setToolTip("Settings (Ctrl+,)")
        self.settings_btn.clicked.connect(self.settings_clicked.emit)
        layout.addWidget(self.settings_btn)

    def set_title(self, title: str, icon: QIcon | None = None) -> None:
        self.page_title.setText(title)
        if icon is not None:
            self.page_icon.setPixmap(icon.pixmap(22, 22))

    def set_sidebar_visible(self, visible: bool) -> None:
        self.sidebar_btn.setToolTip("Hide Sidebar (Ctrl+B)" if visible else "Show Sidebar (Ctrl+B)")

    def focus_search(self) -> None:
        self.search_bar.focus_input()
