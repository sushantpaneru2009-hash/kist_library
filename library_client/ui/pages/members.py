from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..dialogs.member_dialog import MemberDialog
from ...services.api_client import ApiClient, ApiError
from ...utils.workers import run_in_threadpool
from ..widgets import create_empty_label


class MembersPage(QWidget):
    def __init__(self, api: ApiClient, role: str, parent=None):
        super().__init__(parent)
        self.api = api
        self.role = role
        self._build_ui()
        self._connect()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        search_row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search members...")
        self.btn_search = QPushButton("Search")
        self.btn_refresh = QPushButton("Refresh")
        search_row.addWidget(self.search)
        search_row.addWidget(self.btn_search)
        search_row.addWidget(self.btn_refresh)
        layout.addLayout(search_row)

        btn_row = QHBoxLayout()
        self.btn_add = QPushButton("Add")
        self.btn_edit = QPushButton("Edit")
        self.btn_delete = QPushButton("Delete")
        btn_row.addWidget(self.btn_add)
        btn_row.addWidget(self.btn_edit)
        btn_row.addWidget(self.btn_delete)
        layout.addLayout(btn_row)

        if self.role != "ADMIN":
            self.btn_delete.setEnabled(False)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "Phone", "Active"])
        self.table.setSelectionBehavior(self.table.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)
        self.empty_label = create_empty_label()
        layout.addWidget(self.empty_label)
        self.empty_label.hide()

    def _connect(self):
        self.btn_search.clicked.connect(self.refresh)
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_add.clicked.connect(self._add)
        self.btn_edit.clicked.connect(self._edit)
        self.btn_delete.clicked.connect(self._delete)

    def set_loading(self, loading: bool):
        for btn in [self.btn_search, self.btn_refresh, self.btn_add, self.btn_edit, self.btn_delete]:
            btn.setDisabled(loading)

    def refresh(self):
        query = self.search.text().strip()
        params = {}
        if query:
            params["search"] = query

        self.set_loading(True)
        worker = run_in_threadpool(self.api.request, "get", "/api/members/", params=params)
        worker.signals.result.connect(self._populate)
        worker.signals.error.connect(self._error)
        worker.signals.finished.connect(lambda: self.set_loading(False))

    def _populate(self, data):
        items = data if isinstance(data, list) else data.get("results", data if data else [])
        self.table.setRowCount(0)
        if not items:
            self.empty_label.show()
            return
        self.empty_label.hide()
        for row, member in enumerate(items):
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(member.get("id", ""))))
            self.table.setItem(row, 1, QTableWidgetItem(member.get("name", "")))
            self.table.setItem(row, 2, QTableWidgetItem(member.get("phone", "")))
            self.table.setItem(row, 3, QTableWidgetItem("Yes" if member.get("is_active", True) else "No"))

    def _selected_member(self):
        idx = self.table.currentRow()
        if idx < 0:
            QMessageBox.information(self, "Select", "Please select a member row")
            return None
        member_id = self.table.item(idx, 0).text()
        return member_id

    def _add(self):
        dlg = MemberDialog(self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            payload = dlg.get_payload()
            self.set_loading(True)
            worker = run_in_threadpool(self.api.request, "post", "/api/members/", json=payload)
            worker.signals.result.connect(lambda _: self.refresh())
            worker.signals.error.connect(self._error)
            worker.signals.finished.connect(lambda: self.set_loading(False))

    def _edit(self):
        member_id = self._selected_member()
        if not member_id:
            return
        # Fetch current member
        self.set_loading(True)
        fetch_worker = run_in_threadpool(self.api.request, "get", f"/api/members/{member_id}/")
        fetch_worker.signals.result.connect(lambda data: self._show_edit_dialog(member_id, data))
        fetch_worker.signals.error.connect(self._error)
        fetch_worker.signals.finished.connect(lambda: self.set_loading(False))

    def _show_edit_dialog(self, member_id, data):
        dlg = MemberDialog(self, member=data)
        if dlg.exec() == dlg.DialogCode.Accepted:
            payload = dlg.get_payload()
            self.set_loading(True)
            worker = run_in_threadpool(self.api.request, "patch", f"/api/members/{member_id}/", json=payload)
            worker.signals.result.connect(lambda _: self.refresh())
            worker.signals.error.connect(self._error)
            worker.signals.finished.connect(lambda: self.set_loading(False))

    def _delete(self):
        if self.role != "ADMIN":
            QMessageBox.warning(self, "Access", "Only admin can delete members")
            return
        member_id = self._selected_member()
        if not member_id:
            return
        ok = QMessageBox.question(self, "Confirm", "Delete selected member?")
        if ok != QMessageBox.StandardButton.Yes:
            return
        self.set_loading(True)
        worker = run_in_threadpool(self.api.request, "delete", f"/api/members/{member_id}/")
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
        # show validation details if present
        detail = ""
        if isinstance(err, ApiError) and err.payload:
            if isinstance(err.payload, dict):
                parts = []
                for field, msgs in err.payload.items():
                    if field == "detail":
                        parts.append(str(msgs))
                        continue
                    if isinstance(msgs, list):
                        parts.append(f"{field}: {', '.join(map(str, msgs))}")
                    else:
                        parts.append(f"{field}: {msgs}")
                detail = "\n".join(parts)
        msg = detail or str(err)
        QMessageBox.critical(self, "Error", msg)
