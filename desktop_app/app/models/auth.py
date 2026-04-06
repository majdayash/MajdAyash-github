from dataclasses import dataclass
from typing import Optional


@dataclass
class UserCredentials:
    email: str
    password: str


@dataclass
class AuthTokens:
    access_token: str
    refresh_token: Optional[str] = None
