from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


load_dotenv()


def _parse_extension_room_map(raw: str) -> dict[str, str]:
    if not raw.strip():
        return {}

    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("WILDKUMAON_EXTENSION_ROOM_MAP must be a JSON object")

    return {str(key).strip(): str(value).strip() for key, value in parsed.items()}


@dataclass(frozen=True)
class Settings:
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    request_backend: str = "memory"
    request_endpoint: str = ""
    request_api_key: str = ""
    pbx_shared_secret: str = ""
    extension_room_map: dict[str, str] = field(default_factory=dict)
    livekit_agent_name: str = "wildkumaon-guest-assistant"
    livekit_room_prefix: str = "pbx"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            api_host=os.getenv("WILDKUMAON_API_HOST", "0.0.0.0"),
            api_port=int(os.getenv("WILDKUMAON_API_PORT", "8000")),
            request_backend=os.getenv("WILDKUMAON_REQUEST_BACKEND", "memory").strip().lower(),
            request_endpoint=os.getenv("WILDKUMAON_REQUEST_ENDPOINT", "").strip(),
            request_api_key=os.getenv("WILDKUMAON_REQUEST_API_KEY", "").strip(),
            pbx_shared_secret=os.getenv("WILDKUMAON_PBX_SHARED_SECRET", "").strip(),
            extension_room_map=_parse_extension_room_map(os.getenv("WILDKUMAON_EXTENSION_ROOM_MAP", "")),
            livekit_agent_name=os.getenv("WILDKUMAON_LIVEKIT_AGENT_NAME", "wildkumaon-guest-assistant").strip(),
            livekit_room_prefix=os.getenv("WILDKUMAON_LIVEKIT_ROOM_PREFIX", "pbx").strip(),
        )


settings = Settings.from_env()
