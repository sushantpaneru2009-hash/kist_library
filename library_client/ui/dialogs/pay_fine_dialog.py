from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QDoubleSpinBox, QVBoxLayout


class PayFineDialog(QDialog):
    def __init__(self, outstanding: float, parent=None):
        super().__init__(parent)
        self.outstanding = outstanding
        self.setWindowTitle("Pay Fine")
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.info = QLabel(f"Outstanding: {self.outstanding}")
        self.amount = QDoubleSpinBox()
        self.amount.setDecimals(2)
        self.amount.setRange(0, float(self.outstanding))
        self.amount.setValue(float(self.outstanding))
        form.addRow(self.info)
        form.addRow("Amount to pay", self.amount)
        layout.addLayout(form)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(self.buttons)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

    def payload(self):
        return {"amount_paid": f"{self.amount.value():.2f}"}

