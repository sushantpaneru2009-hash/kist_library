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

from ..dialogs.pay_fine_dialog import PayFineDialog
from ...services.api_client import ApiClient, ApiError
from ...utils.workers import run_in_threadpool
from ..widgets import create_empty_label


class FinesPage(QWidget):
    def __init__(self, api: ApiClient, role: str, parent=None):
        super().__init__(parent)
        self.api = api
        self.role = role
        self._build_ui()
        self._connect()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Member search (id or name)")
        self.btn_search = QPushButton("Search")
        self.btn_refresh = QPushButton("Refresh")
        top.addWidget(self.search)
        top.addWidget(self.btn_search)
        top.addWidget(self.btn_refresh)
        layout.addLayout(top)

        btn_row = QHBoxLayout()
        self.btn_pay = QPushButton("Pay Fine")
        btn_row.addWidget(self.btn_pay)
        layout.addLayout(btn_row)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Member", "Book", "Due", "Return", "Fine", "Status"]
        )
        self.table.setSelectionBehavior(self.table.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self.empty_label = create_empty_label()
        layout.addWidget(self.empty_label)
        self.empty_label.hide()

    def _connect(self):
        self.btn_search.clicked.connect(self.refresh)
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_pay.clicked.connect(self._pay)

    def set_loading(self, loading: bool):
        for btn in [self.btn_search, self.btn_refresh, self.btn_pay]:
            btn.setDisabled(loading)

    def refresh(self):
        params = {}
        query = self.search.text().strip()
        if query:
            params["member"] = query
        self.set_loading(True)
        worker = run_in_threadpool(self.api.request, "get", "/api/transactions/", params=params)
        worker.signals.result.connect(self._populate)
        worker.signals.error.connect(self._error)
        worker.signals.finished.connect(lambda: self.set_loading(False))

    def _populate(self, data):
        rows = data if isinstance(data, list) else data.get("results", data if data else [])
        filtered = [r for r in rows if float(r.get("fine_amount", 0) or 0) > 0 and r.get("fine_status") != "PAID"]
        self.table.setRowCount(0)
        if not filtered:
            self.empty_label.show()
            return
        self.empty_label.hide()
        for i, t in enumerate(filtered):
            self.table.insertRow(i)
            self.table.setItem(i, 0, QTableWidgetItem(str(t.get("id", ""))))
            self.table.setItem(i, 1, QTableWidgetItem(str(t.get("member", ""))))
            self.table.setItem(i, 2, QTableWidgetItem(str(t.get("book", ""))))
            self.table.setItem(i, 3, QTableWidgetItem(t.get("due_date", "")))
            self.table.setItem(i, 4, QTableWidgetItem(t.get("return_date", "")))
            self.table.setItem(i, 5, QTableWidgetItem(str(t.get("fine_amount", ""))))
            self.table.setItem(i, 6, QTableWidgetItem(t.get("fine_status", "")))

    def _selected_id_and_amount(self):
        idx = self.table.currentRow()
        if idx < 0:
            QMessageBox.information(self, "Select", "Select a transaction")
            return None, None
        tx_id = self.table.item(idx, 0).text()
        amount = float(self.table.item(idx, 5).text())
        return tx_id, amount

    def _pay(self):
        tx_id, amount = self._selected_id_and_amount()
        if not tx_id:
            return
        dlg = PayFineDialog(amount, self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            payload = dlg.payload()
            self.set_loading(True)
            worker = run_in_threadpool(self.api.request, "post", f"/api/transactions/{tx_id}/pay/", json=payload)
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
