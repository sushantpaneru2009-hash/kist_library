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

from ..dialogs.book_dialog import BookDialog
from ...services.api_client import ApiClient, ApiError
from ...utils.workers import run_in_threadpool
from ..widgets import create_empty_label


class BooksPage(QWidget):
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
        self.search.setPlaceholderText("Search books...")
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
            for btn in [self.btn_add, self.btn_edit, self.btn_delete]:
                btn.setEnabled(False)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ID", "Title", "Author", "ISBN", "Available/Total"])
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
        worker = run_in_threadpool(self.api.request, "get", "/api/books/", params=params)
        worker.signals.result.connect(self._populate)
        worker.signals.error.connect(self._error)
        worker.signals.finished.connect(lambda: self.set_loading(False))

    def _populate(self, data):
        books = data if isinstance(data, list) else data.get("results", data if data else [])
        self.table.setRowCount(0)
        if not books:
            self.empty_label.show()
            return
        self.empty_label.hide()
        for row, book in enumerate(books):
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(book.get("id", ""))))
            self.table.setItem(row, 1, QTableWidgetItem(book.get("title", "")))
            self.table.setItem(row, 2, QTableWidgetItem(book.get("author", "")))
            self.table.setItem(row, 3, QTableWidgetItem(book.get("isbn", "")))
            avail = book.get("available_copies", book.get("available", ""))
            total = book.get("total_copies", book.get("total", ""))
            self.table.setItem(row, 4, QTableWidgetItem(f"{avail}/{total}"))

    def _selected_book(self):
        idx = self.table.currentRow()
        if idx < 0:
            QMessageBox.information(self, "Select", "Select a book row")
            return None
        return self.table.item(idx, 0).text()

    def _add(self):
        dlg = BookDialog(self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            payload = dlg.payload()
            self.set_loading(True)
            worker = run_in_threadpool(self.api.request, "post", "/api/books/", json=payload)
            worker.signals.result.connect(lambda _: self.refresh())
            worker.signals.error.connect(self._error)
            worker.signals.finished.connect(lambda: self.set_loading(False))

    def _edit(self):
        book_id = self._selected_book()
        if not book_id:
            return
        self.set_loading(True)
        fetch_worker = run_in_threadpool(self.api.request, "get", f"/api/books/{book_id}/")
        fetch_worker.signals.result.connect(lambda data: self._show_edit_dialog(book_id, data))
        fetch_worker.signals.error.connect(self._error)
        fetch_worker.signals.finished.connect(lambda: self.set_loading(False))

    def _show_edit_dialog(self, book_id, data):
        dlg = BookDialog(self, book=data)
        if dlg.exec() == dlg.DialogCode.Accepted:
            payload = dlg.payload()
            self.set_loading(True)
            worker = run_in_threadpool(self.api.request, "patch", f"/api/books/{book_id}/", json=payload)
            worker.signals.result.connect(lambda _: self.refresh())
            worker.signals.error.connect(self._error)
            worker.signals.finished.connect(lambda: self.set_loading(False))

    def _delete(self):
        book_id = self._selected_book()
        if not book_id:
            return
        ok = QMessageBox.question(self, "Confirm", "Delete this book?")
        if ok != QMessageBox.StandardButton.Yes:
            return
        self.set_loading(True)
        worker = run_in_threadpool(self.api.request, "delete", f"/api/books/{book_id}/")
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
