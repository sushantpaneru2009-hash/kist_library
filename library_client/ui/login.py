from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QLabel,
    QMessageBox,
    QVBoxLayout,
)

from ..services.api_client import ApiClient, ApiError, get_api_client
from ..utils.workers import run_in_threadpool


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Library Login")
        self.api: ApiClient | None = None
        self._build_ui()
        self._connect()
        self.login_data = None

    def _build_ui(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.username = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.remember = QCheckBox("Remember me")
        self.status = QLabel()
        self.status.setStyleSheet("color: red")

        form.addRow("Username", self.username)
        form.addRow("Password", self.password)
        form.addRow("", self.remember)

        layout.addLayout(form)
        layout.addWidget(self.status)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(self.buttons)

    def _connect(self):
        self.buttons.accepted.connect(self.attempt_login)
        self.buttons.rejected.connect(self.reject)

    def attempt_login(self):
        user = self.username.text().strip()
        pwd = self.password.text().strip()
        if not user or not pwd:
            QMessageBox.warning(self, "Missing", "Username and password are required")
            return
        remember_me = self.remember.isChecked()
        self.status.setText("Logging in...")
        self.buttons.setEnabled(False)

        # Create ApiClient with remember flag
        self.api = get_api_client(remember_me)

        worker = run_in_threadpool(self.api.login, user, pwd)
        worker.signals.result.connect(self._on_success)
        worker.signals.error.connect(self._on_error)
        worker.signals.finished.connect(lambda: self.buttons.setEnabled(True))

    def _on_success(self, data):
        self.login_data = data
        self.status.setText("")
        self.accept()

    def _on_error(self, err):
        msg = str(err)
        self.status.setText(msg)
        QMessageBox.critical(self, "Login failed", msg)
