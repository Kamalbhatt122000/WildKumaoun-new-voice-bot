from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from datetime import timedelta

from livekit import api as livekit_api


@dataclass(frozen=True)
class LiveKitDispatchResult:
    room_name: str
    dispatch_id: str
    ws_url: str
    agent_name: str
    participant_identity: str
    participant_token: str


class LiveKitDispatchService:
    def __init__(self, *, url: str, api_key: str, api_secret: str, agent_name: str, room_prefix: str) -> None:
        self._url = url.strip()
        self._api_key = api_key.strip()
        self._api_secret = api_secret.strip()
        self._agent_name = agent_name.strip()
        self._room_prefix = room_prefix.strip() or "pbx"

    @property
    def enabled(self) -> bool:
        return all([self._url, self._api_key, self._api_secret, self._agent_name])

    @property
    def agent_name(self) -> str:
        return self._agent_name

    async def dispatch_call(
        self,
        *,
        call_id: str,
        extension: str,
        room_number: str | None,
        metadata: dict[str, str],
    ) -> LiveKitDispatchResult:
        if not self.enabled:
            raise RuntimeError(
                "LiveKit dispatch is not configured. Set LIVEKIT_URL, LIVEKIT_API_KEY, "
                "LIVEKIT_API_SECRET, and WILDKUMAON_LIVEKIT_AGENT_NAME."
            )

        room_name = f"{self._room_prefix}-{call_id.strip()}"
        participant_identity = f"pbx-bridge-{call_id.strip()}"

        async with livekit_api.LiveKitAPI(
            url=self._url,
            api_key=self._api_key,
            api_secret=self._api_secret,
        ) as lkapi:
            await lkapi.room.create_room(
                livekit_api.CreateRoomRequest(
                    name=room_name,
                    empty_timeout=60 * 5,
                    max_participants=4,
                    metadata=json.dumps(metadata),
                )
            )
            dispatch = await lkapi.agent_dispatch.create_dispatch(
                livekit_api.CreateAgentDispatchRequest(
                    agent_name=self._agent_name,
                    room=room_name,
                    metadata=json.dumps(metadata),
                    attributes={
                        "call_id": call_id.strip(),
                        "extension": extension.strip(),
                        "room_number": room_number or "",
                    },
                )
            )

        participant_token = (
            livekit_api.AccessToken(self._api_key, self._api_secret)
            .with_identity(participant_identity)
            .with_name("PBX Bridge")
            .with_grants(
                livekit_api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )
            .with_kind("standard")
            .with_metadata(json.dumps(metadata))
            .with_ttl(timedelta(hours=2))
            .to_jwt()
        )

        return LiveKitDispatchResult(
            room_name=room_name,
            dispatch_id=dispatch.id,
            ws_url=self._url,
            agent_name=self._agent_name,
            participant_identity=participant_identity,
            participant_token=participant_token,
        )


class FakeLiveKitDispatchService(LiveKitDispatchService):
    def __init__(self) -> None:
        super().__init__(
            url="wss://example.livekit.cloud",
            api_key="test-api-key",
            api_secret="test-api-secret",
            agent_name="wildkumaon-guest-assistant",
            room_prefix="pbx",
        )
        self.calls: list[dict[str, str | None]] = []

    async def dispatch_call(
        self,
        *,
        call_id: str,
        extension: str,
        room_number: str | None,
        metadata: dict[str, str],
    ) -> LiveKitDispatchResult:
        self.calls.append(
            {
                "call_id": call_id.strip(),
                "extension": extension.strip(),
                "room_number": room_number,
            }
        )
        await asyncio.sleep(0)
        return LiveKitDispatchResult(
            room_name=f"pbx-{call_id.strip()}",
            dispatch_id=f"dispatch-{call_id.strip()}",
            ws_url=self._url,
            agent_name=self._agent_name,
            participant_identity=f"pbx-bridge-{call_id.strip()}",
            participant_token="test-token",
        )


def build_livekit_dispatch_service() -> LiveKitDispatchService:
    return LiveKitDispatchService(
        url=os.getenv("LIVEKIT_URL", ""),
        api_key=os.getenv("LIVEKIT_API_KEY", ""),
        api_secret=os.getenv("LIVEKIT_API_SECRET", ""),
        agent_name=os.getenv("WILDKUMAON_LIVEKIT_AGENT_NAME", "wildkumaon-guest-assistant"),
        room_prefix=os.getenv("WILDKUMAON_LIVEKIT_ROOM_PREFIX", "pbx"),
    )
