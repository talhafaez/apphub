"""Settings and System Information page."""

import os
from pathlib import Path
import shutil
import subprocess
import uuid
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QIntValidator
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.desktop_entry import DesktopApp
from core.privilege_manager import (
    PrivilegeManager,
    get_current_username,
    interpret_pkexec_exit_code,
    is_running_as_root,
    list_system_users,
)
from core.settings_manager import SettingsManager
from core.system_info import SystemInfo
from ui.widgets.confirmation_dialog import ConfirmationDialog
from ui.widgets.toggle_switch import ToggleSwitch


class SettingsPage(QScrollArea):
    """Application preferences, data management, and genuine system information."""

    settings_changed = pyqtSignal()

    def __init__(
        self,
        settings: SettingsManager,
        sys_info: SystemInfo,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings
        self.sys_info = sys_info
        self._current_apps: list[DesktopApp] = []
        self.setWidgetResizable(True)

        container = QWidget()
        self.setWidget(container)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 18, 24, 24)
        layout.setSpacing(16)

        # Appearance
        app_group = QGroupBox("Appearance")
        app_layout = QVBoxLayout(app_group)
        app_layout.setContentsMargins(16, 18, 16, 14)
        app_layout.setSpacing(0)

        def _make_row_header(title: str, subtitle: str) -> QVBoxLayout:
            col = QVBoxLayout()
            col.setSpacing(3)
            t_lbl = QLabel(title)
            t_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #F5F6FA;")
            s_lbl = QLabel(subtitle)
            s_lbl.setObjectName("MutedText")
            s_lbl.setWordWrap(True)
            col.addWidget(t_lbl)
            col.addWidget(s_lbl)
            return col

        # Row 1: Default Application Layout
        view_row = QWidget()
        view_row_layout = QHBoxLayout(view_row)
        view_row_layout.setContentsMargins(4, 12, 4, 12)
        view_row_layout.setSpacing(16)
        view_row_layout.addLayout(
            _make_row_header(
                "Default Application Layout",
                "Choose whether All Applications, Favorites, and Dashboard open in Grid or List view.",
            ),
            1,
        )
        self.view_combo = QComboBox()
        self.view_combo.addItem("Grid View", "grid")
        self.view_combo.addItem("List View", "list")
        self.view_combo.setMinimumWidth(130)
        cur_view = str(self.settings.get("appearance", "default_view", "grid"))
        view_idx = self.view_combo.findData(cur_view)
        if view_idx >= 0:
            self.view_combo.setCurrentIndex(view_idx)
        self.view_combo.currentIndexChanged.connect(self._on_default_view_changed)
        view_row_layout.addWidget(self.view_combo, 0, Qt.AlignmentFlag.AlignVCenter)
        app_layout.addWidget(view_row)

        app_div_2 = QFrame()
        app_div_2.setObjectName("SettingDivider")
        app_layout.addWidget(app_div_2)

        # Row 3: Show Category Badges
        badge_row = QWidget()
        badge_row_layout = QHBoxLayout(badge_row)
        badge_row_layout.setContentsMargins(4, 12, 4, 12)
        badge_row_layout.setSpacing(16)
        badge_row_layout.addLayout(
            _make_row_header(
                "Show Category Badges",
                "Display category pill tags on application cards for quick visual grouping.",
            ),
            1,
        )
        self.chk_category_badge = ToggleSwitch()
        self.chk_category_badge.setChecked(bool(self.settings.get("appearance", "show_category_badge", True)))
        self.chk_category_badge.toggled.connect(self._on_category_badge_changed)
        badge_row_layout.addWidget(self.chk_category_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        app_layout.addWidget(badge_row)

        layout.addWidget(app_group)

        # Launcher behavior
        launch_group = QGroupBox("Launcher Preferences")
        launch_layout = QVBoxLayout(launch_group)
        launch_layout.setContentsMargins(16, 18, 16, 14)
        launch_layout.setSpacing(0)

        launcher_rows = [
            (
                "chk_dashboard",
                "start_on_dashboard",
                "Start on Dashboard",
                "Open the overview dashboard automatically when AppHub launches.",
                True,
            ),
            (
                "chk_desc",
                "show_descriptions",
                "Show Application Descriptions",
                "Display summary text from .desktop entries on application cards.",
                True,
            ),
            (
                "chk_hidden",
                "show_hidden",
                "Show Hidden Applications",
                "Include system helpers and entries marked NoDisplay or Hidden.",
                False,
            ),
            (
                "chk_recent",
                "enable_recent",
                "Track Recently Launched Apps",
                "Record local launch timestamps and counts for quick access.",
                True,
            ),
            (
                "chk_fav",
                "enable_favorites",
                "Enable Favorites",
                "Pin starred applications to the Dashboard and Favorites view.",
                True,
            ),
        ]

        self._launcher_checks: dict[str, tuple[QCheckBox, bool]] = {}
        for idx, (attr_name, key, title, subtitle, default_val) in enumerate(launcher_rows):
            row_widget = QWidget()
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(4, 12, 4, 12)
            row_layout.setSpacing(16)

            text_col = QVBoxLayout()
            text_col.setSpacing(3)
            title_lbl = QLabel(title)
            title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #F5F6FA;")
            sub_lbl = QLabel(subtitle)
            sub_lbl.setObjectName("MutedText")
            sub_lbl.setWordWrap(True)
            text_col.addWidget(title_lbl)
            text_col.addWidget(sub_lbl)
            row_layout.addLayout(text_col, 1)

            toggle = ToggleSwitch()
            toggle.setChecked(bool(self.settings.get("launcher", key, default_val)))
            toggle.toggled.connect(lambda v, k=key: self._set_launcher(k, v))
            row_layout.addWidget(toggle, 0, Qt.AlignmentFlag.AlignVCenter)

            setattr(self, attr_name, toggle)
            self._launcher_checks[key] = (toggle, default_val)
            launch_layout.addWidget(row_widget)

            if idx < len(launcher_rows) - 1:
                divider = QFrame()
                divider.setObjectName("SettingDivider")
                launch_layout.addWidget(divider)

        layout.addWidget(launch_group)

        # System Refresh
        sys_group = QGroupBox("System & Refresh")
        sys_layout = QVBoxLayout(sys_group)
        sys_layout.setContentsMargins(16, 18, 16, 14)
        sys_layout.setSpacing(0)

        auto_enabled = bool(self.settings.get("system", "auto_refresh", False))

        # Row 1: Automatic Refresh toggle
        auto_row = QWidget()
        auto_row_layout = QHBoxLayout(auto_row)
        auto_row_layout.setContentsMargins(4, 12, 4, 12)
        auto_row_layout.setSpacing(16)

        auto_text = QVBoxLayout()
        auto_text.setSpacing(3)
        auto_title = QLabel("Automatic Application Refresh")
        auto_title.setStyleSheet("font-size: 13px; font-weight: 600; color: #F5F6FA;")
        auto_sub = QLabel("Periodically rescan installed .desktop entries and running processes in the background.")
        auto_sub.setObjectName("MutedText")
        auto_sub.setWordWrap(True)
        auto_text.addWidget(auto_title)
        auto_text.addWidget(auto_sub)
        auto_row_layout.addLayout(auto_text, 1)

        self.chk_auto_refresh = ToggleSwitch()
        self.chk_auto_refresh.setChecked(auto_enabled)
        self.chk_auto_refresh.toggled.connect(self._on_auto_refresh_changed)
        auto_row_layout.addWidget(self.chk_auto_refresh, 0, Qt.AlignmentFlag.AlignVCenter)
        sys_layout.addWidget(auto_row)

        sys_divider = QFrame()
        sys_divider.setObjectName("SettingDivider")
        sys_layout.addWidget(sys_divider)

        # Row 2: Refresh Interval
        interval_row = QWidget()
        interval_row_layout = QHBoxLayout(interval_row)
        interval_row_layout.setContentsMargins(4, 12, 4, 12)
        interval_row_layout.setSpacing(16)

        interval_text = QVBoxLayout()
        interval_text.setSpacing(3)
        interval_title = QLabel("Refresh Interval")
        interval_title.setStyleSheet("font-size: 13px; font-weight: 600; color: #F5F6FA;")
        interval_sub = QLabel("How often AppHub rescans the system when automatic refresh is enabled.")
        interval_sub.setObjectName("MutedText")
        interval_sub.setWordWrap(True)
        interval_text.addWidget(interval_title)
        interval_text.addWidget(interval_sub)
        interval_row_layout.addLayout(interval_text, 1)

        interval_ctrl = QHBoxLayout()
        interval_ctrl.setSpacing(8)

        self.interval_input = QLineEdit()
        self.interval_input.setValidator(QIntValidator(1, 1440, self))
        self.interval_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.interval_input.setFixedWidth(72)
        self.interval_input.setPlaceholderText("15")
        self.interval_input.setEnabled(auto_enabled)
        self.interval_input.setText(str(int(self.settings.get("system", "refresh_interval_minutes", 15))))
        self.interval_input.textChanged.connect(self._on_interval_text_changed)
        self.interval_input.editingFinished.connect(self._on_interval_finished)
        interval_ctrl.addWidget(self.interval_input)

        unit_lbl = QLabel("minutes")
        unit_lbl.setObjectName("MutedText")
        interval_ctrl.addWidget(unit_lbl)

        interval_row_layout.addLayout(interval_ctrl, 0)
        sys_layout.addWidget(interval_row)

        layout.addWidget(sys_group)

        # Privilege & User Access
        priv_group = QGroupBox("Privilege & User Access")
        priv_layout = QVBoxLayout(priv_group)
        priv_layout.setContentsMargins(16, 18, 16, 14)
        priv_layout.setSpacing(12)

        is_root = is_running_as_root()
        current_user = get_current_username()
        display_user = "root" if is_root else current_user

        # Current User card
        user_card = QFrame()
        user_card.setObjectName("Card")
        user_card_layout = QHBoxLayout(user_card)
        user_card_layout.setContentsMargins(14, 12, 14, 12)
        user_card_layout.setSpacing(12)

        avatar_lbl = QLabel(display_user[0].upper() if display_user else "U")
        avatar_lbl.setFixedSize(38, 38)
        avatar_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar_bg = "rgba(242, 184, 75, 0.18)" if is_root else "rgba(108, 140, 255, 0.18)"
        avatar_fg = "#F2B84B" if is_root else "#6C8CFF"
        avatar_lbl.setStyleSheet(
            f"font-size: 15px; font-weight: 700; color: {avatar_fg}; "
            f"background-color: {avatar_bg}; border-radius: 19px;"
        )
        user_card_layout.addWidget(avatar_lbl)

        user_info_col = QVBoxLayout()
        user_info_col.setSpacing(2)
        cur_lbl = QLabel("Current User")
        cur_lbl.setObjectName("MutedText")
        name_lbl = QLabel(display_user)
        name_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #F5F6FA;")
        user_info_col.addWidget(cur_lbl)
        user_info_col.addWidget(name_lbl)
        user_card_layout.addLayout(user_info_col, 1)

        role_text = "Root Privileges" if is_root else "User Privileges"
        role_fg = "#F2B84B" if is_root else "#36C98F"
        role_bg = "rgba(242, 184, 75, 0.14)" if is_root else "rgba(54, 201, 143, 0.14)"
        role_badge = QLabel(f"● {role_text}")
        role_badge.setStyleSheet(
            f"font-size: 12px; font-weight: 600; color: {role_fg}; "
            f"background-color: {role_bg}; border-radius: 8px; padding: 4px 10px;"
        )
        user_card_layout.addWidget(role_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        priv_layout.addWidget(user_card)

        priv_div = QFrame()
        priv_div.setObjectName("SettingDivider")
        priv_layout.addWidget(priv_div)

        # Switch User row
        switch_row = QWidget()
        switch_row_layout = QHBoxLayout(switch_row)
        switch_row_layout.setContentsMargins(4, 6, 4, 6)
        switch_row_layout.setSpacing(14)

        switch_row_layout.addLayout(
            _make_row_header(
                "Switch User",
                "Relaunch AppHub as root for whole-system access, or as a specific user for user-scoped access.",
            ),
            1,
        )

        self.user_switch_combo = QComboBox()
        self.user_switch_combo.setMinimumWidth(140)
        for uname in list_system_users():
            self.user_switch_combo.addItem(uname, uname)
        cur_idx = self.user_switch_combo.findData(display_user)
        if cur_idx >= 0:
            self.user_switch_combo.setCurrentIndex(cur_idx)
        switch_row_layout.addWidget(self.user_switch_combo, 0, Qt.AlignmentFlag.AlignVCenter)

        self.switch_user_btn = QPushButton("Switch User")
        self.switch_user_btn.setObjectName("WarningButton")
        self.switch_user_btn.clicked.connect(self._on_switch_user_access)
        switch_row_layout.addWidget(self.switch_user_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        priv_layout.addWidget(switch_row)
        layout.addWidget(priv_group)

        # Data Management
        data_group = QGroupBox("Data Management")
        data_row = QHBoxLayout(data_group)

        btn_clear_rec = QPushButton("Clear Recent History")
        btn_clear_rec.clicked.connect(self._clear_recent)
        btn_reset = QPushButton("Reset Preferences")
        btn_reset.setObjectName("DangerButton")
        btn_reset.clicked.connect(self._reset_prefs)

        data_row.addWidget(btn_clear_rec)
        data_row.addWidget(btn_reset)
        data_row.addStretch()
        layout.addWidget(data_group)
        layout.addStretch()

    def set_discovered_apps(self, apps: list[DesktopApp]) -> None:
        self._current_apps = apps

    def _on_default_view_changed(self) -> None:
        view = self.view_combo.currentData() or "grid"
        self.settings.set("appearance", "default_view", view)
        self.settings_changed.emit()

    def _on_category_badge_changed(self, val: bool) -> None:
        self.settings.set("appearance", "show_category_badge", val)
        self.settings_changed.emit()

    def _set_launcher(self, key: str, val: bool) -> None:
        self.settings.set("launcher", key, val)
        self.settings_changed.emit()

    def _on_auto_refresh_changed(self, val: bool) -> None:
        self.interval_input.setEnabled(val)
        self.settings.set("system", "auto_refresh", val)
        self.settings_changed.emit()

    def _on_interval_text_changed(self, text: str) -> None:
        if not text.isdigit():
            return
        val = int(text)
        if 1 <= val <= 1440:
            self.settings.set("system", "refresh_interval_minutes", val)
            self.settings_changed.emit()

    def _on_interval_finished(self) -> None:
        text = self.interval_input.text().strip()
        if not text or not text.isdigit():
            fallback = int(self.settings.get("system", "refresh_interval_minutes", 15))
            self.interval_input.blockSignals(True)
            self.interval_input.setText(str(fallback))
            self.interval_input.blockSignals(False)
            return
        val = max(1, min(1440, int(text)))
        if str(val) != text:
            self.interval_input.blockSignals(True)
            self.interval_input.setText(str(val))
            self.interval_input.blockSignals(False)
        self.settings.set("system", "refresh_interval_minutes", val)
        self.settings_changed.emit()

    def _reload_widgets_from_settings(self) -> None:
        widgets = [
            self.view_combo,
            self.chk_category_badge,
            self.chk_auto_refresh,
            self.interval_input,
        ] + [chk for chk, _ in self._launcher_checks.values()]
        for w in widgets:
            w.blockSignals(True)

        view_idx = self.view_combo.findData(str(self.settings.get("appearance", "default_view", "grid")))
        if view_idx >= 0:
            self.view_combo.setCurrentIndex(view_idx)
        self.chk_category_badge.setChecked(bool(self.settings.get("appearance", "show_category_badge", True)))
        for key, (chk, default_val) in self._launcher_checks.items():
            chk.setChecked(bool(self.settings.get("launcher", key, default_val)))
        auto_enabled = bool(self.settings.get("system", "auto_refresh", False))
        self.chk_auto_refresh.setChecked(auto_enabled)
        self.interval_input.setEnabled(auto_enabled)
        self.interval_input.setText(str(int(self.settings.get("system", "refresh_interval_minutes", 15))))

        for w in widgets:
            w.blockSignals(False)

    def _clear_recent(self) -> None:
        self.settings.clear_recent_history()
        self.settings_changed.emit()
        QMessageBox.information(self, "Cleared", "Recent application history has been cleared.")

    def _reset_prefs(self) -> None:
        dlg = ConfirmationDialog(
            "Reset Preferences",
            "Reset all AppHub settings to their default values?",
            confirm_text="Reset",
            danger=True,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.settings.reset_preferences()
            self._reload_widgets_from_settings()
            self.settings_changed.emit()
            QMessageBox.information(self, "Reset", "Preferences have been reset.")

    def _on_switch_user_access(self) -> None:
        target_user = self.user_switch_combo.currentData()
        current_user = get_current_username()
        if not target_user or target_user == current_user:
            QMessageBox.information(
                self,
                "Already Active",
                f"AppHub is already running as '{current_user}'. Select a different account to switch.",
            )
            return

        is_target_root = target_user == "root"
        dlg = ConfirmationDialog(
            f"Relaunch AppHub as {target_user}",
            f"Switch privilege level from '{current_user}' to '{target_user}' and relaunch AppHub?",
            details=(
                "Relaunching as root grants whole-system access to all applications, processes, and "
                "system directories."
                if is_target_root
                else f"Relaunching as '{target_user}' drops privileges to that user's level, scoping "
                "applications, history, and processes to that user."
            ),
            confirm_text=f"Relaunch as {target_user}",
            danger=is_target_root,
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        main_script = str(Path(__file__).resolve().parent.parent / "main.py")
        ready_path = Path(f"/tmp/apphub_switch_{os.getpid()}_{uuid.uuid4().hex[:8]}.ready")
        if ready_path.exists():
            try:
                ready_path.unlink()
            except OSError:
                pass

        # Allow target user to connect to the current X11/XWayland display when available
        xhost_path = shutil.which("xhost")
        if xhost_path and os.environ.get("DISPLAY"):
            try:
                subprocess.run(
                    [xhost_path, f"+SI:localuser:{target_user}"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass

        try:
            cmd = PrivilegeManager().build_relaunch_as_user_command(
                target_user, main_script, ready_file=str(ready_path)
            )
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
                shell=False,
            )
        except (ValueError, RuntimeError, OSError) as exc:
            QMessageBox.critical(self, "Cannot Switch User", str(exc))
            return

        self.switch_user_btn.setEnabled(False)
        self.switch_user_btn.setText("Switching...")
        self._watch_switch_process(proc, ready_path, target_user, elapsed_ms=0)

    def _watch_switch_process(
        self,
        proc: subprocess.Popen,
        ready_path: Path,
        target_user: str,
        elapsed_ms: int,
    ) -> None:
        if ready_path.exists():
            try:
                ready_path.unlink()
            except OSError:
                pass
            app = QApplication.instance()
            if app is not None:
                app.quit()
            return

        ret = proc.poll()
        if ret is not None:
            self.switch_user_btn.setEnabled(True)
            self.switch_user_btn.setText("Switch User")
            err_out = ""
            if proc.stderr:
                try:
                    err_out = proc.stderr.read().strip()
                except OSError:
                    pass
            pk_msg = interpret_pkexec_exit_code(ret)
            msg = pk_msg or err_out or f"Relaunch as '{target_user}' exited with code {ret}."
            QMessageBox.warning(self, "User Switch Failed", msg)
            return

        if elapsed_ms >= 60000:
            self.switch_user_btn.setEnabled(True)
            self.switch_user_btn.setText("Switch User")
            QMessageBox.warning(
                self,
                "Switch Timeout",
                f"Timed out waiting for AppHub to start as '{target_user}'.",
            )
            return

        QTimer.singleShot(
            200,
            lambda: self._watch_switch_process(proc, ready_path, target_user, elapsed_ms + 200),
        )
