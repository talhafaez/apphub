"""Application details dialog and safe leftover file cleanup dialog."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.cleanup_manager import CleanupManager, LeftoverCandidate, format_size
from core.desktop_entry import DesktopApp
from core.dpkg_manager import InstalledPackage
from core.package_manager import PackageManager
from ui.icon_helper import resolve_app_icon
from ui.progress_dialog import PackageOperationDialog
from ui.widgets.confirmation_dialog import ConfirmationDialog


class LeftoverCleanupDialog(QDialog):
    """Displays candidate leftover files for explicit user review and safe deletion."""

    def __init__(
        self,
        app_label: str,
        candidates: list[LeftoverCandidate],
        cleanup_manager: CleanupManager,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Leftover File Scanner — {app_label}")
        self.setMinimumSize(700, 440)
        self.cleanup_manager = cleanup_manager
        self.candidates = candidates

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        title = QLabel(f"Leftover File Scan Results for {app_label}")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        note = QLabel(
            "Only application-specific paths are listed. Items marked 'Review Required' are system-level "
            "or uncertain paths and are unchecked by default. Shared libraries and home/base directories "
            "are strictly protected."
        )
        note.setObjectName("MutedText")
        note.setWordWrap(True)
        layout.addWidget(note)

        self.skip_user_chk = QCheckBox("Skip user data deletion (~/.config, ~/.cache, ~/.local/share)")
        self.skip_user_chk.stateChanged.connect(self._on_skip_user_toggled)
        layout.addWidget(self.skip_user_chk)

        self.table = QTableWidget(len(candidates), 5)
        self.table.setHorizontalHeaderLabels(["Delete", "Path", "Type", "Size", "Status / Scope"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        for row, item in enumerate(candidates):
            chk_item = QTableWidgetItem()
            chk_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            # Only pre-check safe user-level items that do not require review
            checked = (item.scope == "user") and (not item.review_required)
            chk_item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.table.setItem(row, 0, chk_item)

            self.table.setItem(row, 1, QTableWidgetItem(item.path))
            self.table.setItem(row, 2, QTableWidgetItem(item.item_type.capitalize()))
            self.table.setItem(row, 3, QTableWidgetItem(format_size(item.size_bytes)))
            status = "Review Required (System)" if item.review_required else f"User ({item.reason})"
            self.table.setItem(row, 4, QTableWidgetItem(status))

        layout.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("Close")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        self.delete_btn = QPushButton("Delete Selected Items")
        self.delete_btn.setObjectName("DangerButton")
        self.delete_btn.setEnabled(len(candidates) > 0)
        self.delete_btn.clicked.connect(self._on_delete)
        btn_row.addWidget(self.delete_btn)
        layout.addLayout(btn_row)

    def _on_skip_user_toggled(self) -> None:
        skip = self.skip_user_chk.isChecked()
        for row, item in enumerate(self.candidates):
            if item.scope == "user":
                cell = self.table.item(row, 0)
                if cell:
                    cell.setCheckState(Qt.CheckState.Unchecked if skip else Qt.CheckState.Checked)

    def _on_delete(self) -> None:
        selected_paths: list[str] = []
        for row, item in enumerate(self.candidates):
            cell = self.table.item(row, 0)
            if cell and cell.checkState() == Qt.CheckState.Checked:
                selected_paths.append(item.path)

        if not selected_paths:
            QMessageBox.information(self, "Nothing Selected", "No items were selected for deletion.")
            return

        confirm = ConfirmationDialog(
            "Confirm Leftover Deletion",
            f"Permanently delete {len(selected_paths)} selected item(s)?",
            details="\n".join(selected_paths[:10]) + ("\n..." if len(selected_paths) > 10 else ""),
            confirm_text="Delete Selected",
            danger=True,
            parent=self,
        )
        if confirm.exec() != QDialog.DialogCode.Accepted:
            return

        deleted, failed = self.cleanup_manager.delete_confirmed_paths(selected_paths)
        summary = f"Deleted {len(deleted)} item(s)."
        if failed:
            fail_lines = "\n".join(f"• {p}: {err}" for p, err in failed)
            summary += f"\n\nCould not delete {len(failed)} item(s):\n{fail_lines}"
        QMessageBox.information(self, "Cleanup Summary", summary)
        self.accept()


class AppDetailsDialog(QDialog):
    """Detailed view for a DesktopApp with launch, favorite, uninstall, purge, and scan actions."""

    launch_requested = pyqtSignal(object)
    favorite_toggled = pyqtSignal(object, bool)
    uninstall_requested = pyqtSignal(object, bool)  # app, purge

    def __init__(
        self,
        app: DesktopApp,
        is_favorite: bool,
        launch_count: int,
        last_launched: str,
        cleanup_manager: CleanupManager,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.app = app
        self.is_favorite = is_favorite
        self.cleanup_manager = cleanup_manager

        self.setWindowTitle(f"{app.name} — Details")
        self.setMinimumWidth(560)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(16)

        # Header
        header = QHBoxLayout()
        header.setSpacing(16)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(resolve_app_icon(app.icon).pixmap(64, 64))
        icon_lbl.setFixedSize(68, 68)
        header.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        name_lbl = QLabel(app.name)
        name_lbl.setObjectName("PageTitle")
        desc_lbl = QLabel(app.comment or app.generic_name or "No description provided.")
        desc_lbl.setObjectName("MutedText")
        desc_lbl.setWordWrap(True)
        title_col.addWidget(name_lbl)
        title_col.addWidget(desc_lbl)
        header.addLayout(title_col, 1)
        layout.addLayout(header)

        # Metadata form
        form = QFormLayout()
        form.setSpacing(8)
        form.addRow("Package Name:", QLabel(app.package_name or "Undetermined (not owned by DPKG)"))
        form.addRow("Version:", QLabel(app.version or "Undetermined"))
        form.addRow("Install Source:", QLabel(app.install_source or "Undetermined"))
        form.addRow("Categories:", QLabel(", ".join(app.categories) if app.categories else app.primary_category))
        form.addRow("Desktop Entry:", QLabel(app.desktop_file))
        form.addRow("Executable:", QLabel(app.exec_cmd))
        form.addRow("Launch Count:", QLabel(str(launch_count)))
        form.addRow("Last Launched:", QLabel(last_launched or "Never"))
        layout.addLayout(form)

        # Actions
        action_row = QHBoxLayout()
        launch_btn = QPushButton("▶ Launch")
        launch_btn.setObjectName("PrimaryButton")
        launch_btn.clicked.connect(lambda: self.launch_requested.emit(self.app))
        action_row.addWidget(launch_btn)

        self.fav_btn = QPushButton("Remove Favorite" if is_favorite else "Add to Favorites")
        self.fav_btn.clicked.connect(self._toggle_fav)
        action_row.addWidget(self.fav_btn)

        scan_btn = QPushButton("Scan Leftover Files")
        scan_btn.clicked.connect(self._scan_leftovers)
        action_row.addWidget(scan_btn)
        layout.addLayout(action_row)

        pkg_row = QHBoxLayout()
        if app.package_name:
            uninst_btn = QPushButton("Uninstall Package")
            uninst_btn.setObjectName("WarningButton")
            uninst_btn.clicked.connect(lambda: self.uninstall_requested.emit(self.app, False))
            pkg_row.addWidget(uninst_btn)

            purge_btn = QPushButton("Complete Removal (Purge)")
            purge_btn.setObjectName("DangerButton")
            purge_btn.clicked.connect(lambda: self.uninstall_requested.emit(self.app, True))
            pkg_row.addWidget(purge_btn)
        else:
            no_pkg = QLabel("Uninstall via APT is unavailable because DPKG package ownership could not be determined.")
            no_pkg.setObjectName("MutedText")
            no_pkg.setWordWrap(True)
            pkg_row.addWidget(no_pkg)

        pkg_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        pkg_row.addWidget(close_btn)
        layout.addLayout(pkg_row)

    def _toggle_fav(self) -> None:
        self.is_favorite = not self.is_favorite
        self.fav_btn.setText("Remove Favorite" if self.is_favorite else "Add to Favorites")
        self.favorite_toggled.emit(self.app, self.is_favorite)

    def _scan_leftovers(self) -> None:
        candidates = self.cleanup_manager.scan_leftovers(
            app_name=self.app.name,
            package_name=self.app.package_name,
            executable_name=self.app.executable_name,
            desktop_file=self.app.desktop_file,
        )
        if not candidates:
            QMessageBox.information(
                self,
                "Leftover Scan",
                f"No application-specific leftover files were found for {self.app.name}.",
            )
            return
        dlg = LeftoverCleanupDialog(self.app.name, candidates, self.cleanup_manager, parent=self)
        dlg.exec()


class AppRemovalDialog(QDialog):
    """Dedicated popup window for uninstalling or purging an application's DPKG packages."""

    removal_succeeded = pyqtSignal(str)

    def __init__(
        self,
        app: DesktopApp,
        related_packages: list[InstalledPackage],
        package_manager: PackageManager,
        cleanup_manager: CleanupManager,
        purge: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.app = app
        self.related_packages = related_packages
        self.pm = package_manager
        self.cleanup_manager = cleanup_manager
        self._purge = purge

        mode_name = "Complete Removal (Purge)" if purge else "Standard Uninstall"
        self.setWindowTitle(f"{mode_name} — {app.name}")
        self.setMinimumSize(640, 420)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        # Header
        header = QHBoxLayout()
        header.setSpacing(14)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(resolve_app_icon(app.icon).pixmap(48, 48))
        icon_lbl.setFixedSize(52, 52)
        header.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_lbl = QLabel(f"{mode_name}: {app.name}")
        title_lbl.setObjectName("SectionTitle")
        desc_lbl = QLabel(
            "Removes the selected package(s) and their system-level configuration files (/etc), "
            "with an optional leftover user-data scan afterward."
            if purge
            else "Removes the selected package(s) while preserving system configuration files."
        )
        desc_lbl.setObjectName("MutedText")
        desc_lbl.setWordWrap(True)
        title_col.addWidget(title_lbl)
        title_col.addWidget(desc_lbl)
        header.addLayout(title_col, 1)
        layout.addLayout(header)

        # Mode switch checkboxes / buttons
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Removal Mode:"))
        self.mode_remove_chk = QCheckBox("Uninstall (Keep Config)")
        self.mode_purge_chk = QCheckBox("Purge (Remove Config + Scan Leftovers)")
        self.mode_remove_chk.setChecked(not purge)
        self.mode_purge_chk.setChecked(purge)
        self.mode_remove_chk.toggled.connect(lambda checked: self._sync_mode(not checked))
        self.mode_purge_chk.toggled.connect(lambda checked: self._sync_mode(checked))
        mode_row.addWidget(self.mode_remove_chk)
        mode_row.addWidget(self.mode_purge_chk)
        mode_row.addStretch()
        layout.addLayout(mode_row)

        # Relevant packages table (primary package auto-selected)
        pkg_lbl = QLabel("Relevant Installed DPKG Packages (primary package is automatically selected):")
        pkg_lbl.setObjectName("MutedText")
        layout.addWidget(pkg_lbl)

        self.table = QTableWidget(len(related_packages), 4)
        self.table.setHorizontalHeaderLabels(["Select", "Package Name", "Version", "Summary"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        for row, pkg in enumerate(related_packages):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            is_primary = bool(app.package_name and pkg.name == app.package_name) or (row == 0 and not app.package_name)
            chk.setCheckState(Qt.CheckState.Checked if is_primary else Qt.CheckState.Unchecked)
            self.table.setItem(row, 0, chk)
            self.table.setItem(row, 1, QTableWidgetItem(pkg.name))
            self.table.setItem(row, 2, QTableWidgetItem(pkg.version))
            self.table.setItem(row, 3, QTableWidgetItem(pkg.summary))

        layout.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        self.confirm_btn = QPushButton("Purge Selected" if purge else "Uninstall Selected")
        self.confirm_btn.setObjectName("DangerButton" if purge else "WarningButton")
        self.confirm_btn.setEnabled(len(related_packages) > 0)
        self.confirm_btn.clicked.connect(self._execute_removal)
        btn_row.addWidget(self.confirm_btn)
        layout.addLayout(btn_row)

    def _sync_mode(self, purge: bool) -> None:
        self._purge = purge
        self.mode_remove_chk.blockSignals(True)
        self.mode_purge_chk.blockSignals(True)
        self.mode_remove_chk.setChecked(not purge)
        self.mode_purge_chk.setChecked(purge)
        self.mode_remove_chk.blockSignals(False)
        self.mode_purge_chk.blockSignals(False)
        self.confirm_btn.setText("Purge Selected" if purge else "Uninstall Selected")
        self.confirm_btn.setObjectName("DangerButton" if purge else "WarningButton")
        self.confirm_btn.style().unpolish(self.confirm_btn)
        self.confirm_btn.style().polish(self.confirm_btn)

    def _execute_removal(self) -> None:
        selected: list[str] = []
        for row, pkg in enumerate(self.related_packages):
            item = self.table.item(row, 0)
            if item and item.checkState() == Qt.CheckState.Checked:
                selected.append(pkg.name)

        if not selected:
            QMessageBox.information(self, "No Packages Selected", "Select at least one package to remove.")
            return

        action_label = "Purge" if self._purge else "Uninstall"
        confirm = ConfirmationDialog(
            f"Confirm {action_label}",
            f"{action_label} {len(selected)} selected package(s) for {self.app.name}?",
            details=", ".join(selected),
            confirm_text=f"{action_label} Package(s)",
            danger=True,
            parent=self,
        )
        if confirm.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            cmd = self.pm.build_remove_command(selected, purge=self._purge)
        except (ValueError, RuntimeError) as exc:
            QMessageBox.critical(self, "Cannot Remove", str(exc))
            return

        prog = PackageOperationDialog(
            f"{action_label}: {self.app.name}",
            ", ".join(selected),
            cmd,
            parent=self,
        )
        prog.start()
        prog.exec()

        if not prog.succeeded:
            return

        if self._purge:
            candidates = self.cleanup_manager.scan_leftovers(
                app_name=self.app.name,
                package_name=selected[0],
                executable_name=self.app.executable_name,
                desktop_file=self.app.desktop_file,
            )
            if candidates:
                ask = ConfirmationDialog(
                    "Scan Leftover Files?",
                    f"Found {len(candidates)} candidate leftover item(s) for {self.app.name}. Review and clean up?",
                    confirm_text="Review Leftovers",
                    cancel_text="Skip",
                    parent=self,
                )
                if ask.exec() == QDialog.DialogCode.Accepted:
                    dlg = LeftoverCleanupDialog(self.app.name, candidates, self.cleanup_manager, parent=self)
                    dlg.exec()

        self.removal_succeeded.emit(f"{action_label} completed for {self.app.name}.")
        self.accept()
