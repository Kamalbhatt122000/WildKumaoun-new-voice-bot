import json
import unittest
from pathlib import Path
from uuid import uuid4

from app.livekit_runtime import AgentMemory, LocalRequestJournal
from app.models import GuestRequest


class LiveKitRuntimeTests(unittest.TestCase):
    def test_agent_memory_defaults(self) -> None:
        memory = AgentMemory()
        self.assertIsNone(memory.room_number)
        self.assertEqual(memory.guest_language, "unknown")
        self.assertEqual(memory.previous_requests, [])

    def test_local_request_journal_writes_jsonl_record(self) -> None:
        runtime_dir = Path("runtime")
        runtime_dir.mkdir(exist_ok=True)
        path = runtime_dir / f"test-requests-{uuid4().hex}.jsonl"
        journal = LocalRequestJournal(path)
        request = GuestRequest(
            room_number="205",
            request_summary="Guest requested 2 drinking water",
            department="housekeeping",
            item_or_issue="drinking water",
            quantity=2,
            urgency="normal",
            preferred_time=None,
            language_used="english",
            human_transfer_requested=False,
        )

        request_id = journal.record(request)

        self.assertTrue(request_id.startswith("WK-"))
        rows = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(rows), 1)
        payload = json.loads(rows[0])
        self.assertEqual(payload["request_id"], request_id)
        self.assertEqual(payload["request"]["room_number"], "205")


if __name__ == "__main__":
    unittest.main()
