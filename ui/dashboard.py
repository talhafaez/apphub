"""Dashboard overview page for AppHub."""

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.desktop_entry import STANDARD_CATEGORIES, DesktopApp
from core.privilege_manager import get_current_username, is_running_as_root
from core.system_info import collect_system_info
from ui.icon_helper import get_app_logo_icon, get_nav_icon
from ui.widgets.app_card import AppCard
from ui.widgets.stat_card import StatCard


class DashboardPage(QScrollArea):
    """Responsive widget-based dashboard rendering live summaries and shortcuts to all pages."""

    navigate_requested = pyqtSignal(str)
    category_requested = pyqtSignal(str)
    launch_requested = pyqtSignal(object)
    details_requested = pyqtSignal(object)
    favorite_toggled = pyqtSignal(object, bool)
    uninstall_requested = pyqtSignal(object, bool)
    open_location_requested = pyqtSignal(object)
    check_updates_requested = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._last_cols = 4
        self._cached_state: dict | None = None
        self._category_count_labels: dict[str, QLabel] = {}

        container = QWidget()
        self.setWidget(container)
        self.main_layout = QVBoxLayout(container)
        self.main_layout.setContentsMargins(24, 20, 24, 24)
        self.main_layout.setSpacing(18)

        # 1. Hero Banner Widget
        hero = QFrame()
        hero.setObjectName("Card")
        hero.setStyleSheet(
            "QFrame#Card { background-color: #181B22; border: 1px solid #262B36; border-radius: 12px; }"
        )
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        hero_layout.setSpacing(16)

        logo_wrap = QFrame()
        logo_wrap.setFixedSize(52, 52)
        logo_wrap.setStyleSheet(
            "background-color: #20242D; border: 1px solid #2E3442; border-radius: 12px;"
        )
        logo_box = QHBoxLayout(logo_wrap)
        logo_box.setContentsMargins(0, 0, 0, 0)
        logo_lbl = QLabel()
        logo_lbl.setPixmap(get_app_logo_icon().pixmap(36, 36))
        logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_box.addWidget(logo_lbl)
        hero_layout.addWidget(logo_wrap)

        hero_text = QVBoxLayout()
        hero_text.setSpacing(3)
        welcome = QLabel("Welcome to AppHub")
        welcome.setObjectName("PageTitle")
        sub = QLabel(
            "Your Linux Applications, All in One Place — launch, install, manage, and clean up with ease."
        )
        sub.setObjectName("MutedText")
        sub.setWordWrap(True)
        hero_text.addWidget(welcome)
        hero_text.addWidget(sub)
        hero_layout.addLayout(hero_text, 1)

        is_root = is_running_as_root()
        cur_user = "root" if is_root else get_current_username()
        mode_fg = "#F2B84B" if is_root else "#A0A6B5"
        mode_bg = "rgba(242, 184, 75, 0.12)" if is_root else "#20242D"
        mode_border = "rgba(242, 184, 75, 0.30)" if is_root else "#2E3442"
        mode_badge = QLabel(f"● {cur_user}")
        mode_badge.setStyleSheet(
            f"font-size: 12px; font-weight: 600; color: {mode_fg}; "
            f"background-color: {mode_bg}; border: 1px solid {mode_border}; "
            "border-radius: 8px; padding: 5px 12px;"
        )
        hero_layout.addWidget(mode_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        self.main_layout.addWidget(hero)

        # 2. Clickable Statistics Widgets Row
        self.stats_grid = QGridLayout()
        self.stats_grid.setSpacing(14)
        self.total_card = StatCard(
            "Installed Applications", "0", "Open All Applications →", "#6C8CFF", get_nav_icon("all_apps")
        )
        self.total_card.clicked.connect(lambda: self.navigate_requested.emit("all_apps"))

        self.recent_card = StatCard(
            "Recently Launched", "0", "Open Recently Used →", "#6C8CFF", get_nav_icon("recent")
        )
        self.recent_card.clicked.connect(lambda: self.navigate_requested.emit("recent"))

        self.running_card = StatCard(
            "Running Processes", "0", "Open Running Processes →", "#6C8CFF", get_nav_icon("running")
        )
        self.running_card.clicked.connect(lambda: self.navigate_requested.emit("running"))

        self.updates_card = StatCard(
            "Available Updates", "—", "Check Updates →", "#6C8CFF", get_nav_icon("updates")
        )
        self.updates_card.clicked.connect(self.check_updates_requested.emit)

        self._stat_cards = [self.total_card, self.recent_card, self.running_card, self.updates_card]
        self.main_layout.addLayout(self.stats_grid)

        # 3. Two-Column Middle Widget Row: Quick Actions + System Overview
        self.mid_grid = QGridLayout()
        self.mid_grid.setSpacing(14)

        # Quick Actions Widget
        actions_panel = QFrame()
        actions_panel.setObjectName("Card")
        actions_panel_layout = QVBoxLayout(actions_panel)
        actions_panel_layout.setContentsMargins(18, 16, 18, 16)
        actions_panel_layout.setSpacing(12)

        actions_lbl = QLabel("Quick Actions")
        actions_lbl.setObjectName("SectionTitle")
        actions_panel_layout.addWidget(actions_lbl)

        actions_grid = QGridLayout()
        actions_grid.setSpacing(10)
        action_defs = [
            (" Browse Apps", "all_apps", True, lambda: self.navigate_requested.emit("all_apps")),
            (" Install Apps", "install", False, lambda: self.navigate_requested.emit("install")),
            (" Manage Packages", "uninstall", False, lambda: self.navigate_requested.emit("uninstall")),
            (" Running Processes", "running", False, lambda: self.navigate_requested.emit("running")),
            (" Check Updates", "updates", False, self.check_updates_requested.emit),
            (" Settings", "settings", False, lambda: self.navigate_requested.emit("settings")),
        ]
        for idx, (label, icon_key, is_primary, handler) in enumerate(action_defs):
            btn = QPushButton(label)
            btn.setIcon(get_nav_icon(icon_key))
            btn.setIconSize(QSize(16, 16))
            btn.setMinimumHeight(40)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if is_primary:
                btn.setObjectName("PrimaryButton")
            else:
                btn.setStyleSheet(
                    "QPushButton { background-color: #181B22; border: 1px solid #2A303D; "
                    "border-radius: 8px; text-align: left; padding: 8px 12px; font-weight: 500; }"
                    "QPushButton:hover { background-color: #242934; border-color: #6C8CFF; }"
                )
            btn.clicked.connect(handler)
            actions_grid.addWidget(btn, idx // 2, idx % 2)
        for col in range(2):
            actions_grid.setColumnStretch(col, 1)
        actions_panel_layout.addLayout(actions_grid)
        actions_panel_layout.addStretch()

        # System Overview Widget
        sys_info = collect_system_info()
        sys_panel = QFrame()
        sys_panel.setObjectName("Card")
        sys_panel_layout = QVBoxLayout(sys_panel)
        sys_panel_layout.setContentsMargins(18, 16, 18, 16)
        sys_panel_layout.setSpacing(12)

        sys_header = QHBoxLayout()
        sys_lbl = QLabel("System Overview")
        sys_lbl.setObjectName("SectionTitle")
        sys_header.addWidget(sys_lbl)
        sys_header.addStretch()
        about_btn = QPushButton("About →")
        about_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        about_btn.clicked.connect(lambda: self.navigate_requested.emit("about"))
        sys_header.addWidget(about_btn)
        sys_panel_layout.addLayout(sys_header)

        snapshot_grid = QGridLayout()
        snapshot_grid.setSpacing(8)
        snapshot_items = [
            ("Distribution", f"{sys_info.distro_name} {sys_info.distro_version}"),
            ("Desktop", sys_info.desktop_environment),
            ("Kernel", sys_info.kernel_version),
            ("Architecture", sys_info.architecture),
        ]
        for idx, (k, v) in enumerate(snapshot_items):
            mini_tile = QWidget()
            mini_layout = QVBoxLayout(mini_tile)
            mini_layout.setContentsMargins(4, 6, 4, 6)
            mini_layout.setSpacing(2)
            k_lbl = QLabel(k)
            k_lbl.setObjectName("MutedText")
            v_lbl = QLabel(v)
            v_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #F5F6FA;")
            v_lbl.setWordWrap(True)
            mini_layout.addWidget(k_lbl)
            mini_layout.addWidget(v_lbl)
            snapshot_grid.addWidget(mini_tile, idx // 2, idx % 2)
        for col in range(2):
            snapshot_grid.setColumnStretch(col, 1)
        sys_panel_layout.addLayout(snapshot_grid)
        sys_panel_layout.addStretch()

        self._actions_panel = actions_panel
        self._sys_panel = sys_panel
        self.main_layout.addLayout(self.mid_grid)

        # 4. Quick Access (Favorites) Widget Panel
        fav_panel = QFrame()
        fav_panel.setObjectName("Card")
        fav_panel_layout = QVBoxLayout(fav_panel)
        fav_panel_layout.setContentsMargins(18, 16, 18, 16)
        fav_panel_layout.setSpacing(12)

        fav_header = QHBoxLayout()
        fav_lbl = QLabel("Quick Access — Favorites")
        fav_lbl.setObjectName("SectionTitle")
        fav_header.addWidget(fav_lbl)
        fav_header.addStretch()
        fav_all_btn = QPushButton("Open Favorites →")
        fav_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        fav_all_btn.clicked.connect(lambda: self.navigate_requested.emit("favorites"))
        fav_header.addWidget(fav_all_btn)
        fav_panel_layout.addLayout(fav_header)

        self.fav_container = QWidget()
        self.fav_grid = QGridLayout(self.fav_container)
        self.fav_grid.setContentsMargins(0, 0, 0, 0)
        self.fav_grid.setSpacing(12)
        fav_panel_layout.addWidget(self.fav_container)
        self.main_layout.addWidget(fav_panel)

        # 5. Recently Used Widget Panel
        rec_panel = QFrame()
        rec_panel.setObjectName("Card")
        rec_panel_layout = QVBoxLayout(rec_panel)
        rec_panel_layout.setContentsMargins(18, 16, 18, 16)
        rec_panel_layout.setSpacing(12)

        rec_header = QHBoxLayout()
        rec_lbl = QLabel("Recently Used")
        rec_lbl.setObjectName("SectionTitle")
        rec_header.addWidget(rec_lbl)
        rec_header.addStretch()
        rec_all_btn = QPushButton("View History →")
        rec_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        rec_all_btn.clicked.connect(lambda: self.navigate_requested.emit("recent"))
        rec_header.addWidget(rec_all_btn)
        rec_panel_layout.addLayout(rec_header)

        self.recent_container = QWidget()
        self.recent_grid = QGridLayout(self.recent_container)
        self.recent_grid.setContentsMargins(0, 0, 0, 0)
        self.recent_grid.setSpacing(12)
        rec_panel_layout.addWidget(self.recent_container)
        self.main_layout.addWidget(rec_panel)

        # 6. Browse by Category Widget Panel
        cat_wrap = QFrame()
        cat_wrap.setObjectName("Card")
        cat_wrap_layout = QVBoxLayout(cat_wrap)
        cat_wrap_layout.setContentsMargins(18, 16, 18, 16)
        cat_wrap_layout.setSpacing(12)

        cat_header = QHBoxLayout()
        cat_lbl = QLabel("Browse by Category")
        cat_lbl.setObjectName("SectionTitle")
        cat_header.addWidget(cat_lbl)
        cat_header.addStretch()
        cat_sub = QLabel("Filter All Applications by category")
        cat_sub.setObjectName("MutedText")
        cat_header.addWidget(cat_sub)
        cat_wrap_layout.addLayout(cat_header)

        self.cat_grid = QGridLayout()
        self.cat_grid.setSpacing(10)
        self._category_tiles: list[QPushButton] = []
        cats = [c for c in STANDARD_CATEGORIES if c != "Other"]
        for idx, cat in enumerate(cats):
            tile_btn = QPushButton()
            tile_btn.setMinimumHeight(48)
            tile_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            tile_btn.setStyleSheet(
                "QPushButton { background-color: #181B22; border: 1px solid #262B36; "
                "border-radius: 8px; text-align: left; padding: 8px 12px; }"
                "QPushButton:hover { background-color: #242934; border-color: #6C8CFF; }"
            )
            tile_btn.clicked.connect(lambda _c=False, name=cat: self.category_requested.emit(name))

            tile_inner = QHBoxLayout(tile_btn)
            tile_inner.setContentsMargins(6, 2, 6, 2)
            tile_inner.setSpacing(10)

            name_lbl = QLabel(cat)
            name_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #F5F6FA; background: transparent;")
            tile_inner.addWidget(name_lbl, 1)

            count_lbl = QLabel("0 apps")
            count_lbl.setStyleSheet("font-size: 11px; color: #A0A6B5; background: transparent;")
            tile_inner.addWidget(count_lbl)

            self._category_count_labels[cat] = count_lbl
            self._category_tiles.append(tile_btn)

        cat_wrap_layout.addLayout(self.cat_grid)
        self.main_layout.addWidget(cat_wrap)
        self.main_layout.addStretch()
        self._relayout_responsive_sections()

    def _compute_grid_cols(self) -> int:
        return max(1, min(4, max(1, (self.width() - 100) // 235)))

    def _relayout_responsive_sections(self) -> None:
        w = self.width()

        # 1. Stat cards: 4 cols (>= 840), 2x2 (>= 460), 1 col (< 460)
        stat_cols = 4 if w >= 840 else (2 if w >= 460 else 1)
        for col in range(4):
            self.stats_grid.setColumnStretch(col, 0)
        for idx, card in enumerate(self._stat_cards):
            self.stats_grid.addWidget(card, idx // stat_cols, idx % stat_cols)
        for col in range(stat_cols):
            self.stats_grid.setColumnStretch(col, 1)

        # 2. Middle row: side-by-side (>= 740) or stacked (< 740)
        for col in range(2):
            self.mid_grid.setColumnStretch(col, 0)
        if w >= 740:
            self.mid_grid.addWidget(self._actions_panel, 0, 0)
            self.mid_grid.addWidget(self._sys_panel, 0, 1)
            self.mid_grid.setColumnStretch(0, 3)
            self.mid_grid.setColumnStretch(1, 2)
        else:
            self.mid_grid.addWidget(self._actions_panel, 0, 0)
            self.mid_grid.addWidget(self._sys_panel, 1, 0)
            self.mid_grid.setColumnStretch(0, 1)

        # 3. Category tiles: 3 cols (>= 700), 2 cols (>= 460), 1 col (< 460)
        cat_cols = 3 if w >= 700 else (2 if w >= 460 else 1)
        for col in range(3):
            self.cat_grid.setColumnStretch(col, 0)
        for idx, btn in enumerate(self._category_tiles):
            self.cat_grid.addWidget(btn, idx // cat_cols, idx % cat_cols)
        for col in range(cat_cols):
            self.cat_grid.setColumnStretch(col, 1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout_responsive_sections()
        new_cols = self._compute_grid_cols()
        if new_cols != self._last_cols and self._cached_state is not None:
            self._last_cols = new_cols
            self.update_dashboard(**self._cached_state)

    def _clear_grid(self, grid: QGridLayout) -> None:
        while grid.count():
            item = grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def update_dashboard(
        self,
        total_apps: int,
        favorite_apps: list[DesktopApp],
        recent_apps: list[DesktopApp],
        running_count: int,
        updates_count: int | None,
        favorite_ids: set[str],
        view_mode: str = "grid",
        icon_size: int = 44,
        show_descriptions: bool = True,
        show_category_badge: bool = True,
        category_counts: dict[str, int] | None = None,
    ) -> None:
        self._cached_state = {
            "total_apps": total_apps,
            "favorite_apps": favorite_apps,
            "recent_apps": recent_apps,
            "running_count": running_count,
            "updates_count": updates_count,
            "favorite_ids": favorite_ids,
            "view_mode": view_mode,
            "icon_size": icon_size,
            "show_descriptions": show_descriptions,
            "show_category_badge": show_category_badge,
            "category_counts": category_counts,
        }

        self.total_card.set_value(str(total_apps))
        self.recent_card.set_value(str(len(recent_apps)))
        self.running_card.set_value(str(running_count))
        self.updates_card.set_value(str(updates_count) if updates_count is not None else "—")

        if category_counts is not None:
            for cat, lbl in self._category_count_labels.items():
                cnt = category_counts.get(cat, 0)
                lbl.setText(f"{cnt} app{'s' if cnt != 1 else ''}")

        is_list = view_mode == "list"
        cols = self._compute_grid_cols()
        self._last_cols = cols

        self._clear_grid(self.fav_grid)
        for col in range(4):
            self.fav_grid.setColumnStretch(col, 0)
        if not favorite_apps:
            empty_fav = QLabel("No favorite applications yet. Right-click any application or open Options to pin it here.")
            empty_fav.setObjectName("MutedText")
            self.fav_grid.addWidget(empty_fav, 0, 0)
        else:
            if is_list:
                self.fav_grid.setColumnStretch(0, 1)
            else:
                for col in range(cols):
                    self.fav_grid.setColumnStretch(col, 1)
            for idx, app in enumerate(favorite_apps[:8]):
                card = AppCard(
                    app,
                    is_favorite=True,
                    icon_size=min(icon_size, 36) if is_list else icon_size,
                    show_description=show_descriptions,
                    show_category_badge=show_category_badge,
                    list_mode=is_list,
                )
                self._wire_card(card)
                if is_list:
                    self.fav_grid.addWidget(card, idx, 0)
                else:
                    self.fav_grid.addWidget(card, idx // cols, idx % cols)

        self._clear_grid(self.recent_grid)
        for col in range(4):
            self.recent_grid.setColumnStretch(col, 0)
        if not recent_apps:
            empty_rec = QLabel("No recently launched applications yet.")
            empty_rec.setObjectName("MutedText")
            self.recent_grid.addWidget(empty_rec, 0, 0)
        else:
            if is_list:
                self.recent_grid.setColumnStretch(0, 1)
            else:
                for col in range(cols):
                    self.recent_grid.setColumnStretch(col, 1)
            for idx, app in enumerate(recent_apps[:8]):
                card = AppCard(
                    app,
                    is_favorite=(app.desktop_id in favorite_ids),
                    icon_size=min(icon_size, 36) if is_list else min(icon_size, 40),
                    show_description=False,
                    show_category_badge=show_category_badge,
                    list_mode=is_list,
                )
                self._wire_card(card)
                if is_list:
                    self.recent_grid.addWidget(card, idx, 0)
                else:
                    self.recent_grid.addWidget(card, idx // cols, idx % cols)

    def _wire_card(self, card: AppCard) -> None:
        card.launch_requested.connect(self.launch_requested.emit)
        card.details_requested.connect(self.details_requested.emit)
        card.favorite_toggled.connect(self.favorite_toggled.emit)
        card.uninstall_requested.connect(self.uninstall_requested.emit)
        card.open_location_requested.connect(self.open_location_requested.emit)
