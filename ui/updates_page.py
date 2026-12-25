"""Application & System Package Updates page."""

from PyQt6.QtCore import Qt, QThreadPool, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.update_manager import UpgradablePackage, UpdateManager
from ui.progress_dialog import PackageOperationDialog
from ui.widgets.confirmation_dialog import ConfirmationDialog
from ui.workers import FunctionWorker


class UpdatesPage(QWidget):
    """Checks for APT package updates and runs confirmed upgrades via PolicyKit."""

    updates_count_changed = pyqtSignal(int)
    packages_changed = pyqtSignal()
    status_message = pyqtSignal(str)

    def __init__(self, update_manager: UpdateManager, parent=None) -> None:
        super().__init__(parent)
        self.um = update_manager
        self.pool = QThreadPool.globalInstance()
        self._upgradable: list[UpgradablePackage] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)

        title = QLabel("Application & System Updates")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(10)

        self.refresh_cache_btn = QPushButton("↻ Refresh APT Cache")
        self.refresh_cache_btn.clicked.connect(self._on_refresh_cache)
        actions_row.addWidget(self.refresh_cache_btn)

        self.check_btn = QPushButton("Check Upgradable")
        self.check_btn.clicked.connect(self.check_updates)
        actions_row.addWidget(self.check_btn)

        self.upgrade_sel_btn = QPushButton("Update Selected")
        self.upgrade_sel_btn.clicked.connect(self._upgrade_selected)
        actions_row.addWidget(self.upgrade_sel_btn)

        self.upgrade_all_btn = QPushButton("Update All")
        self.upgrade_all_btn.setObjectName("PrimaryButton")
        self.upgrade_all_btn.clicked.connect(self._upgrade_all)
        actions_row.addWidget(self.upgrade_all_btn)
        actions_row.addStretch()

        layout.addLayout(actions_row)

        self.info_label = QLabel("Click 'Check Upgradable' to inspect available package updates.")
        self.info_label.setObjectName("MutedText")
        layout.addWidget(self.info_label)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Select", "Package", "Installed Version", "Available Version"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)

    def check_updates(self) -> None:
        if not self.um.is_available():
            self.info_label.setText("APT is unavailable on this system.")
            return
        self.info_label.setText("Checking upgradable packages...")
        self.status_message.emit("Checking upgradable packages...")
        worker = FunctionWorker(self.um.get_upgradable_packages)
        worker.signals.finished.connect(self._on_loaded)
        worker.signals.error.connect(lambda err: self.info_label.setText(f"Error: {err}"))
        self.pool.start(worker)

    def _on_loaded(self, packages: list[UpgradablePackage]) -> None:
        self._upgradable = packages
        self.updates_count_changed.emit(len(packages))
        self.table.setRowCount(len(packages))

        if not packages:
            self.info_label.setText("All packages are up to date (0 upgradable packages).")
        else:
            self.info_label.setText(f"{len(packages)} upgradable package(s) available.")

        for row, pkg in enumerate(packages):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Qt.CheckState.Checked)
            self.table.setItem(row, 0, chk)
            self.table.setItem(row, 1, QTableWidgetItem(pkg.name))
            self.table.setItem(row, 2, QTableWidgetItem(pkg.installed_version))
            self.table.setItem(row, 3, QTableWidgetItem(pkg.available_version))

    def _on_refresh_cache(self) -> None:
        try:
            cmd = self.um.build_refresh_command()
        except (ValueError, RuntimeError) as exc:
            QMessageBox.critical(self, "Cannot Refresh Cache", str(exc))
            return
        prog = PackageOperationDialog("Refreshing APT Package Lists", "APT Cache", cmd, parent=self)
        prog.operation_completed.connect(lambda ok, msg: self.check_updates() if ok else self.status_message.emit(msg))
        prog.start()
        prog.exec()

    def _upgrade_selected(self) -> None:
        selected: list[str] = []
        for row, pkg in enumerate(self._upgradable):
            item = self.table.item(row, 0)
            if item and item.checkState() == Qt.CheckState.Checked:
                selected.append(pkg.name)

        if not selected:
            QMessageBox.information(self, "No Packages Selected", "Select at least one package to update.")
            return

        dlg = ConfirmationDialog(
            "Update Selected Packages",
            f"Upgrade {len(selected)} selected package(s) using APT?",
            details=", ".join(selected[:15]) + ("..." if len(selected) > 15 else ""),
            confirm_text="Update Selected",
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            cmd = self.um.build_upgrade_command(selected)
        except (ValueError, RuntimeError) as exc:
            QMessageBox.critical(self, "Cannot Upgrade", str(exc))
            return

        prog = PackageOperationDialog("Updating Selected Packages", f"{len(selected)} package(s)", cmd, parent=self)
        prog.operation_completed.connect(self._on_upgrade_done)
        prog.start()
        prog.exec()

    def _upgrade_all(self) -> None:
        if not self._upgradable:
            QMessageBox.information(self, "Up to Date", "No upgradable packages found.")
            return

        dlg = ConfirmationDialog(
            "Update All Packages",
            f"Upgrade all {len(self._upgradable)} upgradable package(s) on this system?",
            confirm_text="Update All",
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            cmd = self.um.build_upgrade_command(None)
        except (ValueError, RuntimeError) as exc:
            QMessageBox.critical(self, "Cannot Upgrade", str(exc))
            return

        prog = PackageOperationDialog("Updating All Packages", "System Packages", cmd, parent=self)
        prog.operation_completed.connect(self._on_upgrade_done)
        prog.start()
        prog.exec()

    def _on_upgrade_done(self, success: bool, msg: str) -> None:
        self.status_message.emit(msg)
        if success:
            self.packages_changed.emit()
            self.check_updates()
