import sys
import pathlib
from PyQt6.QtWidgets import QApplication

# Allow running both as package (`python -m library_client.app`) and as script (`python app.py`)
if __package__ is None or __package__ == "":
    sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent))

from library_client.session import SessionManager
from library_client.services.api_client import get_api_client
from library_client.ui.login import LoginDialog
from library_client.ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)

    # Try to load persisted session
    session = SessionManager(persist=True)
    client = get_api_client(remember_me=True)
    login_data = None
    if session.tokens.access and session.tokens.role:
        login_data = session.tokens.to_dict()

    if not login_data:
        dlg = LoginDialog()
        if dlg.exec() != dlg.DialogCode.Accepted:
            sys.exit(0)
        login_data = dlg.login_data

    window = MainWindow(login_data)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
