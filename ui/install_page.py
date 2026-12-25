"""APT Package Installation page."""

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

from core.apt_manager import AptPackageInfo
from core.package_manager import PackageManager
from ui.progress_dialog import PackageOperationDialog
from ui.widgets.confirmation_dialog import ConfirmationDialog
from ui.workers import FunctionWorker


class InstallPage(QWidget):
    """Search APT repositories and install packages via PolicyKit."""

    packages_changed = pyqtSignal()
    status_message = pyqtSignal(str)

    def __init__(self, package_manager: PackageManager, parent=None) -> None:
        super().__init__(parent)
        self.pm = package_manager
        self.pool = QThreadPool.globalInstance()
        self._results: list[AptPackageInfo] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)

        header = QLabel("Install Applications (APT)")
        header.setObjectName("SectionTitle")
        layout.addWidget(header)

        sub = QLabel(
            "Search Debian/APT packages. Note: APT includes both desktop GUI applications "
            "and command-line tools or libraries."
        )
        sub.setObjectName("MutedText")
        sub.setWordWrap(True)
        layout.addWidget(sub)

        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search APT packages (e.g., vlc, gimp, htop, neovim)...")
        self.search_input.returnPressed.connect(self._on_search)
        search_row.addWidget(self.search_input, 1)

        self.search_btn = QPushButton("Search APT")
        self.search_btn.setObjectName("PrimaryButton")
        self.search_btn.clicked.connect(self._on_search)
        search_row.addWidget(self.search_btn)

        self.update_cache_btn = QPushButton("↻ Update Package Lists")
        self.update_cache_btn.clicked.connect(self._on_update_cache)
        search_row.addWidget(self.update_cache_btn)
        layout.addLayout(search_row)

        self.info_label = QLabel("Enter a package keyword and click Search APT.")
        self.info_label.setObjectName("MutedText")
        layout.addWidget(self.info_label)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Package", "Summary", "Status", "Action"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setDefaultSectionSize(48)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)

    def _on_search(self) -> None:
        query = self.search_input.text().strip()
        if not query:
            return
        if not self.pm.is_ready():
            QMessageBox.warning(
                self,
                "APT Unavailable",
                "APT or DPKG is not available on this distribution.",
            )
            return

        self.search_btn.setEnabled(False)
        self.info_label.setText(f"Searching APT for '{query}'...")
        self.status_message.emit(f"Searching APT for '{query}'...")

        worker = FunctionWorker(self.pm.search_packages, query, 80)
        worker.signals.finished.connect(self._on_search_results)
        worker.signals.error.connect(self._on_search_error)
        self.pool.start(worker)

    def _on_search_error(self, err: str) -> None:
        self.search_btn.setEnabled(True)
        self.info_label.setText(f"Search failed: {err}")
        self.status_message.emit("APT search failed.")

    def _on_search_results(self, results: list[AptPackageInfo]) -> None:
        self.search_btn.setEnabled(True)
        self._results = results
        self.table.setRowCount(len(results))
        self.info_label.setText(f"Found {len(results)} package(s).")
        self.status_message.emit(f"APT search returned {len(results)} package(s).")

        for row, pkg in enumerate(results):
            self.table.setItem(row, 0, QTableWidgetItem(pkg.name))
            self.table.setItem(row, 1, QTableWidgetItem(pkg.summary))
            status_item = QTableWidgetItem("Installed" if pkg.is_installed else "Available")
            self.table.setItem(row, 2, status_item)

            act_widget = QWidget()
            act_widget.setObjectName("CellActions")
            act_layout = QHBoxLayout(act_widget)
            act_layout.setContentsMargins(8, 6, 8, 6)
            act_layout.setSpacing(6)
            btn = QPushButton("Installed" if pkg.is_installed else "Install")
            btn.setFixedHeight(28)
            btn.setMinimumWidth(86)
            btn.setEnabled(not pkg.is_installed)
            if not pkg.is_installed:
                btn.setObjectName("PrimaryButton")
                btn.clicked.connect(lambda _c=False, p=pkg.name: self._on_install_clicked(p))
            act_layout.addWidget(btn)
            self.table.setCellWidget(row, 3, act_widget)

    def _on_install_clicked(self, package_name: str) -> None:
        if self.pm.dpkg.is_package_installed(package_name):
            QMessageBox.information(self, "Already Installed", f"Package '{package_name}' is already installed.")
            self._on_search()
            return

        self.status_message.emit(f"Fetching package details for {package_name}...")
        worker = FunctionWorker(self.pm.get_package_info, package_name)
        worker.signals.finished.connect(lambda info: self._confirm_and_install(package_name, info))
        worker.signals.error.connect(lambda err: QMessageBox.warning(self, "Error", err))
        self.pool.start(worker)

    def _confirm_and_install(self, package_name: str, info: AptPackageInfo | None) -> None:
        version = info.version if info else "Unknown"
        size = f"{info.installed_size} KB" if (info and info.installed_size) else "Unknown"
        section = info.section if info else "Unknown"
        gui_note = (
            "Likely provides a desktop GUI."
            if (info and info.has_gui_hint)
            else "May be a command-line tool or library (not all APT packages add a desktop icon)."
        )

        dlg = ConfirmationDialog(
            "Install Package",
            f"Install '{package_name}' using APT?",
            details=f"Version: {version}\nSection: {section}\nApprox. Size: {size}\n{gui_note}",
            confirm_text="Install",
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            cmd = self.pm.build_install_command(package_name)
        except (ValueError, RuntimeError) as exc:
            QMessageBox.critical(self, "Cannot Install", str(exc))
            return

        prog = PackageOperationDialog(f"Installing {package_name}", package_name, cmd, parent=self)
        prog.operation_completed.connect(self._on_operation_finished)
        prog.start()
        prog.exec()

    def _on_update_cache(self) -> None:
        try:
            cmd = self.pm.build_update_cache_command()
        except (ValueError, RuntimeError) as exc:
            QMessageBox.critical(self, "Cannot Update", str(exc))
            return

        prog = PackageOperationDialog("Updating APT Package Lists", "APT Cache", cmd, parent=self)
        prog.operation_completed.connect(
            lambda ok, msg: self.status_message.emit(msg)
        )
        prog.start()
        prog.exec()

    def _on_operation_finished(self, success: bool, message: str) -> None:
        self.status_message.emit(message)
        if success:
            self.packages_changed.emit()
            if self.search_input.text().strip():
                self._on_search()
