"""Runtime configuration for the agent, read from the environment.

Mirrors the API's `.env` convention: copy `.env.example` to `.env` and adjust.
"""

import os
from dataclasses import dataclass
from pathlib import Path

_REQUIRED = ("SENTINEL_AGENT_EMAIL", "SENTINEL_AGENT_PASSWORD", "SENTINEL_APP_ID")


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader so the agent needs no extra dependency to read a file."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(frozen=True)
class Config:
    api_url: str
    email: str
    password: str
    app_id: str
    interval: int
    timeout: float

    @classmethod
    def from_env(cls) -> "Config":
        _load_dotenv(Path(".env"))
        missing = [key for key in _REQUIRED if not os.environ.get(key)]
        if missing:
            raise SystemExit(f"Missing required environment variables: {', '.join(missing)}")
        return cls(
            api_url=os.environ.get("SENTINEL_API_URL", "http://localhost:8000").rstrip("/"),
            email=os.environ["SENTINEL_AGENT_EMAIL"],
            password=os.environ["SENTINEL_AGENT_PASSWORD"],
            app_id=os.environ["SENTINEL_APP_ID"],
            interval=int(os.environ.get("SENTINEL_AGENT_INTERVAL", "5")),
            timeout=float(os.environ.get("SENTINEL_AGENT_TIMEOUT", "10")),
        )
