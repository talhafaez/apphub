"""Asynchronous QProcess progress dialog for privileged APT operations."""

import re
from PyQt6.QtCore import QProcess, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from core.logger import get_logger
from core.privilege_manager import interpret_pkexec_exit_code

logger = get_logger("progress_dialog")

_APT_PROGRESS_RE = re.compile(r"Progress:\s*\[\s*(\d+)%\]")


class PackageOperationDialog(QDialog):
    """Executes a validated pkexec/APT command asynchronously with live output."""

    operation_completed = pyqtSignal(bool, str)

    def __init__(
        self,
        title: str,
        package_label: str,
        command: list[str],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(600, 400)
        self.setModal(True)

        self.command = command
        self.package_label = package_label
        self.succeeded = False
        self._cancelled = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        self.header_label = QLabel(title)
        self.header_label.setObjectName("SectionTitle")
        layout.addWidget(self.header_label)

        self.status_label = QLabel(f"Target: {package_label} — Requesting authorization...")
        self.status_label.setObjectName("MutedText")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Indeterminate until real progress arrives
        layout.addWidget(self.progress_bar)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.log_view, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self._on_cancel)
        btn_row.addWidget(self.cancel_btn)

        self.close_btn = QPushButton("Close")
        self.close_btn.setObjectName("PrimaryButton")
        self.close_btn.setEnabled(False)
        self.close_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.close_btn)
        layout.addLayout(btn_row)

        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._on_output)
        self.process.finished.connect(self._on_finished)
        self.process.errorOccurred.connect(self._on_error)

    def start(self) -> None:
        """Start the QProcess asynchronously."""
        if not self.command:
            self._finish_with_error("No command specified.")
            return
        program = self.command[0]
        args = self.command[1:]
        self.log_view.appendPlainText(f"$ {' '.join(self.command)}\n")
        self.process.start(program, args)

    def _on_output(self) -> None:
        raw = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if not raw:
            return
        self.log_view.appendPlainText(raw.rstrip())

        for line in raw.splitlines():
            match = _APT_PROGRESS_RE.search(line)
            if match:
                pct = int(match.group(1))
                self.progress_bar.setRange(0, 100)
                self.progress_bar.setValue(pct)
                self.status_label.setText(f"Processing {self.package_label}... {pct}%")
            elif line.strip():
                self.status_label.setText(line.strip()[:120])

    def _on_cancel(self) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self._cancelled = True
            self.status_label.setText("Cancelling operation...")
            self.process.terminate()
            self.cancel_btn.setEnabled(False)

    def _on_error(self, error) -> None:
        self._finish_with_error(f"Failed to start process: {error}")

    def _on_finished(self, exit_code: int, _exit_status) -> None:
        self.cancel_btn.setEnabled(False)
        self.close_btn.setEnabled(True)

        if self._cancelled:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
            self.status_label.setText("Operation cancelled by user.")
            self.operation_completed.emit(False, "Operation cancelled by user.")
            return

        pk_msg = interpret_pkexec_exit_code(exit_code)
        if exit_code == 0:
            self.succeeded = True
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(100)
            self.status_label.setText(f"Completed successfully for {self.package_label}.")
            self.operation_completed.emit(True, f"Operation completed for {self.package_label}.")
        else:
            err = pk_msg or f"Operation failed with exit code {exit_code}. Check logs above for details."
            self._finish_with_error(err)

    def _finish_with_error(self, msg: str) -> None:
        self.succeeded = False
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.status_label.setText(msg)
        self.cancel_btn.setEnabled(False)
        self.close_btn.setEnabled(True)
        logger.error("Package operation failed (%s): %s", self.package_label, msg)
        self.operation_completed.emit(False, msg)
