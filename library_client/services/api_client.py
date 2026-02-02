import threading
from typing import Any, Dict, Optional

import requests

from .. import config
from ..session import SessionManager, TokenBundle


class ApiError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None, payload: Optional[dict] = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}


class ApiClient:
    """HTTP client with JWT handling and auto-refresh."""

    def __init__(self, session: SessionManager):
        self.session = session
        self.base_url = config.BASE_URL.rstrip("/")
        self._lock = threading.Lock()

    # ------------ Auth helpers ------------
    def login(self, username: str, password: str) -> Dict[str, Any]:
        payload = {"username": username, "password": password}
        data = self._raw_request("post", "/api/auth/login/", json=payload)
        self.session.set_tokens(data)
        return data

    def logout(self) -> None:
        self.session.clear()

    def _refresh_access(self) -> bool:
        if not self.session.tokens.refresh:
            return False
        try:
            data = self._raw_request(
                "post", "/api/auth/refresh/", json={"refresh": self.session.tokens.refresh}, attach_auth=False
            )
        except ApiError:
            return False
        self.session.tokens.access = data.get("access")
        self.session.save()
        return True

    # ------------ Low-level request ------------
    def _build_url(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        if not path.startswith("/"):
            path = "/" + path
        return f"{self.base_url}{path}"

    def _headers(self, attach_auth: bool = True) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if attach_auth and self.session.tokens.access:
            headers["Authorization"] = f"Bearer {self.session.tokens.access}"
        return headers

    def _raw_request(self, method: str, path: str, attach_auth: bool = True, **kwargs) -> Dict[str, Any]:
        url = self._build_url(path)
        try:
            resp = requests.request(method, url, headers=self._headers(attach_auth), timeout=config.API_TIMEOUT, **kwargs)
        except requests.RequestException as exc:
            raise ApiError("Network error: " + str(exc), None)

        if resp.status_code >= 400:
            try:
                error_payload = resp.json()
            except ValueError:
                error_payload = {"detail": resp.text}
            message = None
            if isinstance(error_payload, dict):
                if "detail" in error_payload:
                    message = error_payload.get("detail")
                else:
                    # pick first field error
                    for val in error_payload.values():
                        if isinstance(val, list) and val:
                            message = str(val[0])
                            break
                        if isinstance(val, str):
                            message = val
                            break
            elif isinstance(error_payload, list) and error_payload:
                message = str(error_payload[0])
            if not message:
                message = "Request failed"
            raise ApiError(message, resp.status_code, error_payload)

        try:
            return resp.json()
        except ValueError:
            return {}

    def request(self, method: str, path: str, **kwargs) -> Dict[str, Any]:
        """High-level request that retries once after refresh on 401."""
        try:
            return self._raw_request(method, path, **kwargs)
        except ApiError as exc:
            if exc.status_code == 401:
                with self._lock:
                    refreshed = self._refresh_access()
                if refreshed:
                    return self._raw_request(method, path, **kwargs)
                # refresh failed -> force logout
                self.logout()
                raise ApiError("Session expired. Please login again.", 401)
            raise


# Convenience factory
_client_cache: Optional[ApiClient] = None


def get_api_client(remember_me: bool = True) -> ApiClient:
    """Singleton-style accessor. Keeps the same client once created."""
    global _client_cache
    if _client_cache is None:
        session = SessionManager(persist=remember_me)
        _client_cache = ApiClient(session)
    return _client_cache
