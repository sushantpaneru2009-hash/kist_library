from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt


class DashboardPage(QWidget):
    def __init__(self, api, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        label = QLabel("Welcome to Library Management Desktop Client")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        layout.addStretch()

