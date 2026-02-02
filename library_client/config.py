import os
from pathlib import Path

APP_NAME = "Library Client"
BASE_URL = os.environ.get("LIBRARY_API_BASE", "http://127.0.0.1:8000")
API_TIMEOUT = 10  # seconds

# Session persistence under XDG
XDG_DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
SESSION_DIR = XDG_DATA_HOME / "library_client"
SESSION_FILE = SESSION_DIR / "session.json"

# UI constants
DEFAULT_PAGE_SIZE = 50

