import unittest

from agent import (
    _build_gemini_tts,
    _is_gemini_31_live_model,
)
from app.prompts import WELCOME_MESSAGE


class AgentEntrypointTests(unittest.TestCase):
    def test_gemini_31_live_detection(self) -> None:
        self.assertTrue(_is_gemini_31_live_model("gemini-3.1-flash-live-preview"))
        self.assertFalse(_is_gemini_31_live_model("gemini-2.5-flash-native-audio-preview-12-2025"))

    def test_build_gemini_tts_uses_google_tts_models(self) -> None:
        import os

        old_api_key = os.environ.get("GOOGLE_API_KEY")
        old_model = os.environ.get("WILDKUMAON_GEMINI_TTS_MODEL")
        try:
            os.environ["GOOGLE_API_KEY"] = "test-key"
            os.environ["WILDKUMAON_GEMINI_TTS_MODEL"] = "gemini-3.1-flash-tts-preview"
            tts = _build_gemini_tts("Puck")

            self.assertEqual(tts.model, "gemini-3.1-flash-tts-preview")
            self.assertEqual(tts._opts.voice_name, "Puck")
            self.assertIn("exactly as written", tts._opts.instructions)
        finally:
            if old_api_key is None:
                os.environ.pop("GOOGLE_API_KEY", None)
            else:
                os.environ["GOOGLE_API_KEY"] = old_api_key

            if old_model is None:
                os.environ.pop("WILDKUMAON_GEMINI_TTS_MODEL", None)
            else:
                os.environ["WILDKUMAON_GEMINI_TTS_MODEL"] = old_model

    def test_welcome_message_constant_remains_exact(self) -> None:
        self.assertEqual(
            WELCOME_MESSAGE,
            "Hello, this is the WildKumaon guest assistant. This conversation may be recorded for service quality. How may I help you today?",
        )


if __name__ == "__main__":
    unittest.main()
