"""Main application window coordinating all AppHub pages and services."""

from pathlib import Path
from PyQt6.QtCore import QDir, QThreadPool, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QKeySequence, QPalette, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from core import __app_name__, __version__
from core.app_discovery import AppDiscovery
from core.app_launcher import AppLauncher
from core.cleanup_manager import CleanupManager
from core.desktop_entry import DesktopApp
from core.logger import get_logger
from core.package_manager import PackageManager
from core.privilege_manager import get_current_username, is_running_as_root
from core.process_manager import ProcessManager
from core.settings_manager import SettingsManager
from core.system_info import collect_system_info
from core.update_manager import UpdateManager
from ui.about_page import AboutPage
from ui.applications_page import ApplicationsPage
from ui.dashboard import DashboardPage
from ui.details_dialog import AppDetailsDialog, AppRemovalDialog
from ui.favorites_page import FavoritesPage
from ui.icon_helper import get_app_logo_icon, get_nav_icon
from ui.install_page import InstallPage
from ui.recent_page import RecentPage
from ui.running_page import RunningPage
from ui.settings_page import SettingsPage
from ui.sidebar import Sidebar
from ui.topbar import TopBar
from ui.uninstall_page import UninstallPage
from ui.updates_page import UpdatesPage
from ui.workers import FunctionWorker

logger = get_logger("main_window")

PAGE_TITLES = {
    "dashboard": "Dashboard",
    "all_apps": "All Applications",
    "favorites": "Favorites",
    "recent": "Recently Used",
    "running": "Running Processes",
    "install": "Install Applications",
    "uninstall": "Manage Installed Packages",
    "updates": "Application Updates",
    "settings": "Settings",
    "about": "About AppHub",
}


class MainWindow(QMainWindow):
    """Primary AppHub desktop window."""

    def __init__(self) -> None:
        super().__init__()
        current_user = get_current_username()
        priv_suffix = " [ROOT MODE]" if is_running_as_root() else f" [User: {current_user}]"
        self.setWindowTitle(f"{__app_name__} — Linux Application Manager{priv_suffix}")
        self.setWindowIcon(get_app_logo_icon())
        self.resize(1220, 780)
        self.setMinimumSize(760, 540)

        self.pool = QThreadPool.globalInstance()
        self.sys_info = collect_system_info()
        self.settings = SettingsManager()
        self.discovery = AppDiscovery()
        self.launcher = AppLauncher()
        self.package_manager = PackageManager()
        self.process_manager = ProcessManager()
        self.cleanup_manager = CleanupManager()
        self.update_manager = UpdateManager()

        self._apps: list[DesktopApp] = []
        self._apps_by_id: dict[str, DesktopApp] = {}
        self._updates_count: int | None = None
        self._running_count: int = 0

        self._setup_ui()
        self._setup_shortcuts()
        self._apply_theme()

        # Auto-refresh timer
        self._auto_timer = QTimer(self)
        self._auto_timer.timeout.connect(self.refresh_applications)
        self._configure_auto_refresh()

        # Initial page
        start_key = "dashboard" if self.settings.get("launcher", "start_on_dashboard", True) else "all_apps"
        self.navigate_to(start_key)

        # Initial background discovery
        QTimer.singleShot(50, self.refresh_applications)

    def _setup_ui(self) -> None:
        central = QWidget()
        central.setObjectName("CentralRoot")
        self.setCentralWidget(central)

        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.page_selected.connect(self.navigate_to)
        root_layout.addWidget(self.sidebar)

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        self.topbar = TopBar()
        self.topbar.sidebar_toggle_clicked.connect(self._toggle_sidebar)
        self.topbar.search_changed.connect(self._on_global_search)
        self.topbar.refresh_clicked.connect(self.refresh_applications)
        self.topbar.settings_clicked.connect(lambda: self.navigate_to("settings"))
        right_col.addWidget(self.topbar)

        self.stack = QStackedWidget()
        right_col.addWidget(self.stack, 1)
        root_layout.addLayout(right_col, 1)

        # Instantiate pages
        self.dashboard_page = DashboardPage()
        self.apps_page = ApplicationsPage()
        self.favorites_page = FavoritesPage()
        self.recent_page = RecentPage(self.settings)
        self.running_page = RunningPage(self.process_manager)
        self.install_page = InstallPage(self.package_manager)
        self.uninstall_page = UninstallPage(self.package_manager, self.cleanup_manager)
        self.updates_page = UpdatesPage(self.update_manager)
        self.settings_page = SettingsPage(self.settings, self.sys_info)
        self.about_page = AboutPage(self.sys_info)

        self._pages: dict[str, QWidget] = {
            "dashboard": self.dashboard_page,
            "all_apps": self.apps_page,
            "favorites": self.favorites_page,
            "recent": self.recent_page,
            "running": self.running_page,
            "install": self.install_page,
            "uninstall": self.uninstall_page,
            "updates": self.updates_page,
            "settings": self.settings_page,
            "about": self.about_page,
        }
        for page in {
            self.dashboard_page,
            self.apps_page,
            self.favorites_page,
            self.recent_page,
            self.running_page,
            self.install_page,
            self.uninstall_page,
            self.updates_page,
            self.settings_page,
            self.about_page,
        }:
            self.stack.addWidget(page)

        self._wire_signals()
        self._setup_statusbar()

    def _wire_signals(self) -> None:
        # Dashboard
        self.dashboard_page.navigate_requested.connect(self.navigate_to)
        self.dashboard_page.category_requested.connect(self._open_category)
        self.dashboard_page.launch_requested.connect(self._launch_app)
        self.dashboard_page.details_requested.connect(self._show_details)
        self.dashboard_page.favorite_toggled.connect(self._toggle_favorite)
        self.dashboard_page.uninstall_requested.connect(self._uninstall_app)
        self.dashboard_page.open_location_requested.connect(self._open_desktop_location)
        self.dashboard_page.check_updates_requested.connect(self._check_updates_from_dashboard)

        # Applications page
        self.apps_page.launch_requested.connect(self._launch_app)
        self.apps_page.details_requested.connect(self._show_details)
        self.apps_page.favorite_toggled.connect(self._toggle_favorite)
        self.apps_page.uninstall_requested.connect(self._uninstall_app)
        self.apps_page.open_location_requested.connect(self._open_desktop_location)

        # Favorites
        self.favorites_page.launch_requested.connect(self._launch_app)
        self.favorites_page.details_requested.connect(self._show_details)
        self.favorites_page.favorite_toggled.connect(self._toggle_favorite)
        self.favorites_page.uninstall_requested.connect(self._uninstall_app)
        self.favorites_page.open_location_requested.connect(self._open_desktop_location)

        # Recent
        self.recent_page.launch_requested.connect(self._launch_app)
        self.recent_page.history_cleared.connect(self._sync_views)

        # Running
        self.running_page.status_message.connect(self._set_status)
        self.running_page.process_count_updated.connect(self._on_running_count)

        # Install / Uninstall / Updates
        self.install_page.packages_changed.connect(self.refresh_applications)
        self.install_page.status_message.connect(self._set_status)

        self.uninstall_page.packages_changed.connect(self.refresh_applications)
        self.uninstall_page.status_message.connect(self._set_status)

        self.updates_page.updates_count_changed.connect(self._on_updates_count)
        self.updates_page.packages_changed.connect(self.refresh_applications)
        self.updates_page.status_message.connect(self._set_status)

        # Settings
        self.settings_page.settings_changed.connect(self._on_settings_updated)

    def _setup_statusbar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)

        self.sb_distro = QLabel(f" {self.sys_info.distro_name} {self.sys_info.distro_version} ")
        self.sb_apps = QLabel(" Apps: 0 ")
        pm_text = "APT/DPKG Ready" if self.package_manager.is_ready() else "APT/DPKG Unavailable"
        user_label = "Root (UID 0)" if is_running_as_root() else f"User: {get_current_username()}"
        self.sb_pm = QLabel(f" {pm_text} | {user_label} ")
        self.sb_status = QLabel(" Ready ")
        self.sb_version = QLabel(f" v{__version__} ")

        sb.addWidget(self.sb_distro)
        sb.addWidget(self.sb_apps)
        sb.addWidget(self.sb_pm)
        sb.addWidget(self.sb_status, 1)
        sb.addPermanentWidget(self.sb_version)

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.topbar.focus_search)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.topbar.focus_search)
        QShortcut(QKeySequence("Ctrl+B"), self, activated=self._toggle_sidebar)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self.refresh_applications)
        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self.navigate_to("dashboard"))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self.navigate_to("all_apps"))
        QShortcut(QKeySequence("Ctrl+3"), self, activated=lambda: self.navigate_to("favorites"))
        QShortcut(QKeySequence("Ctrl+I"), self, activated=lambda: self.navigate_to("install"))
        QShortcut(QKeySequence("Ctrl+,"), self, activated=lambda: self.navigate_to("settings"))
        QShortcut(QKeySequence("Esc"), self, activated=self.topbar.search_bar.clear)

    def navigate_to(self, key: str) -> None:
        if key not in self._pages:
            return
        self.sidebar.set_active(key)
        self.topbar.set_title(PAGE_TITLES.get(key, "AppHub"), get_nav_icon(key))
        self.stack.setCurrentWidget(self._pages[key])

        if key == "running":
            self.running_page.refresh_processes()
        elif key == "uninstall":
            self.uninstall_page.refresh_packages()

    def _open_category(self, category: str) -> None:
        self.apps_page.set_category(category)
        self.navigate_to("all_apps")

    def _on_global_search(self, query: str) -> None:
        self.apps_page.set_search_query(query)
        if query.strip() and self.stack.currentWidget() != self.apps_page:
            self.navigate_to("all_apps")

    def refresh_applications(self) -> None:
        self._set_status("Discovering installed applications...")
        include_hidden = bool(self.settings.get("launcher", "show_hidden", False))

        def _discover_and_enrich() -> list[DesktopApp]:
            apps = self.discovery.discover(include_hidden=include_hidden, force_refresh=True)
            self.package_manager.enrich_desktop_apps(apps)
            return apps

        worker = FunctionWorker(_discover_and_enrich)
        worker.signals.finished.connect(self._on_apps_discovered)
        worker.signals.error.connect(lambda err: self._set_status(f"Discovery failed: {err}"))
        self.pool.start(worker)

        # Also refresh running count asynchronously
        user_only = not is_running_as_root()
        proc_worker = FunctionWorker(self.process_manager.list_running_processes, self._apps, user_only)
        proc_worker.signals.finished.connect(lambda procs: self._on_running_count(len(procs)))
        self.pool.start(proc_worker)

    def _on_apps_discovered(self, apps: list[DesktopApp]) -> None:
        self._apps = apps
        self._apps_by_id = {app.desktop_id: app for app in apps}
        self.sb_apps.setText(f" Apps: {len(apps)} ")
        self.running_page.set_known_apps(apps)
        self.settings_page.set_discovered_apps(apps)
        self._sync_views()
        self._set_status(f"Discovered {len(apps)} applications.")

    def _sync_views(self) -> None:
        fav_ids = self.settings.get_favorites() if self.settings.get("launcher", "enable_favorites", True) else []
        fav_set = set(fav_ids)
        fav_apps = [self._apps_by_id[fid] for fid in fav_ids if fid in self._apps_by_id]

        recent_ids = self.settings.get_recent_ids(8) if self.settings.get("launcher", "enable_recent", True) else []
        recent_apps = [self._apps_by_id[rid] for rid in recent_ids if rid in self._apps_by_id]

        icon_size = int(self.settings.get("appearance", "icon_size", 48))
        default_view = str(self.settings.get("appearance", "default_view", "grid"))
        show_badge = bool(self.settings.get("appearance", "show_category_badge", True))
        show_desc = bool(self.settings.get("launcher", "show_descriptions", True))

        self.apps_page.set_view_mode(default_view)
        self.apps_page.set_apps(
            self._apps,
            fav_set,
            icon_size=icon_size,
            show_descriptions=show_desc,
            show_category_badge=show_badge,
        )
        self.favorites_page.set_favorites(
            fav_apps,
            view_mode=default_view,
            icon_size=icon_size,
            show_descriptions=show_desc,
            show_category_badge=show_badge,
        )
        self.recent_page.set_recent_apps(recent_apps)
        cat_counts: dict[str, int] = {}
        for a in self._apps:
            cat_counts[a.primary_category] = cat_counts.get(a.primary_category, 0) + 1

        self.dashboard_page.update_dashboard(
            total_apps=len(self._apps),
            favorite_apps=fav_apps,
            recent_apps=recent_apps,
            running_count=self._running_count,
            updates_count=self._updates_count,
            favorite_ids=fav_set,
            view_mode=default_view,
            icon_size=icon_size,
            show_descriptions=show_desc,
            show_category_badge=show_badge,
            category_counts=cat_counts,
        )

    def _launch_app(self, app: DesktopApp) -> None:
        self._set_status(f"Launching {app.name}...")
        result = self.launcher.launch(app)
        if result.success:
            self.process_manager.register_launched_pid(result.pid)
            self.settings.record_launch(app.desktop_id)
            self._sync_views()
            self._set_status(f"Launched {app.name}.")
        else:
            self._set_status(f"Failed to launch {app.name}.")
            QMessageBox.critical(
                self,
                f"Cannot Launch {app.name}",
                f"{result.error_message}\n\nDesktop file: {app.desktop_file}",
            )

    def _show_details(self, app: DesktopApp) -> None:
        usage = self.settings.get_usage(app.desktop_id)
        last_str = usage["last_launched"].replace("T", " ")[:19] if usage["last_launched"] else "Never"
        dlg = AppDetailsDialog(
            app=app,
            is_favorite=self.settings.is_favorite(app.desktop_id),
            launch_count=usage["launch_count"],
            last_launched=last_str,
            cleanup_manager=self.cleanup_manager,
            parent=self,
        )
        dlg.launch_requested.connect(self._launch_app)
        dlg.favorite_toggled.connect(self._toggle_favorite)
        dlg.uninstall_requested.connect(lambda a, purge: self._uninstall_app(a, purge=purge))
        dlg.exec()

    def _toggle_favorite(self, app: DesktopApp, add: bool) -> None:
        if add:
            self.settings.add_favorite(app.desktop_id)
        else:
            self.settings.remove_favorite(app.desktop_id)
        self._sync_views()

    def _remove_favorite_by_id(self, desktop_id: str) -> None:
        self.settings.remove_favorite(desktop_id)
        self._sync_views()

    def _reorder_favorites(self, new_order: list[str]) -> None:
        self.settings.set_favorites_order(new_order)
        self._sync_views()

    def _uninstall_app(self, app: DesktopApp, purge: bool = False) -> None:
        related = self.package_manager.find_related_packages(app)
        if not related:
            QMessageBox.information(
                self,
                "Package Ownership Unknown",
                f"AppHub could not identify an owning Debian package for '{app.name}' "
                f"({app.desktop_file}). It may have been installed manually.",
            )
            return

        dlg = AppRemovalDialog(
            app=app,
            related_packages=related,
            package_manager=self.package_manager,
            cleanup_manager=self.cleanup_manager,
            purge=purge,
            parent=self,
        )
        dlg.removal_succeeded.connect(lambda msg: (self._set_status(msg), self.refresh_applications()))
        dlg.exec()

    def _open_desktop_location(self, app: DesktopApp) -> None:
        folder = str(Path(app.desktop_file).parent)
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def _check_updates_from_dashboard(self) -> None:
        self.navigate_to("updates")
        self.updates_page.check_updates()

    def _on_updates_count(self, count: int) -> None:
        self._updates_count = count
        self._sync_views()

    def _on_running_count(self, count: int) -> None:
        self._running_count = count
        self._sync_views()

    def _on_settings_updated(self) -> None:
        self._configure_auto_refresh()
        self.refresh_applications()

    def _configure_auto_refresh(self) -> None:
        if self.settings.get("system", "auto_refresh", False):
            mins = max(1, int(self.settings.get("system", "refresh_interval_minutes", 15)))
            self._auto_timer.start(mins * 60 * 1000)
        else:
            self._auto_timer.stop()

    def _toggle_sidebar(self) -> None:
        new_visible = not self.sidebar.isVisible()
        self.sidebar.setVisible(new_visible)
        self.topbar.set_sidebar_visible(new_visible)

    def _apply_theme(self) -> None:
        app = QApplication.instance()
        if app is None:
            return
        app.setStyle("Fusion")

        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor("#111318"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#F5F6FA"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#181B22"))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#20242D"))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#1E222B"))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#F5F6FA"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#F5F6FA"))
        palette.setColor(QPalette.ColorRole.Button, QColor("#20242D"))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#F5F6FA"))
        palette.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
        palette.setColor(QPalette.ColorRole.Highlight, QColor("#6C8CFF"))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
        palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#A0A6B5"))
        app.setPalette(palette)

        icons_dir = Path(__file__).resolve().parent.parent / "assets" / "icons"
        QDir.addSearchPath("icons", str(icons_dir))

        qss_path = Path(__file__).resolve().parent.parent / "assets" / "styles" / "dark.qss"
        if qss_path.is_file():
            app.setStyleSheet(qss_path.read_text(encoding="utf-8"))

    def _set_status(self, text: str) -> None:
        self.sb_status.setText(f" {text} ")
