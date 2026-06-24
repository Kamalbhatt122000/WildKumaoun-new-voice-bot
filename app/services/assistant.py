from __future__ import annotations

import random
import re
from dataclasses import dataclass

from app.models import ConversationSession, GuestRequest, PendingRequest
from app.prompts import (
    CLARIFICATION_PROMPT,
    EMERGENCY_CONFIRMED,
    EMERGENCY_ROOM_PROMPT,
    FAREWELLS,
    FOLLOW_UP_PROMPT,
    HUMAN_ASSISTANCE_RESPONSE,
    MISSING_ROOM_FOLLOW_UP,
    OUT_OF_SCOPE_MESSAGE,
    ROOM_NUMBER_PROMPT,
    WELCOME_MESSAGE,
)
from app.services.backend import RequestStore

NUMBER_WORDS = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "ek": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "paanch": 5,
}

HOUSEKEEPING_ITEMS = {
    "water": "drinking water",
    "bottle": "drinking water",
    "towel": "towels",
    "blanket": "blankets",
    "pillow": "pillows",
    "linen": "extra linen",
    "cleaning": "room cleaning",
    "clean": "room cleaning",
    "housekeeping": "housekeeping assistance",
}

FOOD_ITEMS = {
    "tea": "tea",
    "coffee": "coffee",
    "food": "food request",
    "breakfast": "food request",
    "lunch": "food request",
    "dinner": "food request",
    "snack": "food request",
}

MAINTENANCE_ITEMS = {
    "ac": "ac issue",
    "air conditioner": "ac issue",
    "heater": "heater issue",
    "electricity": "electricity issue",
    "power": "electricity issue",
    "bathroom": "bathroom issue",
    "plumbing": "plumbing issue",
    "water supply": "water supply issue",
    "leak": "plumbing issue",
    "flush": "bathroom issue",
    "geyser": "heater issue",
}

FRONT_DESK_ITEMS = {
    "checkout": "checkout timing",
    "check out": "checkout timing",
    "reception": "reception assistance",
    "front desk": "reception assistance",
    "manager": "manager assistance",
    "human": "human assistance",
    "staff": "staff assistance",
    "local": "local guidance",
    "guidance": "local guidance",
}

EMERGENCY_KEYWORDS = (
    "fire",
    "smoke",
    "medical emergency",
    "injury",
    "security threat",
    "gas leak",
    "danger",
    "dangerous",
)

URGENT_KEYWORDS = (
    "urgent",
    "urgently",
    "immediately",
    "right away",
    "asap",
    "no electricity",
    "child is sick",
    "serious",
)

FAREWELL_EXACT_PHRASES = {
    "no",
    "no thanks",
    "that's all",
    "that is all",
    "nothing else",
    "thank you",
    "thanks",
}

ROOM_CONTEXT_RE = re.compile(
    r"\b(?:room|rm|my room|room number|number is|room is)\s*[:#-]?\s*(\d{1,4})\b",
    re.IGNORECASE,
)
BARE_ROOM_RE = re.compile(r"^\s*(\d{1,4})\s*$")
AT_TIME_RE = re.compile(r"\bat\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)\b", re.IGNORECASE)


@dataclass(frozen=True)
class ExtractionResult:
    pending_request: PendingRequest | None
    out_of_scope: bool = False
    needs_clarification: bool = False


class ConversationManager:
    def __init__(self, request_store: RequestStore) -> None:
        self._request_store = request_store
        self._sessions: dict[str, ConversationSession] = {}

    def start_session(self, session_id: str) -> ConversationSession:
        session = self._sessions.setdefault(session_id, ConversationSession())
        session.started = True
        return session

    def get_or_create_session(self, session_id: str) -> ConversationSession:
        return self._sessions.setdefault(session_id, ConversationSession())

    def list_requests(self):
        return self._request_store.list_requests()

    def handle_message(self, session_id: str, message: str) -> tuple[str, GuestRequest | None, ConversationSession]:
        session = self.get_or_create_session(session_id)
        normalized = message.strip()
        session.memory.guest_language = detect_language(normalized)

        room_number_in_message = extract_room_number(normalized, pending=session.pending_request is not None)
        if room_number_in_message:
            session.memory.room_number = room_number_in_message

        if is_farewell(normalized):
            return self._respond(session, random.choice(FAREWELLS)), None, session

        if room_number_in_message and session.pending_request is None and is_room_only_message(normalized):
            return self._respond(session, "Thank you. I have your room number. How may I assist you today?"), None, session

        if session.pending_request and session.memory.room_number:
            return self._finalize_pending_request(session)

        if session.pending_request and not room_number_in_message:
            return self._respond(session, MISSING_ROOM_FOLLOW_UP), None, session

        extraction = extract_request(normalized, session.memory.guest_language)
        if extraction.out_of_scope:
            return self._respond(session, OUT_OF_SCOPE_MESSAGE), None, session

        if extraction.needs_clarification:
            if session.clarification_used:
                return self._respond(session, OUT_OF_SCOPE_MESSAGE), None, session
            session.clarification_used = True
            return self._respond(session, CLARIFICATION_PROMPT), None, session

        if extraction.pending_request is None:
            return self._respond(session, OUT_OF_SCOPE_MESSAGE), None, session

        session.pending_request = extraction.pending_request

        if session.memory.room_number:
            return self._finalize_pending_request(session)

        if extraction.pending_request.emergency:
            return self._respond(session, EMERGENCY_ROOM_PROMPT), None, session

        return self._respond(session, ROOM_NUMBER_PROMPT), None, session

    def _finalize_pending_request(self, session: ConversationSession) -> tuple[str, GuestRequest, ConversationSession]:
        pending = session.pending_request
        if pending is None or not session.memory.room_number:
            raise RuntimeError("Cannot finalize request without pending request and room number")

        request = GuestRequest(
            room_number=session.memory.room_number,
            caller_extension=session.memory.caller_extension,
            request_summary=pending.request_summary,
            department=pending.department,
            item_or_issue=pending.item_or_issue,
            quantity=pending.quantity,
            urgency=pending.urgency,
            preferred_time=pending.preferred_time,
            language_used=pending.language_used,
            human_transfer_requested=pending.human_transfer_requested,
        )
        self._request_store.submit(request)
        session.memory.previous_requests.append(request)
        session.pending_request = None
        session.clarification_used = False

        if pending.emergency:
            response = f"{EMERGENCY_CONFIRMED} {FOLLOW_UP_PROMPT}"
        elif pending.human_transfer_requested:
            response = f"Thank you. I will notify our reception team to assist room {request.room_number} shortly. {FOLLOW_UP_PROMPT}"
        else:
            response = f"{build_confirmation_message(request)} {FOLLOW_UP_PROMPT}"

        return self._respond(session, response), request, session

    def _respond(self, session: ConversationSession, message: str) -> str:
        if normalize_text(message) == normalize_text(session.last_assistant_message or ""):
            message = alternate_response(message)
        session.last_assistant_message = message
        return message


def detect_language(message: str) -> str:
    lowered = message.lower()
    hindi_markers = ("kripya", "paani", "chai", "madad", "mujhe", "kamra", "jaldi", "ji", "haan", "nahi")
    english_markers = ("please", "water", "towel", "room", "help", "checkout", "coffee", "cleaning")
    has_hindi = any(token in lowered for token in hindi_markers) or bool(re.search(r"[\u0900-\u097F]", message))
    has_english = any(token in lowered for token in english_markers)
    if has_hindi and has_english:
        return "mixed"
    if has_hindi:
        return "hindi"
    if has_english:
        return "english"
    return "unknown"


def extract_room_number(message: str, pending: bool = False) -> str | None:
    match = ROOM_CONTEXT_RE.search(message)
    if match:
        return match.group(1)

    if pending:
        match = BARE_ROOM_RE.match(message)
        if match:
            return match.group(1)
    return None


def is_room_only_message(message: str) -> bool:
    return bool(BARE_ROOM_RE.match(message) or ROOM_CONTEXT_RE.fullmatch(message.strip()))


def is_farewell(message: str) -> bool:
    lowered = normalize_text(message)
    if lowered in FAREWELL_EXACT_PHRASES:
        return True
    return lowered.startswith("thank you ") or lowered.startswith("thanks ")


def normalize_text(message: str) -> str:
    return re.sub(r"\s+", " ", message.strip().lower())


def extract_quantity(message: str) -> int | None:
    digit_match = re.search(r"\b(\d{1,2})\b", message)
    if digit_match:
        return int(digit_match.group(1))

    lowered = normalize_text(message)
    for word, value in NUMBER_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", lowered):
            return value
    return None


def extract_preferred_time(message: str) -> str | None:
    lowered = normalize_text(message)
    if "tomorrow morning" in lowered:
        return "Tomorrow Morning"
    if "tomorrow evening" in lowered:
        return "Tomorrow Evening"
    if "morning" in lowered:
        return "Morning"
    if "evening" in lowered:
        return "Evening"
    match = AT_TIME_RE.search(lowered)
    if match:
        return match.group(1).upper().replace("  ", " ")
    return None


def extract_request(message: str, language_used: str) -> ExtractionResult:
    lowered = normalize_text(message)
    quantity = extract_quantity(message)
    preferred_time = extract_preferred_time(message)

    if any(keyword in lowered for keyword in EMERGENCY_KEYWORDS):
        item = next((keyword for keyword in EMERGENCY_KEYWORDS if keyword in lowered), "emergency")
        return ExtractionResult(
            pending_request=PendingRequest(
                request_summary=f"Emergency reported: {item}",
                department="emergency",
                item_or_issue=item,
                urgency="urgent",
                preferred_time=preferred_time,
                language_used=language_used,
                emergency=True,
            )
        )

    if any(trigger in lowered for trigger in ("connect me to reception", "human please", "manager please", "reception please", "speak to someone", "speak with reception")):
        return ExtractionResult(
            pending_request=PendingRequest(
                request_summary="Guest requested human assistance",
                department="front_desk",
                item_or_issue="reception assistance",
                urgency="normal",
                preferred_time=preferred_time,
                language_used=language_used,
                human_transfer_requested=True,
            )
        )

    for keyword, item in HOUSEKEEPING_ITEMS.items():
        if keyword in lowered:
            summary = build_summary(quantity, item)
            urgency = "urgent" if any(flag in lowered for flag in URGENT_KEYWORDS) else "normal"
            return ExtractionResult(
                pending_request=PendingRequest(
                    request_summary=summary,
                    department="housekeeping",
                    item_or_issue=item,
                    quantity=quantity,
                    urgency=urgency,
                    preferred_time=preferred_time,
                    language_used=language_used,
                )
            )

    for keyword, item in FOOD_ITEMS.items():
        if keyword in lowered:
            summary = build_summary(quantity, item)
            return ExtractionResult(
                pending_request=PendingRequest(
                    request_summary=summary,
                    department="food_and_beverage",
                    item_or_issue=item,
                    quantity=quantity,
                    urgency="urgent" if any(flag in lowered for flag in URGENT_KEYWORDS) else "normal",
                    preferred_time=preferred_time,
                    language_used=language_used,
                )
            )

    for keyword, item in MAINTENANCE_ITEMS.items():
        if keyword in lowered:
            return ExtractionResult(
                pending_request=PendingRequest(
                    request_summary=f"Guest reported {item}",
                    department="maintenance",
                    item_or_issue=item,
                    urgency="urgent" if any(flag in lowered for flag in URGENT_KEYWORDS) or item in {"electricity issue", "plumbing issue"} else "normal",
                    preferred_time=preferred_time,
                    language_used=language_used,
                )
            )

    for keyword, item in FRONT_DESK_ITEMS.items():
        if keyword in lowered:
            human_transfer_requested = item in {"reception assistance", "manager assistance", "human assistance"}
            return ExtractionResult(
                pending_request=PendingRequest(
                    request_summary=f"Guest requested {item}",
                    department="front_desk",
                    item_or_issue=item,
                    urgency="normal",
                    preferred_time=preferred_time,
                    language_used=language_used,
                    human_transfer_requested=human_transfer_requested,
                )
            )

    if any(token in lowered for token in ("hello", "hi", "hey")) and len(lowered.split()) <= 3:
        return ExtractionResult(pending_request=None, needs_clarification=True)

    if any(token in lowered for token in ("help", "madad", "assist")):
        return ExtractionResult(pending_request=None, needs_clarification=True)

    return ExtractionResult(pending_request=None, out_of_scope=True)


def build_summary(quantity: int | None, item: str) -> str:
    if quantity is None:
        return f"Guest requested {item}"
    return f"Guest requested {quantity} {item}"


def build_confirmation_message(request: GuestRequest) -> str:
    if request.department == "housekeeping":
        if request.quantity is not None:
            return f"Thank you. I will arrange {request.quantity} {request.item_or_issue} for room {request.room_number}."
        return f"Thank you. I will arrange {request.item_or_issue} for room {request.room_number}."

    if request.department == "food_and_beverage":
        if request.quantity is not None:
            return f"Thank you. I will arrange {request.quantity} {request.item_or_issue} for room {request.room_number}."
        return f"Thank you. I will arrange {request.item_or_issue} for room {request.room_number}."

    if request.department == "maintenance":
        return f"Thank you. I have informed our maintenance team regarding the {request.item_or_issue} in room {request.room_number}."

    return HUMAN_ASSISTANCE_RESPONSE


def alternate_response(message: str) -> str:
    alternatives = {
        ROOM_NUMBER_PROMPT: "Certainly. Please share your room number.",
        MISSING_ROOM_FOLLOW_UP: "Please share your room number so I can forward the request.",
        CLARIFICATION_PROMPT: "Please briefly tell me what assistance you need.",
        OUT_OF_SCOPE_MESSAGE: "I can assist only with hotel services and guest support. How may I help you regarding your stay?",
        EMERGENCY_ROOM_PROMPT: "This seems urgent. Please share your room number so I can alert hotel staff immediately.",
        HUMAN_ASSISTANCE_RESPONSE: "Certainly. I will notify our staff to assist you shortly.",
    }
    return alternatives.get(message, message)


def get_welcome_message() -> str:
    return WELCOME_MESSAGE
