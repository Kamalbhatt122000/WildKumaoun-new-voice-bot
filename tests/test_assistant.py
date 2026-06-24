import unittest

from app.services.assistant import ConversationManager, get_welcome_message
from app.services.backend import InMemoryRequestStore


class ConversationManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = InMemoryRequestStore()
        self.manager = ConversationManager(self.store)
        self.session_id = "room-guest-1"
        self.manager.start_session(self.session_id)

    def test_exact_welcome_message(self) -> None:
        self.assertEqual(
            get_welcome_message(),
            "Hello, this is the WildKumaon guest assistant. This conversation may be recorded for service quality. How may I help you today?",
        )

    def test_request_waits_for_room_then_submits(self) -> None:
        reply, request, session = self.manager.handle_message(self.session_id, "Please send two water bottles.")
        self.assertEqual(reply, "May I have your room number please?")
        self.assertIsNone(request)
        self.assertIsNotNone(session.pending_request)

        reply, request, session = self.manager.handle_message(self.session_id, "205")
        self.assertIn("2 drinking water", reply)
        self.assertIsNotNone(request)
        self.assertEqual(request.room_number, "205")
        self.assertEqual(request.quantity, 2)
        self.assertEqual(len(session.memory.previous_requests), 1)

    def test_room_number_is_reused_for_next_request(self) -> None:
        self.manager.handle_message(self.session_id, "Room 301")
        reply, request, _ = self.manager.handle_message(self.session_id, "The AC is not cooling.")
        self.assertIn("maintenance team", reply)
        self.assertIsNotNone(request)
        self.assertEqual(request.room_number, "301")
        self.assertEqual(request.department, "maintenance")

    def test_emergency_flow_becomes_urgent(self) -> None:
        reply, request, session = self.manager.handle_message(self.session_id, "There is smoke in my room.")
        self.assertEqual(
            reply,
            "This appears to be an emergency. May I have your room number so I can notify hotel staff immediately?",
        )
        self.assertIsNone(request)
        self.assertTrue(session.pending_request.emergency)

        reply, request, _ = self.manager.handle_message(self.session_id, "410")
        self.assertIn("notifying hotel staff immediately", reply)
        self.assertIsNotNone(request)
        self.assertEqual(request.urgency, "urgent")
        self.assertEqual(request.department, "emergency")

    def test_no_electricity_is_not_treated_as_farewell(self) -> None:
        self.manager.handle_message(self.session_id, "Room 108")
        reply, request, _ = self.manager.handle_message(self.session_id, "There is no electricity in my room.")
        self.assertIn("maintenance team", reply)
        self.assertIsNotNone(request)
        self.assertEqual(request.item_or_issue, "electricity issue")

    def test_repeated_missing_room_prompt_uses_different_wording(self) -> None:
        first_reply, _, _ = self.manager.handle_message(self.session_id, "Please send water.")
        second_reply, _, _ = self.manager.handle_message(self.session_id, "Yes, please send it.")

        self.assertEqual(first_reply, "May I have your room number please?")
        self.assertEqual(second_reply, "Please share your room number so I can forward the request.")


if __name__ == "__main__":
    unittest.main()
