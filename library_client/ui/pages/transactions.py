from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..dialogs.issue_dialog import IssueDialog
from ...services.api_client import ApiClient, ApiError
from ...utils.workers import run_in_threadpool
from ..widgets import create_empty_label


class TransactionsPage(QWidget):
    def __init__(self, api: ApiClient, role: str, parent=None):
        super().__init__(parent)
        self.api = api
        self.role = role
        self._build_ui()
        self._connect()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        filters = QHBoxLayout()
        self.overdue = QCheckBox("Overdue only")
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", "Returned", "Not returned"])
        self.btn_filter = QPushButton("Apply")
        filters.addWidget(self.overdue)
        filters.addWidget(QLabel("Status"))
        filters.addWidget(self.status_filter)
        filters.addWidget(self.btn_filter)
        filters.addStretch()
        layout.addLayout(filters)

        btn_row = QHBoxLayout()
        self.btn_refresh = QPushButton("Refresh")
        self.btn_issue = QPushButton("Issue Book")
        self.btn_return = QPushButton("Return Book")
        btn_row.addWidget(self.btn_refresh)
        btn_row.addWidget(self.btn_issue)
        btn_row.addWidget(self.btn_return)
        layout.addLayout(btn_row)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            [
                "Member",
                "Book",
                "Issued",
                "Due",
                "Returned",
                "Fine",
                "Fine Status",
            ]
        )
        self.table.setSelectionBehavior(self.table.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self.empty_label = create_empty_label()
        layout.addWidget(self.empty_label)
        self.empty_label.hide()

    def _connect(self):
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_filter.clicked.connect(self.refresh)
        self.btn_issue.clicked.connect(self._issue)
        self.btn_return.clicked.connect(self._return)

    def set_loading(self, loading: bool):
        for btn in [self.btn_refresh, self.btn_filter, self.btn_issue, self.btn_return]:
            btn.setDisabled(loading)

    def refresh(self):
        params = {}
        if self.overdue.isChecked():
            params["overdue"] = True
        status = self.status_filter.currentText()
        if status == "Returned":
            params["status"] = "returned"
        elif status == "Not returned":
            params["status"] = "not_returned"
        self.set_loading(True)
        worker = run_in_threadpool(self.api.request, "get", "/api/transactions/", params=params)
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
        for i, t in enumerate(rows):
            self.table.insertRow(i)
            member = t.get("member_name") or t.get("member") or ""
            book = t.get("book_title") or t.get("book") or ""
            # store id in user role for actions
            member_item = QTableWidgetItem(str(member))
            member_item.setData(Qt.ItemDataRole.UserRole, t.get("id"))
            self.table.setItem(i, 0, member_item)
            self.table.setItem(i, 1, QTableWidgetItem(str(book)))
            self.table.setItem(i, 2, QTableWidgetItem(self._date_only(t.get("issue_date"))))
            self.table.setItem(i, 3, QTableWidgetItem(self._date_only(t.get("due_date"))))
            self.table.setItem(i, 4, QTableWidgetItem(self._date_only(t.get("return_date"))))
            self.table.setItem(i, 5, QTableWidgetItem(str(t.get("fine_amount", ""))))
            self.table.setItem(i, 6, QTableWidgetItem(t.get("fine_status", "")))

    def _selected_id(self):
        idx = self.table.currentRow()
        if idx < 0:
            QMessageBox.information(self, "Select", "Select a transaction")
            return None
        # we still need the transaction id; keep it hidden in row data via Qt.UserRole
        return self.table.item(idx, 0).data(Qt.ItemDataRole.UserRole)

    def _issue(self):
        dlg = IssueDialog(self.api, self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            payload = dlg.payload()
            self.set_loading(True)
            worker = run_in_threadpool(self.api.request, "post", "/api/transactions/issue/", json=payload)
            worker.signals.result.connect(lambda resp: self._issue_success(resp))
            worker.signals.error.connect(self._error)
            worker.signals.finished.connect(lambda: self.set_loading(False))

    def _issue_success(self, resp):
        QMessageBox.information(self, "Issued", "Book issued successfully")
        self.refresh()

    def _return(self):
        tx_id = self._selected_id()
        if not tx_id:
            return
        ok = QMessageBox.question(self, "Confirm", "Return this book?")
        if ok != QMessageBox.StandardButton.Yes:
            return
        self.set_loading(True)
        worker = run_in_threadpool(self.api.request, "post", f"/api/transactions/{tx_id}/return/")
        worker.signals.result.connect(lambda resp: self._return_success(resp))
        worker.signals.error.connect(self._error)
        worker.signals.finished.connect(lambda: self.set_loading(False))

    def _return_success(self, resp):
        fine = resp.get("fine_amount") if isinstance(resp, dict) else None
        if fine:
            QMessageBox.information(self, "Returned", f"Returned. Fine: {fine}")
        else:
            QMessageBox.information(self, "Returned", "Returned successfully")
        self.refresh()

    def _date_only(self, value):
        if not value:
            return ""
        # value expected ISO string; take date part
        return str(value)[:10]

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
