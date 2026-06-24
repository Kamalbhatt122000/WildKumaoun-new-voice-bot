import unittest

from fastapi.testclient import TestClient

from app.api import app, pbx_backend, request_store
from app.services.livekit_dispatch import FakeLiveKitDispatchService


class PbxApiTests(unittest.TestCase):
    def setUp(self) -> None:
        if hasattr(request_store, "clear"):
            request_store.clear()
        pbx_backend.reset()
        pbx_backend._extension_room_map.clear()
        pbx_backend._extension_room_map.update({"203": "205", "301": "301"})
        pbx_backend._livekit_dispatch = FakeLiveKitDispatchService()
        self.client = TestClient(app)

    def test_start_call_maps_extension_to_room(self) -> None:
        response = self.client.post(
            "/api/v1/pbx/calls/start",
            json={"call_id": "call-1", "extension": "203"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["call_id"], "call-1")
        self.assertEqual(payload["extension"], "203")
        self.assertEqual(payload["room_number"], "205")
        self.assertIn("WildKumaon guest assistant", payload["assistant_message"])
        self.assertEqual(payload["livekit_room_name"], "pbx-call-1")
        self.assertEqual(payload["livekit_participant_identity"], "pbx-bridge-call-1")
        self.assertEqual(payload["livekit_agent_name"], "wildkumaon-guest-assistant")
        self.assertEqual(payload["livekit_dispatch_id"], "dispatch-call-1")
        self.assertEqual(payload["livekit_participant_token"], "test-token")

    def test_message_flow_creates_request_without_reasking_room_number(self) -> None:
        self.client.post("/api/v1/pbx/calls/start", json={"call_id": "call-2", "extension": "203"})

        response = self.client.post(
            "/api/v1/pbx/calls/call-2/messages",
            json={"message": "Please send two water bottles."},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("2 drinking water", payload["assistant_message"])
        self.assertEqual(payload["room_number"], "205")
        self.assertEqual(payload["memory"]["caller_extension"], "203")
        self.assertEqual(payload["structured_request"]["request"]["caller_extension"], "203")
        self.assertEqual(payload["structured_request"]["request"]["room_number"], "205")

    def test_service_update_can_mark_callback_required(self) -> None:
        self.client.post("/api/v1/pbx/calls/start", json={"call_id": "call-3", "extension": "301"})

        response = self.client.post(
            "/api/v1/pbx/service-updates",
            json={
                "call_id": "call-3",
                "request_id": "REQ-00001",
                "status": "Delayed by 30 minutes",
                "eta_minutes": 30,
                "callback_required": True,
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["call_id"], "call-3")
        self.assertEqual(payload["extension"], "301")
        self.assertTrue(payload["callback_required"])

        updates_response = self.client.get("/api/v1/pbx/service-updates", params={"callback_required_only": "true"})
        self.assertEqual(updates_response.status_code, 200)
        updates_payload = updates_response.json()
        self.assertEqual(len(updates_payload["updates"]), 1)
        self.assertEqual(updates_payload["updates"][0]["request_id"], "REQ-00001")


if __name__ == "__main__":
    unittest.main()
