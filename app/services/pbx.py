from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import count

from app.models import (
    PbxCallSessionView,
    PbxCallStartResponse,
    PbxConversationTurnResponse,
    RequestSubmissionResult,
    ServiceUpdateCreateRequest,
    ServiceUpdateRecord,
)
from app.services.livekit_dispatch import LiveKitDispatchResult, LiveKitDispatchService
from app.services.assistant import ConversationManager, get_welcome_message


@dataclass
class _PbxCallSession:
    call_id: str
    session_id: str
    extension: str
    room_number: str | None
    started_at: datetime
    latest_request_id: str | None = None
    livekit_room_name: str | None = None
    livekit_dispatch_id: str | None = None
    livekit_url: str | None = None
    livekit_participant_identity: str | None = None
    livekit_participant_token: str | None = None
    livekit_agent_name: str | None = None


class PbxBackendService:
    def __init__(
        self,
        conversation_manager: ConversationManager,
        extension_room_map: dict[str, str],
        livekit_dispatch: LiveKitDispatchService,
    ) -> None:
        self._conversation_manager = conversation_manager
        self._extension_room_map = {str(key).strip(): str(value).strip() for key, value in extension_room_map.items()}
        self._livekit_dispatch = livekit_dispatch
        self._calls: dict[str, _PbxCallSession] = {}
        self._service_updates: list[ServiceUpdateRecord] = []
        self._update_counter = count(1)

    def reset(self) -> None:
        self._calls.clear()
        self._service_updates.clear()
        self._update_counter = count(1)

    async def start_call(self, call_id: str, extension: str) -> PbxCallStartResponse:
        normalized_call_id = call_id.strip()
        normalized_extension = extension.strip()
        if normalized_call_id in self._calls:
            return self._build_start_response(self._calls[normalized_call_id])

        session_id = f"pbx-{normalized_call_id}"
        room_number = self._extension_room_map.get(normalized_extension)

        session = self._conversation_manager.start_session(session_id)
        session.memory.caller_extension = normalized_extension
        if room_number:
            session.memory.room_number = room_number

        call_session = _PbxCallSession(
            call_id=normalized_call_id,
            session_id=session_id,
            extension=normalized_extension,
            room_number=room_number,
            started_at=datetime.now(timezone.utc),
        )
        livekit_metadata = {
            "call_id": normalized_call_id,
            "session_id": session_id,
            "extension": normalized_extension,
            "room_number": room_number or "",
            "source": "pbx-middleware",
        }
        livekit_result = await self._livekit_dispatch.dispatch_call(
            call_id=normalized_call_id,
            extension=normalized_extension,
            room_number=room_number,
            metadata=livekit_metadata,
        )
        self._apply_livekit_result(call_session, livekit_result)
        self._calls[normalized_call_id] = call_session
        return self._build_start_response(call_session)

    def send_message(self, call_id: str, message: str) -> PbxConversationTurnResponse:
        call_session = self._require_call(call_id)
        assistant_message, _, updated_session = self._conversation_manager.handle_message(call_session.session_id, message)
        call_session.room_number = updated_session.memory.room_number

        latest_request = self._latest_request_for_session(call_session.session_id)
        if latest_request is not None:
            call_session.latest_request_id = latest_request.request_id

        return PbxConversationTurnResponse(
            call_id=call_session.call_id,
            session_id=call_session.session_id,
            extension=call_session.extension,
            room_number=call_session.room_number,
            assistant_message=assistant_message,
            structured_request=latest_request,
            memory=updated_session.memory,
        )

    def get_call(self, call_id: str) -> PbxCallSessionView:
        call_session = self._require_call(call_id)
        return PbxCallSessionView(
            call_id=call_session.call_id,
            session_id=call_session.session_id,
            extension=call_session.extension,
            room_number=call_session.room_number,
            started_at=call_session.started_at,
            latest_request_id=call_session.latest_request_id,
            livekit_room_name=call_session.livekit_room_name,
            livekit_dispatch_id=call_session.livekit_dispatch_id,
        )

    def create_service_update(self, payload: ServiceUpdateCreateRequest) -> ServiceUpdateRecord:
        call_session = self._require_call(payload.call_id)
        update = ServiceUpdateRecord(
            update_id=f"UPD-{next(self._update_counter):05d}",
            call_id=call_session.call_id,
            request_id=payload.request_id,
            status=payload.status.strip(),
            note=payload.note.strip() if payload.note else None,
            eta_minutes=payload.eta_minutes,
            callback_required=payload.callback_required,
            extension=call_session.extension,
            room_number=call_session.room_number,
        )
        self._service_updates.append(update)
        return update

    def list_service_updates(self, *, callback_required_only: bool = False) -> list[ServiceUpdateRecord]:
        if not callback_required_only:
            return list(self._service_updates)
        return [update for update in self._service_updates if update.callback_required]

    def _latest_request_for_session(self, session_id: str) -> RequestSubmissionResult | None:
        session = self._conversation_manager.get_or_create_session(session_id)
        if not session.memory.previous_requests:
            return None

        latest_request = session.memory.previous_requests[-1]
        requests = self._conversation_manager.list_requests()
        for request in reversed(requests):
            if request.request == latest_request:
                return request
        return None

    def _require_call(self, call_id: str) -> _PbxCallSession:
        normalized_call_id = call_id.strip()
        if normalized_call_id not in self._calls:
            raise KeyError(normalized_call_id)
        return self._calls[normalized_call_id]

    @staticmethod
    def _apply_livekit_result(call_session: _PbxCallSession, result: LiveKitDispatchResult) -> None:
        call_session.livekit_room_name = result.room_name
        call_session.livekit_dispatch_id = result.dispatch_id
        call_session.livekit_url = result.ws_url
        call_session.livekit_participant_identity = result.participant_identity
        call_session.livekit_participant_token = result.participant_token
        call_session.livekit_agent_name = result.agent_name

    @staticmethod
    def _build_start_response(call_session: _PbxCallSession) -> PbxCallStartResponse:
        return PbxCallStartResponse(
            call_id=call_session.call_id,
            session_id=call_session.session_id,
            extension=call_session.extension,
            room_number=call_session.room_number,
            assistant_message=get_welcome_message(),
            livekit_room_name=call_session.livekit_room_name or "",
            livekit_url=call_session.livekit_url or "",
            livekit_participant_identity=call_session.livekit_participant_identity or "",
            livekit_participant_token=call_session.livekit_participant_token or "",
            livekit_agent_name=call_session.livekit_agent_name or "",
            livekit_dispatch_id=call_session.livekit_dispatch_id or "",
        )
