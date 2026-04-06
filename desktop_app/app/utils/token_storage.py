import json
import os
from typing import Optional

from app.config import settings
from app.models import AuthTokens


def save_tokens(tokens: AuthTokens) -> None:
    data = {"access_token": tokens.access_token, "refresh_token": tokens.refresh_token}
    with open(settings.token_path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def load_tokens() -> Optional[AuthTokens]:
    if not os.path.exists(settings.token_path):
        return None
    try:
        with open(settings.token_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return AuthTokens(
                access_token=data.get("access_token", ""),
                refresh_token=data.get("refresh_token"),
            )
    except (json.JSONDecodeError, OSError):
        return None


def clear_tokens() -> None:
    if os.path.exists(settings.token_path):
        os.remove(settings.token_path)
