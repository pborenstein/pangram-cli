"""Tests for the HTTP client. All HTTP is mocked with `responses`."""

import json

import pytest
import responses
from responses import matchers

from pangram_cli.client import TEXT, ApiError, Client, PangramError


@pytest.fixture
def client() -> Client:
    return Client(api_key="k", sleep=lambda s: None)


@pytest.fixture
def mocked():
    with responses.RequestsMock() as r:
        yield r


def test_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PANGRAM_API_KEY", raising=False)
    with pytest.raises(PangramError, match="PANGRAM_API_KEY"):
        Client()


def test_key_header_and_usage_month(client: Client, mocked: responses.RequestsMock) -> None:
    mocked.get(
        f"{TEXT}/usage",
        json={"month": "2026-06", "total_requests": 1, "total_cost_usd": "0.05"},
        match=[
            matchers.header_matcher({"x-api-key": "k"}),
            matchers.query_param_matcher({"month": "2026-06"}),
        ],
    )
    assert client.get_usage("2026-06")["month"] == "2026-06"


def test_usage_without_month_sends_no_param(client: Client, mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/usage", json={"month": "x"}, match=[matchers.query_param_matcher({})])
    client.get_usage(None)


def test_predict_submits_then_polls(client: Client, mocked: responses.RequestsMock) -> None:
    mocked.post(
        f"{TEXT}/task",
        json={"task_id": "t1"},
        match=[matchers.json_params_matcher({"text": "hi", "model": "pangram-4"})],
    )
    mocked.get(f"{TEXT}/task/t1", json={"task_id": "t1", "stage": "STAGE_INFERENCE"})
    done = {"stage": "STAGE_SUCCESS", "prediction_short": "Human", "windows": []}
    mocked.get(f"{TEXT}/task/t1", json=done)
    assert client.predict("hi", model="pangram-4") == done


def test_failed_task_raises_with_headline(client: Client, mocked: responses.RequestsMock) -> None:
    mocked.post(f"{TEXT}/task", json={"task_id": "t1"})
    mocked.get(f"{TEXT}/task/t1", json={"stage": "STAGE_FAILED", "headline": "too short"})
    with pytest.raises(PangramError, match="too short"):
        client.predict("hi", model="pangram-4")


def test_task_timeout_names_task_id(client: Client, mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/task/t9", json={"stage": "STAGE_INFERENCE"})
    with pytest.raises(TimeoutError, match="pangram api /task/t9"):
        client.wait_for_task("t9", timeout=0)


def test_http_error_message(client: Client, mocked: responses.RequestsMock) -> None:
    mocked.post(f"{TEXT}/task", status=402, json={"detail": "Insufficient balance"})
    with pytest.raises(ApiError) as e:
        client.predict("hi", model="pangram-4")
    assert e.value.status == 402
    assert str(e.value) == "HTTP 402 insufficient credits: Insufficient balance"


def test_nested_error_body() -> None:
    err = ApiError(422, {"error": {"error": "bad image", "error_code": "invalid_image"}}, "u")
    assert str(err) == "HTTP 422 invalid request: bad image"


def test_429_retried_then_succeeds(mocked: responses.RequestsMock) -> None:
    slept: list[float] = []
    client = Client(api_key="k", sleep=slept.append)
    mocked.get(f"{TEXT}/balance", status=429, headers={"Retry-After": "3"})
    mocked.get(f"{TEXT}/balance", json={"available_balance_usd": "1.00"})
    assert client.get_balance()["available_balance_usd"] == "1.00"
    assert slept == [3.0]


def test_429_not_retried_when_disabled(client: Client, mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/balance", status=429)
    assert client.send("GET", f"{TEXT}/balance", retry_429=False).status_code == 429
    assert len(mocked.calls) == 1


def test_bulk_submit_sends_idempotency_key(client: Client, mocked: responses.RequestsMock) -> None:
    items = [{"id": "a", "text": "x"}]
    mocked.post(
        f"{TEXT}/bulk",
        status=202,
        json={"bulk_id": "b1", "status": "queued"},
        match=[
            matchers.header_matcher({"Idempotency-Key": "key1"}),
            matchers.json_params_matcher({"items": items, "model": "pangram-4"}),
        ],
    )
    assert client.submit_bulk(items=items, model="pangram-4", idempotency_key="key1")["bulk_id"]


def test_wait_for_bulk_until_terminal(client: Client, mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/bulk/b1", json={"status": "running"})
    mocked.get(f"{TEXT}/bulk/b1", json={"status": "partial"})
    assert client.wait_for_bulk("b1")["status"] == "partial"


def test_bulk_results_pages(client: Client, mocked: responses.RequestsMock) -> None:
    import pangram_cli.client as mod

    mod_size = mod.RESULTS_PAGE_SIZE
    mod.RESULTS_PAGE_SIZE = 2
    try:
        url = f"{TEXT}/bulk/b1/results"
        mocked.get(
            url,
            json={"total_items": 3, "items": [{"id": "a"}, {"id": "b"}], "failed_items": []},
            match=[matchers.query_param_matcher({"offset": "0", "limit": "2"})],
        )
        mocked.get(
            url,
            json={"total_items": 3, "items": [], "failed_items": [{"id": "c"}]},
            match=[matchers.query_param_matcher({"offset": "2", "limit": "2"})],
        )
        out = client.get_bulk_results("b1")
    finally:
        mod.RESULTS_PAGE_SIZE = mod_size
    assert [i["id"] for i in out["items"]] == ["a", "b"]
    assert out["failed_items"] == [{"id": "c"}]
    assert json.dumps(out)
