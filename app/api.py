from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException

from app.config import settings
from app.models import (
    ConversationTurnRequest,
    ConversationTurnResponse,
    PbxCallSessionView,
    PbxCallStartRequest,
    PbxCallStartResponse,
    PbxConversationTurnRequest,
    PbxConversationTurnResponse,
    ServiceUpdateCreateRequest,
    ServiceUpdateRecord,
    StartConversationResponse,
)
from app.services.assistant import ConversationManager, get_welcome_message
from app.services.backend import build_request_store
from app.services.livekit_dispatch import build_livekit_dispatch_service
from app.services.pbx import PbxBackendService

app = FastAPI(title="WildKumaon AI Guest Assistant", version="1.0.0")

request_store = build_request_store(settings)
conversation_manager = ConversationManager(request_store)
pbx_backend = PbxBackendService(
    conversation_manager,
    settings.extension_room_map,
    build_livekit_dispatch_service(),
)


def _verify_pbx_secret(x_pbx_secret: str | None) -> None:
    if not settings.pbx_shared_secret:
        return
    if x_pbx_secret != settings.pbx_shared_secret:
        raise HTTPException(status_code=401, detail="Invalid PBX shared secret.")


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/conversations/{session_id}/start", response_model=StartConversationResponse)
def start_conversation(session_id: str) -> StartConversationResponse:
    session = conversation_manager.start_session(session_id)
    return StartConversationResponse(
        session_id=session_id,
        assistant_message=get_welcome_message(),
        memory=session.memory,
    )


@app.post("/api/v1/conversations/{session_id}/messages", response_model=ConversationTurnResponse)
def send_message(session_id: str, payload: ConversationTurnRequest) -> ConversationTurnResponse:
    session = conversation_manager.get_or_create_session(session_id)
    if not session.started:
        raise HTTPException(status_code=400, detail="Conversation has not been started. Call /start first.")

    assistant_message, structured_request, updated_session = conversation_manager.handle_message(session_id, payload.message)
    return ConversationTurnResponse(
        session_id=session_id,
        assistant_message=assistant_message,
        structured_request=structured_request,
        memory=updated_session.memory,
    )


@app.get("/api/v1/requests")
def list_requests():
    return {"requests": conversation_manager.list_requests()}


@app.post("/api/v1/pbx/calls/start", response_model=PbxCallStartResponse)
async def start_pbx_call(
    payload: PbxCallStartRequest,
    x_pbx_secret: str | None = Header(default=None),
) -> PbxCallStartResponse:
    _verify_pbx_secret(x_pbx_secret)
    return await pbx_backend.start_call(payload.call_id, payload.extension)


@app.get("/api/v1/pbx/calls/{call_id}", response_model=PbxCallSessionView)
def get_pbx_call(call_id: str, x_pbx_secret: str | None = Header(default=None)) -> PbxCallSessionView:
    _verify_pbx_secret(x_pbx_secret)
    try:
        return pbx_backend.get_call(call_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="PBX call not found.") from exc


@app.post("/api/v1/pbx/calls/{call_id}/messages", response_model=PbxConversationTurnResponse)
def send_pbx_message(
    call_id: str,
    payload: PbxConversationTurnRequest,
    x_pbx_secret: str | None = Header(default=None),
) -> PbxConversationTurnResponse:
    _verify_pbx_secret(x_pbx_secret)
    try:
        return pbx_backend.send_message(call_id, payload.message)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="PBX call not found.") from exc


@app.post("/api/v1/pbx/service-updates", response_model=ServiceUpdateRecord)
def create_service_update(
    payload: ServiceUpdateCreateRequest,
    x_pbx_secret: str | None = Header(default=None),
) -> ServiceUpdateRecord:
    _verify_pbx_secret(x_pbx_secret)
    try:
        return pbx_backend.create_service_update(payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="PBX call not found.") from exc


@app.get("/api/v1/pbx/service-updates")
def list_service_updates(
    callback_required_only: bool = False,
    x_pbx_secret: str | None = Header(default=None),
):
    _verify_pbx_secret(x_pbx_secret)
    return {"updates": pbx_backend.list_service_updates(callback_required_only=callback_required_only)}
