from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import count
from pathlib import Path

from app.models import GuestRequest


@dataclass
class AgentMemory:
    room_number: str | None = None
    guest_language: str = "unknown"
    previous_requests: list[GuestRequest] = field(default_factory=list)


class LocalRequestJournal:
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._counter = count(1)

    def record(self, request: GuestRequest) -> str:
        request_id = self._build_request_id()
        payload = {
            "request_id": request_id,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "request": request.model_dump(mode="json"),
        }
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=True) + "\n")
        return request_id

    def _build_request_id(self) -> str:
        return f"WK-{datetime.now(timezone.utc):%Y%m%d}-{next(self._counter):05d}"
