"""About page for AppHub."""

from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core import __app_name__, __subtitle__, __version__
from core.system_info import SystemInfo
from ui.icon_helper import get_app_logo_icon


class AboutPage(QScrollArea):
    """Displays application identity, academic OS Lab context, and system information."""

    def __init__(self, sys_info: SystemInfo, parent=None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)

        container = QWidget()
        self.setWidget(container)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)

        # About card
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 22, 24, 22)
        card_layout.setSpacing(12)

        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(get_app_logo_icon().pixmap(64, 64))
        header.addWidget(logo)

        title_col = QVBoxLayout()
        t = QLabel(f"{__app_name__} v{__version__}")
        t.setObjectName("PageTitle")
        s = QLabel(__subtitle__)
        s.setObjectName("MutedText")
        title_col.addWidget(t)
        title_col.addWidget(s)
        header.addLayout(title_col, 1)
        card_layout.addLayout(header)

        desc = QLabel(
            "AppHub is a Linux Desktop Application Launcher & Package Manager developed for "
            "the Operating System Lab course. It demonstrates real Linux OS concepts including "
            "FreeDesktop .desktop entry discovery, safe subprocess and Gio application launching, "
            "APT & DPKG package management, PolicyKit privilege escalation, process monitoring "
            "(SIGTERM/SIGKILL), and verified leftover file cleanup."
        )
        desc.setWordWrap(True)
        card_layout.addWidget(desc)
        layout.addWidget(card)

        # System Information Panel
        info_group = QGroupBox("System Information")
        info_layout = QVBoxLayout(info_group)
        info_layout.setContentsMargins(16, 18, 16, 16)
        info_layout.setSpacing(14)

        self.spec_grid = QGridLayout()
        self.spec_grid.setSpacing(10)
        self._spec_tiles: list[QFrame] = []
        specs = [
            ("Linux Distribution", f"{sys_info.distro_name} {sys_info.distro_version}"),
            ("Kernel Version", sys_info.kernel_version),
            ("Architecture", sys_info.architecture),
            ("Desktop Environment", sys_info.desktop_environment),
            ("Python Runtime", sys_info.python_version),
            ("PyQt6 Framework", sys_info.pyqt_version),
        ]
        for label_text, value_text in specs:
            tile = QFrame()
            tile.setObjectName("Card")
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(14, 10, 14, 10)
            tile_layout.setSpacing(3)

            k_lbl = QLabel(label_text)
            k_lbl.setObjectName("MutedText")
            v_lbl = QLabel(value_text)
            v_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #F5F6FA;")
            v_lbl.setWordWrap(True)
            tile_layout.addWidget(k_lbl)
            tile_layout.addWidget(v_lbl)
            self._spec_tiles.append(tile)

        info_layout.addLayout(self.spec_grid)
        layout.addWidget(info_group)
        layout.addStretch()
        self._relayout_specs()

    def _relayout_specs(self) -> None:
        w = self.width()
        cols = 3 if w >= 720 else (2 if w >= 460 else 1)
        for col in range(3):
            self.spec_grid.setColumnStretch(col, 0)
        for idx, tile in enumerate(self._spec_tiles):
            self.spec_grid.addWidget(tile, idx // cols, idx % cols)
        for col in range(cols):
            self.spec_grid.setColumnStretch(col, 1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout_specs()
