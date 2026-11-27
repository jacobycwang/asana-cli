import os
import time
from typing import Any

import httpx

from asn.output import hint

BASE_URL_ENV = "ASANA_BASE_URL"
DEFAULT_BASE_URL = "https://app.asana.com/api/1.0"
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
DEFAULT_RETRY_AFTER = 30.0
MAX_RETRY_AFTER = 120.0
MAX_ERROR_BODY = 400
PAGE_LIMIT = 100
DEFAULT_MAX_PAGES = 100
API_APP_MARKER = "requires an api app"


def base_url() -> str:
    return (os.environ.get(BASE_URL_ENV) or DEFAULT_BASE_URL).rstrip("/")


def normalize_path(path: str, base: str) -> str:
    """Accept '/tasks/1', 'tasks/1', '/api/1.0/tasks/1' or a full URL; return '/tasks/1'."""
    if path.startswith(base):
        path = path[len(base) :]
    elif path.startswith(("http://", "https://")):
        path = "/" + path.split("://", 1)[1].partition("/")[2]
    path = "/" + path.lstrip("/")
    if path.startswith("/api/1.0/"):
        path = path[len("/api/1.0") :]
    return path


class APIError(Exception):
    """Transport or API failure. status 0 means the request never reached Asana."""

    def __init__(self, status: int, messages: list[str], body: str = "") -> None:
        self.status = status
        self.messages = messages
        self.body = body
        detail = "; ".join(messages) if messages else body[:MAX_ERROR_BODY]
        super().__init__(detail if status == 0 else f"Asana returned {status}: {detail}")

    @property
    def is_mcp_app_token(self) -> bool:
        text = " ".join(self.messages).lower() or self.body.lower()
        return self.status == 401 and API_APP_MARKER in text


class AsanaClient:
    def __init__(
        self,
        token: str,
        base: str | None = None,
        max_retries: int = 4,
        client: httpx.Client | None = None,
    ) -> None:
        self.base = (base or base_url()).rstrip("/")
        self._token = token
        self.max_retries = max_retries
        self.client = client or httpx.Client(timeout=60.0)

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return self.request("GET", path, params=params)

    def post(self, path: str, body: Any = None, params: dict[str, Any] | None = None) -> Any:
        return self.request("POST", path, params=params, json=body)

    def get_data(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return self.get(path, params).get("data")

    def paginate(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int = DEFAULT_MAX_PAGES,
    ) -> list[Any]:
        """Follow next_page.offset and return the merged `data` items."""
        query = dict(params or {})
        query.setdefault("limit", PAGE_LIMIT)
        merged: list[Any] = []
        for _ in range(max_pages):
            payload = self.get(path, query)
            data = payload.get("data") if isinstance(payload, dict) else payload
            if not isinstance(data, list):
                return data
            merged.extend(data)
            offset = ((payload.get("next_page") or {}) if isinstance(payload, dict) else {}).get(
                "offset"
            )
            if not offset:
                return merged
            query["offset"] = offset
        hint(f"warning: stopped after {max_pages} pages ({len(merged)} items); more remain")
        return merged

    def request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json: Any = None,
    ) -> Any:
        path = normalize_path(path, self.base)
        url = self.base + path
        hint(f"-> {method} {path}")
        attempt = 0
        while True:
            attempt += 1
            try:
                response = self.client.request(
                    method,
                    url,
                    params=params or None,
                    json=json,
                    headers={
                        "Authorization": f"Bearer {self._token}",
                        "Accept": "application/json",
                    },
                )
            except httpx.HTTPError as exc:
                raise APIError(0, [f"could not reach {self.base}: {type(exc).__name__}"]) from exc
            if response.status_code < 300:
                return _decode(response)
            if response.status_code not in RETRY_STATUSES or attempt >= self.max_retries:
                raise APIError(response.status_code, _messages(response), response.text)
            wait = _backoff(response, attempt)
            hint(f"   {response.status_code}; retrying in {wait:g}s")
            time.sleep(wait)

    def close(self) -> None:
        self.client.close()


def _decode(response: httpx.Response) -> Any:
    if not response.content:
        return {}
    try:
        return response.json()
    except ValueError:
        return {"raw": response.text}


def _messages(response: httpx.Response) -> list[str]:
    try:
        payload = response.json()
    except ValueError:
        return []
    errors = payload.get("errors") if isinstance(payload, dict) else None
    out: list[str] = []
    for err in errors or []:
        if isinstance(err, dict) and err.get("message"):
            out.append(str(err["message"]))
    return out


def _backoff(response: httpx.Response, attempt: int) -> float:
    raw = response.headers.get("Retry-After")
    if raw is not None:
        try:
            return min(max(float(raw), 0.0), MAX_RETRY_AFTER)
        except ValueError:
            pass
    if response.status_code == 429:
        return DEFAULT_RETRY_AFTER
    return float(2 ** (attempt - 1))
