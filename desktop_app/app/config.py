import os
from dataclasses import dataclass


@dataclass
class Settings:
    """Application configuration."""

    api_base_url: str = os.getenv("API_BASE_URL", "http://localhost:8000")
    token_path: str = os.path.join(
        os.path.expanduser("~"), ".eece430l_desktop_token.json"
    )
    request_timeout: int = 10


settings = Settings()
