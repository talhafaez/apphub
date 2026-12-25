"""Running Applications and Linux Process Monitor page."""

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

from core.desktop_entry import DesktopApp
from core.privilege_manager import is_running_as_root
from core.process_manager import ProcessManager, RunningAppProcess
from ui.widgets.confirmation_dialog import ConfirmationDialog
from ui.workers import FunctionWorker


class RunningPage(QWidget):
    """Displays running user processes with safe SIGTERM and SIGKILL controls."""

    status_message = pyqtSignal(str)
    process_count_updated = pyqtSignal(int)

    def __init__(self, process_manager: ProcessManager, parent=None) -> None:
        super().__init__(parent)
        self.pm = process_manager
        self.pool = QThreadPool.globalInstance()
        self._known_apps: list[DesktopApp] = []
        self._processes: list[RunningAppProcess] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)

        header_row = QHBoxLayout()
        title = QLabel("Running Processes in the System")
        title.setObjectName("SectionTitle")
        header_row.addWidget(title)
        header_row.addStretch()

        refresh_btn = QPushButton("↻ Refresh Processes")
        refresh_btn.clicked.connect(self.refresh_processes)
        header_row.addWidget(refresh_btn)
        layout.addLayout(header_row)

        sub = QLabel("Monitor active processes and safely manage running tasks.")
        sub.setObjectName("MutedText")
        sub.setWordWrap(True)
        layout.addWidget(sub)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Application / Process", "PID", "Origin", "CPU %", "Memory", "Status", "Actions"]
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setMinimumSectionSize(64)
        self.table.verticalHeader().setDefaultSectionSize(64)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)

    def set_known_apps(self, apps: list[DesktopApp]) -> None:
        self._known_apps = apps

    def refresh_processes(self) -> None:
        user_only = not is_running_as_root()
        worker = FunctionWorker(self.pm.list_running_processes, self._known_apps, user_only)
        worker.signals.finished.connect(self._on_loaded)
        worker.signals.error.connect(lambda err: self.status_message.emit(f"Process scan error: {err}"))
        self.pool.start(worker)

    def _on_loaded(self, processes: list[RunningAppProcess]) -> None:
        self._processes = processes
        self.process_count_updated.emit(len(processes))
        shown = processes[:200]
        self.table.setRowCount(len(shown))

        for row, proc in enumerate(shown):
            label = f"{proc.matched_app_name} ({proc.name})" if proc.matched_app_name else proc.name
            self.table.setItem(row, 0, QTableWidgetItem(label))
            self.table.setItem(row, 1, QTableWidgetItem(str(proc.pid)))
            origin = "AppHub" if proc.launched_by_apphub else "External"
            self.table.setItem(row, 2, QTableWidgetItem(origin))
            self.table.setItem(row, 3, QTableWidgetItem(f"{proc.cpu_percent:.1f}%"))
            self.table.setItem(row, 4, QTableWidgetItem(f"{proc.memory_mb:.1f} MB"))
            self.table.setItem(row, 5, QTableWidgetItem(proc.status))

            self.table.setRowHeight(row, 64)
            act_widget = QWidget()
            act_widget.setObjectName("CellActions")
            act_layout = QHBoxLayout(act_widget)
            act_layout.setContentsMargins(14, 0, 14, 0)
            act_layout.setSpacing(16)
            act_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

            det_btn = QPushButton("Details")
            det_btn.setFixedHeight(34)
            det_btn.setMinimumWidth(82)
            det_btn.clicked.connect(lambda _c=False, p=proc: self._show_details(p))
            act_layout.addWidget(det_btn, 0, Qt.AlignmentFlag.AlignVCenter)

            term_btn = QPushButton("Terminate")
            term_btn.setObjectName("WarningButton")
            term_btn.setFixedHeight(34)
            term_btn.setMinimumWidth(96)
            term_btn.clicked.connect(lambda _c=False, p=proc: self._terminate(p, force=False))
            act_layout.addWidget(term_btn, 0, Qt.AlignmentFlag.AlignVCenter)

            kill_btn = QPushButton("Force Kill")
            kill_btn.setObjectName("DangerButton")
            kill_btn.setFixedHeight(34)
            kill_btn.setMinimumWidth(96)
            kill_btn.clicked.connect(lambda _c=False, p=proc: self._terminate(p, force=True))
            act_layout.addWidget(kill_btn, 0, Qt.AlignmentFlag.AlignVCenter)

            act_widget.setMinimumWidth(act_widget.sizeHint().width())
            self.table.setCellWidget(row, 6, act_widget)

        self.table.resizeColumnToContents(6)

    def _show_details(self, proc: RunningAppProcess) -> None:
        QMessageBox.information(
            self,
            f"Process Details — PID {proc.pid}",
            f"Name: {proc.name}\n"
            f"Matched App: {proc.matched_app_name or 'N/A'}\n"
            f"PID: {proc.pid}\n"
            f"User: {proc.username}\n"
            f"Status: {proc.status}\n"
            f"Memory: {proc.memory_mb:.1f} MB\n"
            f"Origin: {'Launched by AppHub' if proc.launched_by_apphub else 'External Session Process'}\n"
            f"Command: {proc.cmdline}",
        )

    def _terminate(self, proc: RunningAppProcess, force: bool) -> None:
        if force:
            dlg = ConfirmationDialog(
                "Force Terminate (SIGKILL)",
                f"Force kill '{proc.name}' (PID {proc.pid}) immediately?",
                details="SIGKILL terminates the process without allowing it to save state or clean up temporary files.",
                confirm_text="Force Kill (SIGKILL)",
                danger=True,
                parent=self,
            )
        else:
            dlg = ConfirmationDialog(
                "Terminate Process (SIGTERM)",
                f"Send termination signal (SIGTERM) to '{proc.name}' (PID {proc.pid})?",
                confirm_text="Terminate",
                danger=False,
                parent=self,
            )

        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        ok, msg = self.pm.terminate_process(proc.pid, force=force)
        self.status_message.emit(msg)
        if not ok:
            QMessageBox.warning(self, "Process Termination", msg)
        self.refresh_processes()
