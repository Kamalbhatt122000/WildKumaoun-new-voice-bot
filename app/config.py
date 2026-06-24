from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    request_backend: str = "memory"
    request_endpoint: str = ""
    request_api_key: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            api_host=os.getenv("WILDKUMAON_API_HOST", "0.0.0.0"),
            api_port=int(os.getenv("WILDKUMAON_API_PORT", "8000")),
            request_backend=os.getenv("WILDKUMAON_REQUEST_BACKEND", "memory").strip().lower(),
            request_endpoint=os.getenv("WILDKUMAON_REQUEST_ENDPOINT", "").strip(),
            request_api_key=os.getenv("WILDKUMAON_REQUEST_API_KEY", "").strip(),
        )


settings = Settings.from_env()
