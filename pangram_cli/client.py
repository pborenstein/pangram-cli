"""HTTP client for the Pangram REST API (https://docs.pangram.com/api-reference/).

Calls the API directly instead of through pangram-sdk (DEC-011). Response bodies
are returned as the server sent them.
"""

import os
import time
from collections.abc import Callable
from typing import Any

import requests

HOSTS = {
    "text": "https://text.external-api.pangram.com",
    "image": "https://image.external-api.pangram.com",
    "video": "https://video.external-api.pangram.com",
    "file": "https://file-external.api.pangram.com",
    "plagiarism": "https://plagiarism.api.pangram.com",
}
TEXT = HOSTS["text"]

REQUEST_TIMEOUT_SECONDS = 30
PREDICT_TIMEOUT_SECONDS = 300
BULK_TIMEOUT_SECONDS = 3600
TASK_POLL_SECONDS = 0.5
BULK_POLL_SECONDS = 2.0
MAX_429_RETRIES = 3
MAX_RETRY_AFTER_SECONDS = 60.0
RESULTS_PAGE_SIZE = 1000  # API maximum for /bulk/{id}/results

BULK_TERMINAL = {"succeeded", "failed", "partial"}

# What each status means for this API, from the reference's error tables.
STATUS_HINTS = {
    400: "bad request",
    401: "invalid or missing API key",
    402: "insufficient credits",
    403: "forbidden (model not enabled for this key, or not your task)",
    404: "not found (or no longer retained)",
    413: "request too large",
    415: "unsupported media type",
    422: "invalid request",
    429: "rate limited",
    500: "server error",
    503: "service unavailable",
}


class PangramError(Exception):
    """Any failure reported by the API or while waiting on it."""


class ApiError(PangramError):
    """The API answered with an HTTP error status."""

    def __init__(self, status: int, body: Any, url: str) -> None:
        self.status = status
        self.body = body
        self.url = url
        super().__init__(self._message())

    def _message(self) -> str:
        hint = STATUS_HINTS.get(self.status, "error")
        detail = self.body
        if isinstance(detail, dict):
            detail = detail.get("detail") or detail.get("error") or detail
            if isinstance(detail, dict):  # image/video nest {"error": {"error": ...}}
                detail = detail.get("error") or detail
        text = str(detail).strip() if detail not in (None, "") else ""
        return f"HTTP {self.status} {hint}" + (f": {text}" if text else "")


def parse_body(response: requests.Response) -> Any:
    """JSON body if it parses, otherwise the text."""
    try:
        return response.json()
    except ValueError:
        return response.text


class Client:
    """Pangram REST API client. Method names follow the endpoints they call."""

    def __init__(
        self,
        api_key: str | None = None,
        session: requests.Session | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        key = api_key or os.environ.get("PANGRAM_API_KEY")
        if not key:
            raise PangramError("PANGRAM_API_KEY is not set")
        self.api_key = key
        self.session = session or requests.Session()
        self.sleep = sleep

    def send(
        self,
        method: str,
        url: str,
        *,
        retry_429: bool = True,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> requests.Response:
        """Send one request with the key attached. Never raises on HTTP status.

        With retry_429, a 429 is retried up to MAX_429_RETRIES times after its
        Retry-After delay.
        """
        all_headers = {"x-api-key": self.api_key, **(headers or {})}
        kwargs.setdefault("timeout", REQUEST_TIMEOUT_SECONDS)
        attempts = 0
        while True:
            response = self.session.request(method, url, headers=all_headers, **kwargs)
            if response.status_code != 429 or not retry_429 or attempts >= MAX_429_RETRIES:
                return response
            attempts += 1
            self.sleep(retry_after(response))

    def call(self, method: str, path: str, **kwargs: Any) -> Any:
        """Request a text-host path and return its JSON body; raise ApiError on >= 400."""
        url = f"{TEXT}/{path.lstrip('/')}"
        response = self.send(method, url, **kwargs)
        body = parse_body(response)
        if response.status_code >= 400:
            raise ApiError(response.status_code, body, url)
        return body

    # -- account (free) ------------------------------------------------------

    def list_models(self) -> list[str]:
        return list(self.call("GET", "/models")["models"])

    def get_usage(self, month: str | None = None) -> dict[str, Any]:
        params = {"month": month} if month else None
        return dict(self.call("GET", "/usage", params=params))

    def get_balance(self) -> dict[str, Any]:
        return dict(self.call("GET", "/balance"))

    def get_limits(self) -> dict[str, Any]:
        return dict(self.call("GET", "/limits"))

    # -- single text (billable) ----------------------------------------------

    def submit_task(self, text: str, *, model: str) -> str:
        """POST /task. Returns the task_id."""
        return str(self.call("POST", "/task", json={"text": text, "model": model})["task_id"])

    def get_task(self, task_id: str) -> dict[str, Any]:
        return dict(self.call("GET", f"/task/{task_id}"))

    def wait_for_task(
        self, task_id: str, *, timeout: float = PREDICT_TIMEOUT_SECONDS
    ) -> dict[str, Any]:
        """Poll GET /task/{id} until STAGE_SUCCESS (returned) or STAGE_FAILED (raised)."""
        deadline = time.monotonic() + timeout
        while True:
            body = self.get_task(task_id)
            stage = body.get("stage")
            if stage == "STAGE_SUCCESS":
                return body
            if stage == "STAGE_FAILED":
                raise PangramError(f"task {task_id} failed: {body.get('headline') or 'no reason'}")
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"task {task_id} did not finish within {timeout:.0f}s; "
                    f"fetch it later with: pangram api /task/{task_id}"
                )
            self.sleep(TASK_POLL_SECONDS)

    def predict(self, text: str, *, model: str) -> dict[str, Any]:
        """Submit one text and wait for its result (the GET /task/{id} body)."""
        return self.wait_for_task(self.submit_task(text, model=model))

    # -- bulk (billable) -----------------------------------------------------

    def submit_bulk(
        self, *, items: list[dict[str, str]], model: str, idempotency_key: str
    ) -> dict[str, Any]:
        """POST /bulk with an Idempotency-Key header."""
        return dict(
            self.call(
                "POST",
                "/bulk",
                json={"items": items, "model": model},
                headers={"Idempotency-Key": idempotency_key},
            )
        )

    def get_bulk(self, bulk_id: str) -> dict[str, Any]:
        return dict(self.call("GET", f"/bulk/{bulk_id}"))

    def wait_for_bulk(
        self, bulk_id: str, *, timeout: float = BULK_TIMEOUT_SECONDS
    ) -> dict[str, Any]:
        """Poll GET /bulk/{id} until a terminal status."""
        deadline = time.monotonic() + timeout
        while True:
            body = self.get_bulk(bulk_id)
            if body.get("status") in BULK_TERMINAL:
                return body
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"bulk job {bulk_id} did not finish within {timeout:.0f}s "
                    f"(last status {body.get('status')}); results are kept 48 hours: "
                    f"pangram api '/bulk/{bulk_id}/results'"
                )
            self.sleep(BULK_POLL_SECONDS)

    def get_bulk_results(self, bulk_id: str) -> dict[str, Any]:
        """All pages of GET /bulk/{id}/results, with items and failed_items concatenated."""
        items: list[Any] = []
        failed: list[Any] = []
        offset = 0
        total: int | None = None
        while total is None or offset < total:
            page = self.call(
                "GET",
                f"/bulk/{bulk_id}/results",
                params={"offset": offset, "limit": RESULTS_PAGE_SIZE},
            )
            total = int(page["total_items"])
            items.extend(page.get("items") or [])
            failed.extend(page.get("failed_items") or [])
            offset += RESULTS_PAGE_SIZE
        return {"bulk_id": bulk_id, "total_items": total, "items": items, "failed_items": failed}


def retry_after(response: requests.Response) -> float:
    """Seconds from a Retry-After header (delta form), clamped to [1, MAX_RETRY_AFTER_SECONDS]."""
    try:
        seconds = float(response.headers.get("Retry-After", "1"))
    except ValueError:
        seconds = 1.0
    return min(max(seconds, 1.0), MAX_RETRY_AFTER_SECONDS)
