"""Installed Packages & Uninstallation / Purge Management page."""

from PyQt6.QtCore import Qt, QThreadPool, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.cleanup_manager import CleanupManager
from core.dpkg_manager import InstalledPackage
from core.package_manager import PackageManager
from ui.details_dialog import LeftoverCleanupDialog
from ui.progress_dialog import PackageOperationDialog
from ui.widgets.confirmation_dialog import ConfirmationDialog
from ui.workers import FunctionWorker


class UninstallPage(QWidget):
    """Manage all installed Debian packages with Uninstall, Purge, and Leftover Scan."""

    packages_changed = pyqtSignal()
    status_message = pyqtSignal(str)

    def __init__(
        self,
        package_manager: PackageManager,
        cleanup_manager: CleanupManager,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.pm = package_manager
        self.cleanup_manager = cleanup_manager
        self.pool = QThreadPool.globalInstance()
        self._all_packages: list[InstalledPackage] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)

        header_row = QHBoxLayout()
        title = QLabel("Installed Packages (DPKG)")
        title.setObjectName("SectionTitle")
        header_row.addWidget(title)
        header_row.addStretch()

        refresh_btn = QPushButton("↻ Reload Packages")
        refresh_btn.clicked.connect(self.refresh_packages)
        header_row.addWidget(refresh_btn)
        layout.addLayout(header_row)

        sub = QLabel(
            "Standard Removal removes the package binary while preserving system configuration files. "
            "Complete Removal (Purge) removes both the package and its system-level configuration files, "
            "and lets you optionally scan for leftover user data."
        )
        sub.setObjectName("MutedText")
        sub.setWordWrap(True)
        layout.addWidget(sub)

        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter installed packages by name or description...")
        self.filter_input.textChanged.connect(self._render_table)
        layout.addWidget(self.filter_input)

        self.count_label = QLabel("Loading installed packages...")
        self.count_label.setObjectName("MutedText")
        layout.addWidget(self.count_label)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Package", "Version", "Size", "Summary", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setMinimumSectionSize(64)
        self.table.verticalHeader().setDefaultSectionSize(64)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)

    def refresh_packages(self) -> None:
        if not self.pm.dpkg.is_available():
            self.count_label.setText("DPKG is not available on this system.")
            return
        self.count_label.setText("Querying DPKG database...")
        worker = FunctionWorker(self.pm.list_installed)
        worker.signals.finished.connect(self._on_loaded)
        worker.signals.error.connect(lambda err: self.count_label.setText(f"Failed: {err}"))
        self.pool.start(worker)

    def _on_loaded(self, packages: list[InstalledPackage]) -> None:
        self._all_packages = packages
        self._render_table()

    def _render_table(self) -> None:
        q = self.filter_input.text().strip().lower()
        filtered = (
            [p for p in self._all_packages if q in p.name.lower() or q in p.summary.lower()]
            if q
            else self._all_packages
        )
        # Cap visible rows to 300 at once for snappy table rendering when unfiltered
        shown = filtered[:300]
        self.count_label.setText(
            f"Showing {len(shown)} of {len(filtered)} matching installed package(s) "
            f"(Total: {len(self._all_packages)})"
        )

        self.table.setRowCount(len(shown))
        for row, pkg in enumerate(shown):
            self.table.setItem(row, 0, QTableWidgetItem(pkg.name))
            self.table.setItem(row, 1, QTableWidgetItem(pkg.version))
            size_str = f"{pkg.installed_size_kb / 1024:.1f} MB" if pkg.installed_size_kb >= 1024 else f"{pkg.installed_size_kb} KB"
            self.table.setItem(row, 2, QTableWidgetItem(size_str))
            self.table.setItem(row, 3, QTableWidgetItem(pkg.summary))

            self.table.setRowHeight(row, 64)
            actions_widget = QWidget()
            actions_widget.setObjectName("CellActions")
            act_layout = QHBoxLayout(actions_widget)
            act_layout.setContentsMargins(14, 0, 14, 0)
            act_layout.setSpacing(16)
            act_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

            rem_btn = QPushButton("Uninstall")
            rem_btn.setObjectName("WarningButton")
            rem_btn.setFixedHeight(34)
            rem_btn.setMinimumWidth(94)
            rem_btn.clicked.connect(lambda _c=False, p=pkg.name: self.remove_package(p, purge=False))
            act_layout.addWidget(rem_btn, 0, Qt.AlignmentFlag.AlignVCenter)

            purge_btn = QPushButton("Purge")
            purge_btn.setObjectName("DangerButton")
            purge_btn.setFixedHeight(34)
            purge_btn.setMinimumWidth(82)
            purge_btn.clicked.connect(lambda _c=False, p=pkg.name: self.remove_package(p, purge=True))
            act_layout.addWidget(purge_btn, 0, Qt.AlignmentFlag.AlignVCenter)

            actions_widget.setMinimumWidth(actions_widget.sizeHint().width())
            self.table.setCellWidget(row, 4, actions_widget)

        self.table.resizeColumnToContents(4)

    def remove_package(self, package_name: str, purge: bool = False) -> None:
        action_label = "Complete Removal (Purge)" if purge else "Standard Uninstall"
        explanation = (
            f"This will run 'apt-get purge {package_name}', removing the package and its system-level "
            "configuration files in /etc."
            if purge
            else f"This will run 'apt-get remove {package_name}', removing the installed package while "
            "keeping configuration files."
        )
        confirm = ConfirmationDialog(
            f"{action_label} — {package_name}",
            f"Are you sure you want to remove '{package_name}'?",
            details=explanation + "\nAPT will handle dependencies safely.",
            confirm_text="Purge Package" if purge else "Uninstall",
            danger=True,
            parent=self,
        )
        if confirm.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            cmd = self.pm.build_remove_command(package_name, purge=purge)
        except (ValueError, RuntimeError) as exc:
            QMessageBox.critical(self, "Cannot Remove", str(exc))
            return

        prog = PackageOperationDialog(f"{action_label}: {package_name}", package_name, cmd, parent=self)
        prog.operation_completed.connect(
            lambda ok, msg, pkg=package_name, is_purge=purge: self._after_removal(ok, msg, pkg, is_purge)
        )
        prog.start()
        prog.exec()

    def _after_removal(self, success: bool, message: str, package_name: str, was_purge: bool) -> None:
        self.status_message.emit(message)
        if not success:
            return
        self.packages_changed.emit()
        self.refresh_packages()

        if was_purge:
            candidates = self.cleanup_manager.scan_leftovers(package_name=package_name)
            if candidates:
                ask = ConfirmationDialog(
                    "Scan Leftover Files?",
                    f"'{package_name}' was purged. AppHub found {len(candidates)} candidate leftover item(s). "
                    "Would you like to review them?",
                    confirm_text="Review Leftovers",
                    cancel_text="Skip",
                    parent=self,
                )
                if ask.exec() == QDialog.DialogCode.Accepted:
                    dlg = LeftoverCleanupDialog(package_name, candidates, self.cleanup_manager, parent=self)
                    dlg.exec()
