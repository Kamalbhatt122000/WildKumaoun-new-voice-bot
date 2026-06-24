from __future__ import annotations

import json
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from itertools import count

from app.config import Settings
from app.models import GuestRequest, RequestSubmissionResult


class RequestStore(ABC):
    @abstractmethod
    def submit(self, request: GuestRequest) -> RequestSubmissionResult:
        raise NotImplementedError

    @abstractmethod
    def list_requests(self) -> list[RequestSubmissionResult]:
        raise NotImplementedError


class InMemoryRequestStore(RequestStore):
    def __init__(self) -> None:
        self._counter = count(1)
        self._requests: list[RequestSubmissionResult] = []

    def submit(self, request: GuestRequest) -> RequestSubmissionResult:
        result = RequestSubmissionResult(request_id=f"REQ-{next(self._counter):05d}", request=request)
        self._requests.append(result)
        return result

    def list_requests(self) -> list[RequestSubmissionResult]:
        return list(self._requests)

    def clear(self) -> None:
        self._counter = count(1)
        self._requests.clear()


class HttpRequestStore(RequestStore):
    def __init__(self, endpoint: str, api_key: str = "") -> None:
        self._endpoint = endpoint
        self._api_key = api_key

    def submit(self, request: GuestRequest) -> RequestSubmissionResult:
        payload = request.model_dump(mode="json")
        encoded = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        http_request = urllib.request.Request(self._endpoint, data=encoded, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(http_request, timeout=10) as response:
                body = response.read().decode("utf-8") or "{}"
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Failed to submit request to backend: {exc}") from exc

        parsed = json.loads(body)
        request_id = parsed.get("request_id") or parsed.get("id") or "external-request"
        return RequestSubmissionResult(request_id=request_id, request=request)

    def list_requests(self) -> list[RequestSubmissionResult]:
        return []


def build_request_store(settings: Settings) -> RequestStore:
    if settings.request_backend == "http":
        if not settings.request_endpoint:
            raise ValueError("WILDKUMAON_REQUEST_ENDPOINT is required when WILDKUMAON_REQUEST_BACKEND=http")
        return HttpRequestStore(settings.request_endpoint, settings.request_api_key)

    return InMemoryRequestStore()
