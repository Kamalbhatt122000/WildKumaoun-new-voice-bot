from __future__ import annotations

import logging
import os
from typing import Literal

from dotenv import load_dotenv
from google.genai import types as google_types
from livekit.agents import Agent, AgentServer, AgentSession, JobContext, JobProcess, RunContext, cli, function_tool
from livekit.agents.beta.tools import EndCallTool
from livekit.plugins import google, silero

from app.livekit_runtime import AgentMemory, LocalRequestJournal
from app.models import GuestRequest
from app.prompts import SYSTEM_PROMPT, WELCOME_MESSAGE

Department = Literal["housekeeping", "food_and_beverage", "maintenance", "front_desk", "emergency"]
Urgency = Literal["normal", "urgent"]
LanguageUsed = Literal["english", "hindi", "mixed", "unknown"]

load_dotenv()

try:
    from livekit.plugins import elevenlabs as elevenlabs_plugin
    ELEVENLABS_IMPORT_ERROR = None
except ImportError as exc:
    elevenlabs_plugin = None
    ELEVENLABS_IMPORT_ERROR = exc


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _normalize_provider_env() -> None:
    if not os.getenv("ELEVEN_API_KEY") and os.getenv("ELEVENLABS_API_KEY"):
        os.environ["ELEVEN_API_KEY"] = os.environ["ELEVENLABS_API_KEY"]


def _build_tts():
    _normalize_provider_env()
    _require_env("ELEVEN_API_KEY")

    if elevenlabs_plugin is None:
        raise RuntimeError(
            "ElevenLabs TTS plugin is not installed. Run: pip install livekit-plugins-elevenlabs~=1.6"
        ) from ELEVENLABS_IMPORT_ERROR

    return elevenlabs_plugin.TTS(
        model=os.getenv("WILDKUMAON_ELEVENLABS_MODEL", "eleven_multilingual_v2"),
        voice_id=os.getenv("WILDKUMAON_ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb"),
        language=os.getenv("WILDKUMAON_ELEVENLABS_LANGUAGE", "en"),
    )

logger = logging.getLogger("wildkumaon.livekit")
logger.setLevel(logging.INFO)

server = AgentServer()


def prewarm(proc: JobProcess) -> None:
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


def _is_gemini_31_live_model(model_name: str) -> bool:
    normalized = model_name.strip().lower()
    return normalized.startswith("gemini-3.1-") and "live" in normalized


def _build_realtime_model(model_name: str, voice_name: str) -> google.realtime.RealtimeModel:
    realtime_kwargs = {
        "model": model_name,
        "voice": voice_name,
        "modalities": ["AUDIO"],
        "instructions": SYSTEM_PROMPT,
        "temperature": 0.4,
        "tool_response_scheduling": google_types.FunctionResponseScheduling.INTERRUPT,
    }

    if _is_gemini_31_live_model(model_name):
        logger.warning(
            "Gemini 3.1 Live disables affective dialog and proactive audio. "
            "LiveKit AgentSession generate_reply flows remain limited for this model."
        )
    else:
        realtime_kwargs["enable_affective_dialog"] = True
        realtime_kwargs["proactivity"] = False

    return google.realtime.RealtimeModel(**realtime_kwargs)


class WildKumaonAssistant(Agent):
    def __init__(self) -> None:
        self.memory = AgentMemory()
        self.request_journal = LocalRequestJournal(
            os.getenv("WILDKUMAON_GUEST_REQUEST_LOG", "runtime/guest_requests.jsonl")
        )

        super().__init__(
            instructions=SYSTEM_PROMPT,
            tools=[
                EndCallTool(
                    delete_room=False,
                    end_instructions=(
                        "Say a short, warm closing message suitable for a hotel guest call and then end the conversation."
                    ),
                )
            ],
        )

    @function_tool()
    async def remember_room_number(self, context: RunContext, room_number: str) -> str:
        """Store the guest's room number for this session.

        Call this immediately when the guest states or corrects their room number.

        Args:
            room_number: The hotel room number provided by the guest.
        """
        normalized = room_number.strip()
        self.memory.room_number = normalized
        logger.info("Stored room number for session", extra={"room_number": normalized})
        return f"Stored room number {normalized} for this session. Do not ask for it again unless the guest changes it."

    @function_tool()
    async def submit_service_request(
        self,
        context: RunContext,
        request_summary: str,
        department: Department,
        item_or_issue: str,
        quantity: int | None = None,
        urgency: Urgency = "normal",
        preferred_time: str | None = None,
        language_used: LanguageUsed = "unknown",
        human_transfer_requested: bool = False,
    ) -> dict[str, str | int | None | bool]:
        """Create and locally log a structured hotel service request.

        Call this only after a room number is already known in the session.
        Use this for housekeeping, food, maintenance, front desk, emergency,
        and human-assistance requests. This tool does not contact the hotel backend;
        it records the request locally for development and testing.

        Args:
            request_summary: Short operational summary of the guest request.
            department: One of housekeeping, food_and_beverage, maintenance, front_desk, or emergency.
            item_or_issue: Main requested item or reported issue.
            quantity: Quantity if explicitly mentioned by the guest.
            urgency: normal or urgent.
            preferred_time: Preferred service time if the guest mentioned one.
            language_used: Language used by the guest during the request.
            human_transfer_requested: True if the guest asked for reception, manager, or human assistance.
        """
        if not self.memory.room_number:
            return {
                "status": "missing_room_number",
                "message": "A room number is required before creating a service request.",
                "room_number": None,
                "request_id": None,
            }

        request = GuestRequest(
            room_number=self.memory.room_number,
            request_summary=request_summary.strip(),
            department=department,
            item_or_issue=item_or_issue.strip(),
            quantity=quantity,
            urgency=urgency,
            preferred_time=preferred_time.strip() if preferred_time else None,
            language_used=language_used,
            human_transfer_requested=human_transfer_requested,
        )
        request_id = self.request_journal.record(request)
        self.memory.previous_requests.append(request)
        self.memory.guest_language = language_used

        logger.info(
            "Recorded guest request",
            extra={
                "request_id": request_id,
                "room_number": request.room_number,
                "department": request.department,
                "urgency": request.urgency,
            },
        )
        return {
            "status": "recorded",
            "request_id": request_id,
            "room_number": request.room_number,
            "department": request.department,
            "item_or_issue": request.item_or_issue,
            "quantity": request.quantity,
            "urgency": request.urgency,
            "preferred_time": request.preferred_time,
            "language_used": request.language_used,
            "human_transfer_requested": request.human_transfer_requested,
        }


@server.rtc_session(agent_name="wildkumaon-guest-assistant")
async def entrypoint(ctx: JobContext) -> None:
    assistant = WildKumaonAssistant()
    _require_env("GOOGLE_API_KEY")

    model_name = os.getenv("WILDKUMAON_GEMINI_MODEL", "gemini-2.5-flash-native-audio-preview-12-2025")
    voice_name = os.getenv("WILDKUMAON_GEMINI_VOICE", "Puck")

    session = AgentSession(
        vad=ctx.proc.userdata["vad"],
        llm=_build_realtime_model(model_name, voice_name),
        tts=_build_tts(),
    )

    await session.start(room=ctx.room, agent=assistant)
    await session.say(WELCOME_MESSAGE, allow_interruptions=True)


if __name__ == "__main__":
    cli.run_app(server)
