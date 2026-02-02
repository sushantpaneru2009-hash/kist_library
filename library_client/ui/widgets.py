from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget, QProgressBar
from PyQt6.QtCore import Qt


def create_empty_label(text: str = "No data") -> QLabel:
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


class LoadingOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout = QVBoxLayout(self)
        layout.addStretch()
        self.label = QLabel("Loading...")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        layout.addWidget(self.label)
        layout.addWidget(self.bar)
        layout.addStretch()
        self.hide()

    def start(self, text: str = "Loading..."):
        self.label.setText(text)
        self.show()
        if self.parent():
            self.resize(self.parent().size())

    def stop(self):
        self.hide()

