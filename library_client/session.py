import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict

from . import config


def _ensure_session_dir():
    config.SESSION_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class TokenBundle:
    access: Optional[str] = None
    refresh: Optional[str] = None
    role: Optional[str] = None
    username: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict) -> "TokenBundle":
        return cls(
            access=data.get("access"),
            refresh=data.get("refresh"),
            role=data.get("role"),
            username=data.get("username"),
        )

    def to_dict(self) -> Dict:
        return {
            "access": self.access,
            "refresh": self.refresh,
            "role": self.role,
            "username": self.username,
        }


class SessionManager:
    """Persists JWT tokens to disk when remember_me is enabled."""

    def __init__(self, persist: bool = True):
        self.persist = persist
        self.tokens: TokenBundle = TokenBundle()
        if persist:
            self.load()

    def load(self) -> None:
        if not config.SESSION_FILE.exists():
            return
        try:
            data = json.loads(config.SESSION_FILE.read_text())
            self.tokens = TokenBundle.from_dict(data)
        except Exception:
            self.tokens = TokenBundle()

    def save(self) -> None:
        if not self.persist:
            return
        _ensure_session_dir()
        config.SESSION_FILE.write_text(json.dumps(self.tokens.to_dict()))

    def clear(self) -> None:
        self.tokens = TokenBundle()
        if config.SESSION_FILE.exists():
            try:
                config.SESSION_FILE.unlink()
            except Exception:
                pass

    def set_tokens(self, data: Dict, persist_override: Optional[bool] = None) -> None:
        self.tokens = TokenBundle.from_dict(data)
        if persist_override is not None:
            self.persist = persist_override
        self.save()

    def has_refresh(self) -> bool:
        return bool(self.tokens.refresh)

    def has_access(self) -> bool:
        return bool(self.tokens.access)

