from __future__ import annotations

from fastapi import FastAPI, HTTPException

from app.config import settings
from app.models import ConversationTurnRequest, ConversationTurnResponse, StartConversationResponse
from app.services.assistant import ConversationManager, get_welcome_message
from app.services.backend import build_request_store

app = FastAPI(title="WildKumaon AI Guest Assistant", version="1.0.0")

request_store = build_request_store(settings)
conversation_manager = ConversationManager(request_store)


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
