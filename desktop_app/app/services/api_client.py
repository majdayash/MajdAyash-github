import requests
from typing import Any, Dict, Optional

from app.config import settings
from app.utils import token_storage


class APIClient:
    """Lightweight HTTP client that attaches JWT token and handles basic errors."""

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = (base_url or settings.api_base_url).rstrip("/")

    def _headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        tokens = token_storage.load_tokens()
        if tokens and tokens.access_token:
            headers["Authorization"] = f"Bearer {tokens.access_token}"
        return headers

    def _handle_response(self, resp: requests.Response) -> Any:
        if resp.status_code in (400, 401, 403, 429):
            try:
                detail = resp.json()
            except Exception:
                detail = resp.text
            friendly = {
                400: "Validation error",
                401: "Unauthorized",
                403: "Forbidden",
                429: "Rate limit exceeded",
            }.get(resp.status_code, "Error")
            message = {"message": friendly, "detail": detail}
            if resp.status_code == 401:
                # Token invalid/expired: force local logout
                token_storage.clear_tokens()
                raise TokenExpiredError(resp.status_code, message)
            raise APIClientError(resp.status_code, message)
        resp.raise_for_status()
        if resp.content:
            try:
                return resp.json()
            except ValueError:
                return resp.content
        return None

    def get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        resp = requests.get(
            f"{self.base_url}{path}",
            headers=self._headers(),
            params=params,
            timeout=settings.request_timeout,
        )
        return self._handle_response(resp)

    def post(
        self,
        path: str,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
    ) -> Any:
        resp = requests.post(
            f"{self.base_url}{path}",
            headers=self._headers(),
            data=data,
            json=json,
            timeout=settings.request_timeout,
        )
        return self._handle_response(resp)


class APIClientError(Exception):
    def __init__(self, status_code: int, detail: Any):
        super().__init__(f"API error {status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail


class TokenExpiredError(APIClientError):
    """Specific 401 meaning token is invalid/expired."""
