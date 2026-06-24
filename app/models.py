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
