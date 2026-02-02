from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from ...utils import validators


class UserDialog(QDialog):
    def __init__(self, mode: str = "create", user=None, parent=None):
        super().__init__(parent)
        self.mode = mode
        self.user = user or {}
        self.setWindowTitle("User" if mode == "create" else "Reset Password")
        self._build_ui()
        self._populate()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        self.form = QFormLayout()
        self.username = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.role = QComboBox()
        self.role.addItems(["ADMIN", "LIBRARIAN"])
        self.active = QCheckBox("Active")
        self.active.setChecked(True)

        if self.mode == "create":
            self.form.addRow("Username", self.username)
            self.form.addRow("Password", self.password)
            self.form.addRow("Role", self.role)
            self.form.addRow("", self.active)
        else:
            self.form.addRow("New Password", self.password)

        layout.addLayout(self.form)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(self.buttons)
        self.buttons.accepted.connect(self._validate)
        self.buttons.rejected.connect(self.reject)

    def _populate(self):
        if self.mode == "create":
            return
        # password reset mode can show username read-only
        if self.user:
            self.username.setText(self.user.get("username", ""))
            self.username.setDisabled(True)

    def _validate(self):
        if self.mode == "create":
            errors = [
                validators.required(self.username.text(), "Username"),
                validators.required(self.password.text(), "Password"),
            ]
        else:
            errors = [validators.required(self.password.text(), "Password")]
        errors = [e for e in errors if e]
        if errors:
            QMessageBox.warning(self, "Validation", "\n".join(errors))
            return
        self.accept()

    def payload(self):
        if self.mode == "create":
            return {
                "username": self.username.text().strip(),
                "password": self.password.text().strip(),
                "role": self.role.currentText(),
                "is_active": self.active.isChecked(),
            }
        return {"password": self.password.text().strip()}

