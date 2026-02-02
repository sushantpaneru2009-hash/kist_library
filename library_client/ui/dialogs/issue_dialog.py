from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ...services.api_client import ApiClient, ApiError
from ...utils.workers import run_in_threadpool


class IssueDialog(QDialog):
    def __init__(self, api: ApiClient, parent=None):
        super().__init__(parent)
        self.api = api
        self.selected_member = None
        self.selected_book = None
        self.setWindowTitle("Issue Book")
        self._build_ui()
        self._connect()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # Member search
        m_row = QHBoxLayout()
        self.member_query = QLineEdit()
        self.member_query.setPlaceholderText("Search member by name/phone")
        self.btn_member_search = QPushButton("Search Member")
        m_row.addWidget(self.member_query)
        m_row.addWidget(self.btn_member_search)
        layout.addLayout(m_row)

        self.member_table = QTableWidget(0, 3)
        self.member_table.setHorizontalHeaderLabels(["ID", "Name", "Phone"])
        self.member_table.setSelectionBehavior(self.member_table.SelectionBehavior.SelectRows)
        self.member_table.setEditTriggers(self.member_table.EditTrigger.NoEditTriggers)
        layout.addWidget(QLabel("Select Member"))
        layout.addWidget(self.member_table)

        # Book search
        b_row = QHBoxLayout()
        self.book_query = QLineEdit()
        self.book_query.setPlaceholderText("Search book by title/author")
        self.btn_book_search = QPushButton("Search Book")
        b_row.addWidget(self.book_query)
        b_row.addWidget(self.btn_book_search)
        layout.addLayout(b_row)

        self.book_table = QTableWidget(0, 4)
        self.book_table.setHorizontalHeaderLabels(["ID", "Title", "Author", "Available"])
        self.book_table.setSelectionBehavior(self.book_table.SelectionBehavior.SelectRows)
        self.book_table.setEditTriggers(self.book_table.EditTrigger.NoEditTriggers)
        layout.addWidget(QLabel("Select Book"))
        layout.addWidget(self.book_table)

        form = QFormLayout()
        self.due_days = QSpinBox()
        self.due_days.setRange(1, 60)
        self.due_days.setValue(14)
        form.addRow("Due days", self.due_days)
        layout.addLayout(form)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(self.buttons)

    def _connect(self):
        self.btn_member_search.clicked.connect(self.search_members)
        self.btn_book_search.clicked.connect(self.search_books)
        self.member_table.itemSelectionChanged.connect(self._member_selected)
        self.book_table.itemSelectionChanged.connect(self._book_selected)
        self.buttons.accepted.connect(self._accept)
        self.buttons.rejected.connect(self.reject)

    def _member_selected(self):
        idx = self.member_table.currentRow()
        if idx >= 0:
            self.selected_member = self.member_table.item(idx, 0).text()

    def _book_selected(self):
        idx = self.book_table.currentRow()
        if idx >= 0:
            self.selected_book = self.book_table.item(idx, 0).text()

    def search_members(self):
        q = self.member_query.text().strip()
        params = {"search": q} if q else {}
        self.btn_member_search.setDisabled(True)
        worker = run_in_threadpool(self.api.request, "get", "/api/members/", params=params)
        worker.signals.result.connect(self._populate_members)
        worker.signals.error.connect(self._error)
        worker.signals.finished.connect(lambda: self.btn_member_search.setDisabled(False))

    def _populate_members(self, data):
        items = data if isinstance(data, list) else data.get("results", data if data else [])
        self.member_table.setRowCount(0)
        for row, m in enumerate(items):
            self.member_table.insertRow(row)
            self.member_table.setItem(row, 0, QTableWidgetItem(str(m.get("id", ""))))
            self.member_table.setItem(row, 1, QTableWidgetItem(m.get("name", "")))
            self.member_table.setItem(row, 2, QTableWidgetItem(m.get("phone", "")))

    def search_books(self):
        q = self.book_query.text().strip()
        params = {"search": q} if q else {}
        self.btn_book_search.setDisabled(True)
        worker = run_in_threadpool(self.api.request, "get", "/api/books/", params=params)
        worker.signals.result.connect(self._populate_books)
        worker.signals.error.connect(self._error)
        worker.signals.finished.connect(lambda: self.btn_book_search.setDisabled(False))

    def _populate_books(self, data):
        items = data if isinstance(data, list) else data.get("results", data if data else [])
        self.book_table.setRowCount(0)
        for b in items:
            avail = b.get("available_copies", b.get("available", 0))
            if avail == 0:
                continue  # only show available copies
            row = self.book_table.rowCount()
            self.book_table.insertRow(row)
            self.book_table.setItem(row, 0, QTableWidgetItem(str(b.get("id", ""))))
            self.book_table.setItem(row, 1, QTableWidgetItem(b.get("title", "")))
            self.book_table.setItem(row, 2, QTableWidgetItem(b.get("author", "")))
            self.book_table.setItem(row, 3, QTableWidgetItem(str(avail)))

    def _accept(self):
        if not self.selected_member or not self.selected_book:
            QMessageBox.warning(self, "Select", "Choose a member and a book")
            return
        self.accept()

    def payload(self):
        return {
            "member_id": int(self.selected_member),
            "book_id": int(self.selected_book),
            "due_days": int(self.due_days.value()),
        }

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
