from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QMessageBox, QSpinBox, QVBoxLayout

from ...utils import validators


class BookDialog(QDialog):
    def __init__(self, parent=None, book=None, readonly=False):
        super().__init__(parent)
        self.book = book or {}
        self.readonly = readonly
        self.setWindowTitle("Book")
        self._build_ui()
        self._populate()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        self.form = QFormLayout()
        self.title_edit = QLineEdit()
        self.author_edit = QLineEdit()
        self.isbn_edit = QLineEdit()
        self.total_spin = QSpinBox()
        self.total_spin.setRange(1, 10000)
        self.total_spin.setValue(1)
        self.form.addRow("Title", self.title_edit)
        self.form.addRow("Author", self.author_edit)
        self.form.addRow("ISBN", self.isbn_edit)
        self.form.addRow("Total copies", self.total_spin)
        layout.addLayout(self.form)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        if self.readonly:
            self.buttons.button(QDialogButtonBox.StandardButton.Ok).setDisabled(True)
        layout.addWidget(self.buttons)
        self.buttons.accepted.connect(self._validate)
        self.buttons.rejected.connect(self.reject)

    def _populate(self):
        if not self.book:
            return
        self.title_edit.setText(self.book.get("title", ""))
        self.author_edit.setText(self.book.get("author", ""))
        self.isbn_edit.setText(self.book.get("isbn", ""))
        total = self.book.get("total_copies") or self.book.get("total")
        if total:
            self.total_spin.setValue(int(total))
        if self.readonly:
            for widget in [self.title_edit, self.author_edit, self.isbn_edit, self.total_spin]:
                widget.setDisabled(True)

    def _validate(self):
        errors = [validators.required(self.title_edit.text(), "Title")]
        errors = [e for e in errors if e]
        if errors:
            QMessageBox.warning(self, "Validation", "\n".join(errors))
            return
        self.accept()

    def payload(self):
        return {
            "title": self.title_edit.text().strip(),
            "author": self.author_edit.text().strip(),
            "isbn": self.isbn_edit.text().strip(),
            "total_copies": self.total_spin.value(),
        }

