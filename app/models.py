from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Department = Literal["housekeeping", "food_and_beverage", "maintenance", "front_desk", "emergency"]
Urgency = Literal["normal", "urgent"]
LanguageUsed = Literal["english", "hindi", "mixed", "unknown"]


class GuestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_number: str
    caller_extension: str | None = None
    request_summary: str
    department: Department
    item_or_issue: str
    quantity: int | None = None
    urgency: Urgency = "normal"
    preferred_time: str | None = None
    language_used: LanguageUsed = "unknown"
    human_transfer_requested: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SessionMemory(BaseModel):
    room_number: str | None = None
    caller_extension: str | None = None
    guest_language: LanguageUsed = "unknown"
    previous_requests: list[GuestRequest] = Field(default_factory=list)


class PendingRequest(BaseModel):
    request_summary: str
    department: Department
    item_or_issue: str
    quantity: int | None = None
    urgency: Urgency = "normal"
    preferred_time: str | None = None
    language_used: LanguageUsed = "unknown"
    human_transfer_requested: bool = False
    emergency: bool = False


class ConversationSession(BaseModel):
    started: bool = False
    memory: SessionMemory = Field(default_factory=SessionMemory)
    pending_request: PendingRequest | None = None
    clarification_used: bool = False
    last_assistant_message: str | None = None


class StartConversationResponse(BaseModel):
    session_id: str
    assistant_message: str
    memory: SessionMemory


class ConversationTurnRequest(BaseModel):
    message: str = Field(min_length=1)


class ConversationTurnResponse(BaseModel):
    session_id: str
    assistant_message: str
    structured_request: GuestRequest | None = None
    memory: SessionMemory


class RequestSubmissionResult(BaseModel):
    request_id: str
    request: GuestRequest


class PbxCallStartRequest(BaseModel):
    call_id: str = Field(min_length=1)
    extension: str = Field(min_length=1)
    language_hint: LanguageUsed | None = None


class PbxCallStartResponse(BaseModel):
    call_id: str
    session_id: str
    extension: str
    room_number: str | None = None
    assistant_message: str
    livekit_room_name: str
    livekit_url: str
    livekit_participant_identity: str
    livekit_participant_token: str
    livekit_agent_name: str
    livekit_dispatch_id: str


class PbxConversationTurnRequest(BaseModel):
    message: str = Field(min_length=1)


class PbxConversationTurnResponse(BaseModel):
    call_id: str
    session_id: str
    extension: str
    room_number: str | None = None
    assistant_message: str
    structured_request: RequestSubmissionResult | None = None
    memory: SessionMemory


class PbxCallSessionView(BaseModel):
    call_id: str
    session_id: str
    extension: str
    room_number: str | None = None
    started_at: datetime
    latest_request_id: str | None = None
    livekit_room_name: str | None = None
    livekit_dispatch_id: str | None = None


class ServiceUpdateCreateRequest(BaseModel):
    call_id: str = Field(min_length=1)
    request_id: str = Field(min_length=1)
    status: str = Field(min_length=1)
    note: str | None = None
    eta_minutes: int | None = Field(default=None, ge=0)
    callback_required: bool = False


class ServiceUpdateRecord(BaseModel):
    update_id: str
    call_id: str
    request_id: str
    status: str
    note: str | None = None
    eta_minutes: int | None = None
    callback_required: bool = False
    extension: str | None = None
    room_number: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
