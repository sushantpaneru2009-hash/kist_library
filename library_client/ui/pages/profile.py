from PyQt6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget, QMessageBox
from PyQt6.QtCore import Qt

from ...services.api_client import ApiClient


def _mask(token: str | None, show: int = 4) -> str:
    if not token:
        return "(none)"
    if len(token) <= show * 2:
        return token
    return f"{token[:show]}...{token[-show:]}"


class ProfilePage(QWidget):
    def __init__(self, api: ApiClient, parent=None):
        super().__init__(parent)
        self.api = api
        self.user_profile = None
        self._build_ui()
        self._load_profile()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.lbl_username = QLabel()
        self.lbl_full_name = QLabel()
        self.lbl_phone = QLabel()
        self.lbl_email = QLabel()
        self.lbl_role = QLabel()
        self.lbl_access = QLabel()
        self.lbl_refresh = QLabel()
        self.lbl_persist = QLabel()

        for lbl in [
            self.lbl_full_name,
            self.lbl_username,
            self.lbl_phone,
            self.lbl_email,
            self.lbl_role,
            self.lbl_access,
            self.lbl_refresh,
            self.lbl_persist,
        ]:
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(lbl)

        self.btn_clear = QPushButton("Clear saved session")
        self.btn_clear.clicked.connect(self._clear_session)
        layout.addWidget(self.btn_clear)
        layout.addStretch()

    def _load_profile(self):
        # Try to fetch /api/auth/me/ if backend supports; otherwise use tokens
        # If fails, fall back gracefully
        try:
            data = self.api.request("get", "/api/auth/me/")
            if isinstance(data, dict):
                self.user_profile = data
        except Exception:
            self.user_profile = None
        self._refresh_labels()

    def _refresh_labels(self):
        tokens = self.api.session.tokens
        full_name = None
        phone = None
        email = None
        if self.user_profile:
            full_name = self.user_profile.get("full_name") or self.user_profile.get("name")
            phone = self.user_profile.get("phone")
            email = self.user_profile.get("email")

        self.lbl_full_name.setText(f"Name: {full_name or '(unknown)'}")
        self.lbl_username.setText(f"Username: {tokens.username or '(unknown)'}")
        self.lbl_phone.setText(f"Phone: {phone or '(unknown)'}")
        self.lbl_email.setText(f"Email: {email or '(unknown)'}")
        self.lbl_role.setText(f"Role: {tokens.role or '(unknown)'}")
        self.lbl_access.setText(f"Access token: {_mask(tokens.access)}")
        self.lbl_refresh.setText(f"Refresh token: {_mask(tokens.refresh)}")
        self.lbl_persist.setText(f"Remember me: {'Yes' if self.api.session.persist else 'No'}")

    def _clear_session(self):
        confirm = QMessageBox.question(
            self,
            "Clear session",
            "Remove saved tokens on this device? You will stay logged in until the app closes.",
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self.api.session.clear()
        self._refresh_labels()
        parent = self.window()
        if hasattr(parent, "show_status"):
            parent.show_status("Local session cleared", 3000)
