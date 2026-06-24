# WildKumaon AI Guest Assistant

Python implementation of the WildKumaon guest assistant with two usable surfaces:

- a LiveKit voice agent entrypoint backed by the Gemini Live API
- a small FastAPI API for local session testing

## LiveKit agent

The main entrypoint is [agent.py](D:/WildKumaoun_New_Voice_Bot/agent.py). It:

- uses LiveKit Agents with the Google Gemini realtime plugin
- plays the required WildKumaon welcome message through Gemini TTS at session start
- keeps room-number and prior-request memory inside the agent session
- uses tools to store room numbers and create structured hotel service requests
- logs requests locally to `runtime/guest_requests.jsonl` instead of calling a hotel backend

### Run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m livekit.agents download-files
python agent.py dev
```

You can also use the newer LiveKit CLI flow if installed:

```bash
lk agent dev agent.py
```

Required environment variables:

- `LIVEKIT_URL`
- `LIVEKIT_API_KEY`
- `LIVEKIT_API_SECRET`
- `GOOGLE_API_KEY`

Optional environment variables:

- `WILDKUMAON_GEMINI_MODEL`
- `WILDKUMAON_GEMINI_VOICE`
- `WILDKUMAON_GEMINI_TTS_MODEL`
- `WILDKUMAON_GUEST_REQUEST_LOG`

Current default:

- `WILDKUMAON_GEMINI_MODEL=gemini-2.5-flash-native-audio-preview-12-2025`
- `WILDKUMAON_GEMINI_TTS_MODEL=gemini-3.1-flash-tts-preview`

This project now uses Gemini only: Gemini Live for the realtime conversation model and Gemini TTS for explicit server-triggered speech such as the opening welcome. ElevenLabs is no longer required.

The Gemini TTS path reuses `WILDKUMAON_GEMINI_VOICE`, so explicit `session.say(...)` turns and realtime conversation use the same configured Gemini voice name.

If you want to keep `WILDKUMAON_GEMINI_MODEL=gemini-3.1-flash-live-preview`:

- that is supported for the realtime conversation path
- the installed LiveKit Google realtime plugin still marks `generate_reply()` incompatible with that model
- this project avoids that limitation by using Gemini TTS for `session.say(...)` turns instead of `generate_reply()`

## Local API

For non-voice testing, the existing FastAPI app is still available:

```bash
uvicorn app.api:app --reload
```

## Notes

- No secrets are hardcoded.
- Gemini Live API support in LiveKit uses `livekit.plugins.google.realtime.RealtimeModel`.
- Silero VAD is prewarmed once per worker process for faster session startup.
