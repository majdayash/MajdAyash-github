from dataclasses import dataclass
from typing import Optional

from app.models import AuthTokens


@dataclass
class SessionState:
    tokens: Optional[AuthTokens] = None

    @property
    def is_authenticated(self) -> bool:
        return bool(self.tokens and self.tokens.access_token)


session = SessionState()
