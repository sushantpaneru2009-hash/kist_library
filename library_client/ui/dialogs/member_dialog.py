from PyQt6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QMessageBox, QVBoxLayout

from ...utils import validators


class MemberDialog(QDialog):
    def __init__(self, parent=None, member=None):
        super().__init__(parent)
        self.setWindowTitle("Member")
        self.member = member or {}
        self._build_ui()
        self._populate()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        self.form = QFormLayout()
        self.name = QLineEdit()
        self.phone = QLineEdit()
        self.email = QLineEdit()
        self.active = QCheckBox("Active")
        self.active.setChecked(True)
        self.form.addRow("Name", self.name)
        self.form.addRow("Phone", self.phone)
        self.form.addRow("Email", self.email)
        self.form.addRow("", self.active)
        layout.addLayout(self.form)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(self.buttons)
        self.buttons.accepted.connect(self._validate)
        self.buttons.rejected.connect(self.reject)

    def _populate(self):
        if not self.member:
            return
        self.name.setText(self.member.get("name", ""))
        self.phone.setText(self.member.get("phone", ""))
        self.email.setText(self.member.get("email", ""))
        self.active.setChecked(bool(self.member.get("is_active", True)))

    def _validate(self):
        errors = [validators.required(self.name.text(), "Name")]
        errors = [e for e in errors if e]
        if errors:
            QMessageBox.warning(self, "Validation", "\n".join(errors))
            return
        self.accept()

    def get_payload(self):
        return {
            "name": self.name.text().strip(),
            "phone": self.phone.text().strip(),
            "email": self.email.text().strip(),
            "is_active": self.active.isChecked(),
        }

