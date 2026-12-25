"""Recently Used applications page."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.desktop_entry import DesktopApp
from core.settings_manager import SettingsManager
from ui.widgets.confirmation_dialog import ConfirmationDialog


class RecentPage(QWidget):
    """Displays recently launched applications, launch counts, and timestamps."""

    launch_requested = pyqtSignal(object)
    history_cleared = pyqtSignal()

    def __init__(self, settings: SettingsManager, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._recent_apps: list[DesktopApp] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)

        header_row = QHBoxLayout()
        title = QLabel("Recently Used Applications")
        title.setObjectName("SectionTitle")
        header_row.addWidget(title)
        header_row.addStretch()

        self.clear_btn = QPushButton("Clear History")
        self.clear_btn.setObjectName("DangerButton")
        self.clear_btn.clicked.connect(self._on_clear)
        header_row.addWidget(self.clear_btn)
        layout.addLayout(header_row)

        self.sub_label = QLabel("Track recently launched applications, launch counts, and timestamps.")
        self.sub_label.setObjectName("MutedText")
        self.sub_label.setWordWrap(True)
        self.sub_label.hide()
        layout.addWidget(self.sub_label)

        self.empty_label = QLabel("No recently launched applications yet.")
        self.empty_label.setObjectName("MutedText")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_label, 1)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Application", "Category", "Launch Count", "Last Launched", "Action"])
        header = self.table.horizontalHeader()
        header.setMinimumSectionSize(90)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setMinimumSectionSize(64)
        self.table.verticalHeader().setDefaultSectionSize(64)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)

    def set_recent_apps(self, apps: list[DesktopApp]) -> None:
        self._recent_apps = apps
        has_apps = len(apps) > 0
        self.sub_label.setVisible(has_apps)
        self.empty_label.setVisible(not has_apps)
        self.table.setVisible(has_apps)
        self.clear_btn.setEnabled(has_apps)

        self.table.setRowCount(len(apps))
        for row, app in enumerate(apps):
            usage = self.settings.get_usage(app.desktop_id)
            self.table.setItem(row, 0, QTableWidgetItem(app.name))
            self.table.setItem(row, 1, QTableWidgetItem(app.primary_category))

            count_item = QTableWidgetItem(str(usage["launch_count"]))
            count_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 2, count_item)

            last_str = usage["last_launched"].replace("T", " ")[:19] if usage["last_launched"] else "—"
            self.table.setItem(row, 3, QTableWidgetItem(last_str))

            self.table.setRowHeight(row, 64)
            act_widget = QWidget()
            act_widget.setObjectName("CellActions")
            act_layout = QHBoxLayout(act_widget)
            act_layout.setContentsMargins(14, 0, 14, 0)
            act_layout.setSpacing(10)
            act_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

            launch_btn = QPushButton("Launch")
            launch_btn.setObjectName("PrimaryButton")
            launch_btn.setFixedHeight(34)
            launch_btn.setMinimumWidth(94)
            launch_btn.clicked.connect(lambda _c=False, a=app: self.launch_requested.emit(a))
            act_layout.addWidget(launch_btn, 0, Qt.AlignmentFlag.AlignVCenter)

            act_widget.setMinimumWidth(act_widget.sizeHint().width())
            self.table.setCellWidget(row, 4, act_widget)

        for col in (1, 2, 3, 4):
            self.table.resizeColumnToContents(col)

    def _on_clear(self) -> None:
        dlg = ConfirmationDialog(
            "Clear Recent History",
            "Clear all locally recorded launch counts and recent timestamps?",
            confirm_text="Clear History",
            danger=True,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.settings.clear_recent_history()
            self.history_cleared.emit()
