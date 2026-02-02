from PyQt6.QtWidgets import (
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..dialogs.user_dialog import UserDialog
from ...services.api_client import ApiClient, ApiError
from ...utils.workers import run_in_threadpool
from ..widgets import create_empty_label


class UsersPage(QWidget):
    def __init__(self, api: ApiClient, role: str, parent=None):
        super().__init__(parent)
        self.api = api
        self.role = role
        self._build_ui()
        self._connect()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        btn_row = QHBoxLayout()
        self.btn_refresh = QPushButton("Refresh")
        self.btn_create = QPushButton("Create User")
        self.btn_toggle = QPushButton("Toggle Active")
        self.btn_reset = QPushButton("Reset Password")
        btn_row.addWidget(self.btn_refresh)
        btn_row.addWidget(self.btn_create)
        btn_row.addWidget(self.btn_toggle)
        btn_row.addWidget(self.btn_reset)
        layout.addLayout(btn_row)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["ID", "Username", "Role", "Active"])
        self.table.setSelectionBehavior(self.table.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self.empty_label = create_empty_label()
        layout.addWidget(self.empty_label)
        self.empty_label.hide()

    def _connect(self):
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_create.clicked.connect(self._create)
        self.btn_toggle.clicked.connect(self._toggle)
        self.btn_reset.clicked.connect(self._reset)

    def set_loading(self, loading: bool):
        for btn in [self.btn_refresh, self.btn_create, self.btn_toggle, self.btn_reset]:
            btn.setDisabled(loading)

    def refresh(self):
        self.set_loading(True)
        worker = run_in_threadpool(self.api.request, "get", "/api/users/")
        worker.signals.result.connect(self._populate)
        worker.signals.error.connect(self._error)
        worker.signals.finished.connect(lambda: self.set_loading(False))

    def _populate(self, data):
        rows = data if isinstance(data, list) else data.get("results", data if data else [])
        self.table.setRowCount(0)
        if not rows:
            self.empty_label.show()
            return
        self.empty_label.hide()
        for i, u in enumerate(rows):
            self.table.insertRow(i)
            self.table.setItem(i, 0, QTableWidgetItem(str(u.get("id", ""))))
            self.table.setItem(i, 1, QTableWidgetItem(u.get("username", "")))
            self.table.setItem(i, 2, QTableWidgetItem(u.get("role", "")))
            self.table.setItem(i, 3, QTableWidgetItem("Yes" if u.get("is_active", True) else "No"))

    def _selected(self):
        idx = self.table.currentRow()
        if idx < 0:
            QMessageBox.information(self, "Select", "Select a user")
            return None
        user_id = self.table.item(idx, 0).text()
        active = self.table.item(idx, 3).text() == "Yes"
        return user_id, active

    def _create(self):
        dlg = UserDialog("create", parent=self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            payload = dlg.payload()
            self.set_loading(True)
            worker = run_in_threadpool(self.api.request, "post", "/api/users/", json=payload)
            worker.signals.result.connect(lambda _: self.refresh())
            worker.signals.error.connect(self._error)
            worker.signals.finished.connect(lambda: self.set_loading(False))

    def _toggle(self):
        sel = self._selected()
        if not sel:
            return
        user_id, active = sel
        new_state = not active
        self.set_loading(True)
        worker = run_in_threadpool(self.api.request, "patch", f"/api/users/{user_id}/", json={"is_active": new_state})
        worker.signals.result.connect(lambda _: self.refresh())
        worker.signals.error.connect(self._error)
        worker.signals.finished.connect(lambda: self.set_loading(False))

    def _reset(self):
        sel = self._selected()
        if not sel:
            return
        user_id, _ = sel
        dlg = UserDialog("reset", parent=self, user={"id": user_id})
        if dlg.exec() == dlg.DialogCode.Accepted:
            payload = dlg.payload()
            self.set_loading(True)
            worker = run_in_threadpool(self.api.request, "patch", f"/api/users/{user_id}/", json=payload)
            worker.signals.result.connect(lambda _: self.refresh())
            worker.signals.error.connect(self._error)
            worker.signals.finished.connect(lambda: self.set_loading(False))

    def _error(self, err):
        if isinstance(err, ApiError) and err.status_code == 401:
            parent = self.window()
            if parent and hasattr(parent, "handle_session_expired"):
                parent.handle_session_expired()
            else:
                QMessageBox.warning(self, "Session", "Session expired. Please login again.")
                self.api.logout()
                self.window().close()
            return
        QMessageBox.critical(self, "Error", str(err))
