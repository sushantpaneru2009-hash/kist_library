from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from ..services.api_client import ApiClient, get_api_client
from .pages.dashboard import DashboardPage
from .pages.members import MembersPage
from .pages.books import BooksPage
from .pages.transactions import TransactionsPage
from .pages.fines import FinesPage
from .pages.users import UsersPage


class MainWindow(QMainWindow):
    def __init__(self, login_data: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Library Client")
        self.role = login_data.get("role")
        self.username = login_data.get("username")
        self.api: ApiClient = get_api_client()
        self._build_ui()
        self._connect()

    # UI build
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)

        # Sidebar
        self.nav = QListWidget()
        for item in ["Dashboard", "Members", "Books", "Transactions", "Fines", "Users", "Logout"]:
            QListWidgetItem(item, self.nav)
        layout.addWidget(self.nav, 1)

        # Stack
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 4)

        # Pages
        self.page_map = {}
        self._add_page("Dashboard", DashboardPage(self.api, self))
        self._add_page("Members", MembersPage(self.api, self.role, self))
        self._add_page("Books", BooksPage(self.api, self.role, self))
        self._add_page("Transactions", TransactionsPage(self.api, self.role, self))
        self._add_page("Fines", FinesPage(self.api, self.role, self))
        self._add_page("Users", UsersPage(self.api, self.role, self))

        if self.role != "ADMIN":
            # Hide Users page for non-admin
            item = self.nav.findItems("Users", Qt.MatchFlag.MatchExactly)
            if item:
                row = self.nav.row(item[0])
                self.nav.takeItem(row)

        header_bar = QToolBar()
        header_bar.setMovable(False)
        self.header_label = QLabel(f"Signed in as: {self.username} ({self.role})")
        self.header_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header_bar.addWidget(self.header_label)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, header_bar)

        self.status = self.statusBar()
        self.show_status("Ready")

        self.nav.setCurrentRow(0)
        self.stack.setCurrentWidget(self.page_map["Dashboard"])

    def _add_page(self, name: str, widget: QWidget):
        self.page_map[name] = widget
        self.stack.addWidget(widget)

    def _connect(self):
        self.nav.currentItemChanged.connect(self._handle_nav)

    def _handle_nav(self, current):
        if not current:
            return
        name = current.text()
        if name == "Logout":
            self._logout()
            return
        if name in self.page_map:
            self.stack.setCurrentWidget(self.page_map[name])

    def _logout(self):
        ok = QMessageBox.question(self, "Logout", "Are you sure you want to logout?")
        if ok == QMessageBox.StandardButton.Yes:
            self.api.logout()
            self.close()

    def show_status(self, text: str, timeout: int = 0):
        self.status.showMessage(text, timeout)

    def handle_session_expired(self):
        reply = QMessageBox.warning(
            self,
            "Session expired",
            "Your session expired. Please login again to continue.",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Cancel:
            self.api.logout()
            self.close()
            return
        from .login import LoginDialog

        dlg = LoginDialog(self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            self.api.logout()
            self.close()
            return
        data = dlg.login_data
        self.role = data.get("role")
        self.username = data.get("username")
        # update tokens on existing session
        self.api.session.set_tokens(data)
        self.header_label.setText(f"Signed in as: {self.username} ({self.role})")
        # adjust Users nav visibility based on role
        users_items = self.nav.findItems("Users", Qt.MatchFlag.MatchExactly)
        if self.role != "ADMIN" and users_items:
            row = self.nav.row(users_items[0])
            self.nav.takeItem(row)
        if self.role == "ADMIN" and not users_items:
            logout_item = self.nav.findItems("Logout", Qt.MatchFlag.MatchExactly)
            insert_row = self.nav.count() - 1 if logout_item else self.nav.count()
            self.nav.insertItem(insert_row, "Users")

        self.show_status("Re-authenticated", 3000)
        # refresh visible pages if they expose refresh method
        current = self.stack.currentWidget()
        for page in self.page_map.values():
            if hasattr(page, "refresh"):
                page.refresh()
        self.stack.setCurrentWidget(current)
