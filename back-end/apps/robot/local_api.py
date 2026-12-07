"""Authenticated API client used by the robot running on the operator's PC."""

import json
from pathlib import Path
from urllib.parse import urlparse

import httpx


class RobotApiError(ValueError):
    pass


def safe_api_url(value):
    parsed = urlparse(value.rstrip("/"))
    if parsed.hostname and (parsed.scheme == "https" or parsed.scheme == "http" and
                            parsed.hostname in ("localhost", "127.0.0.1")):
        return value.rstrip("/")
    raise RobotApiError("Configure SERVE_API_URL com HTTPS, ou HTTP apenas para localhost.")


class RobotApiClient:
    def __init__(self, base_url, *, token="", auth_file=None, transport=None):
        self.auth_file = Path(auth_file) if auth_file else None
        self.tokens = {}
        if self.auth_file and self.auth_file.exists():
            self.tokens = json.loads(self.auth_file.read_text(encoding="utf-8-sig"))
        if token:
            self.tokens["access"] = token
        if not self.tokens.get("access"):
            raise RobotApiError("Configure SERVE_API_TOKEN ou um arquivo de autenticação local.")
        self.client = httpx.Client(base_url=safe_api_url(base_url), timeout=180,
                                   follow_redirects=False, transport=transport)

    def close(self):
        self.client.close()

    def _refresh(self):
        refresh = self.tokens.get("refresh")
        if not refresh:
            raise RobotApiError("Token expirado; faça novo login administrativo.")
        response = self.client.post("/api/auth/refresh/", json={"refresh": refresh})
        if response.status_code != 200:
            raise RobotApiError("Não foi possível renovar o token; faça novo login administrativo.")
        data = response.json()
        self.tokens = {"access": data["access"], "refresh": data.get("refresh", refresh)}
        if self.auth_file:
            temporary = self.auth_file.with_suffix(self.auth_file.suffix + ".tmp")
            temporary.write_text(json.dumps(self.tokens), encoding="utf-8")
            temporary.replace(self.auth_file)

    def request(self, method, path, **kwargs):
        if not path.startswith("/") or path.startswith("//") or urlparse(path).scheme:
            raise RobotApiError("Use um caminho relativo à API configurada.")
        response = self.client.request(method, path, headers={"Authorization": f"Bearer {self.tokens['access']}"}, **kwargs)
        if response.status_code == 401 and self.tokens.get("refresh"):
            self._refresh()
            response = self.client.request(method, path, headers={"Authorization": f"Bearer {self.tokens['access']}"}, **kwargs)
        return response

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def patch(self, path, **kwargs):
        return self.request("PATCH", path, **kwargs)
