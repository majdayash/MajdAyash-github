from typing import Optional

from app.models import AuthTokens, UserCredentials
from app.services.api_client import APIClient
from app.utils import token_storage


class AuthService:
    def __init__(self, client: Optional[APIClient] = None):
        self.client = client or APIClient()

    def login(self, creds: UserCredentials) -> AuthTokens:
        data = self.client.post(
            "/auth/login",
            json={"user_name": creds.email, "password": creds.password},
        )
        tokens = AuthTokens(
            access_token=data.get("access_token") or data.get("token") or "",
            refresh_token=data.get("refresh_token"),
        )
        token_storage.save_tokens(tokens)
        return tokens

    def register(self, creds: UserCredentials) -> AuthTokens:
        data = self.client.post(
            "/auth/register",
            json={"user_name": creds.email, "password": creds.password},
        )
        tokens = AuthTokens(
            access_token=data.get("access_token") or data.get("token") or "",
            refresh_token=data.get("refresh_token"),
        )
        token_storage.save_tokens(tokens)
        return tokens

    def logout(self) -> None:
        # Backend has no explicit logout; just clear local tokens.
        token_storage.clear_tokens()
