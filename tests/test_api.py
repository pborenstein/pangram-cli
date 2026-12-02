"""Tests for `pangram api`. HTTP is mocked with `responses`; nothing reaches the network."""

import json

import pytest
import responses
from click.testing import CliRunner
from responses import matchers

from pangram_cli.cli import main
from pangram_cli.client import HOSTS, TEXT


@pytest.fixture(autouse=True)
def api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PANGRAM_API_KEY", "test-key")


@pytest.fixture
def mocked():
    with responses.RequestsMock() as r:
        yield r


def run(*args: str, input: str | None = None):
    return CliRunner().invoke(main, ["api", *args], input=input)


def test_get_prints_body_unchanged(mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/models", json={"models": ["default", "pangram-4"]},
               match=[matchers.header_matcher({"x-api-key": "test-key"})])
    result = run("/models")
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {"models": ["default", "pangram-4"]}


def test_leading_slash_optional_and_query_kept(mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/bulk/b1/results", json={"items": []},
               match=[matchers.query_param_matcher({"offset": "100"})])
    assert run("bulk/b1/results?offset=100").exit_code == 0


def test_get_fields_become_query(mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/usage", json={},
               match=[matchers.query_param_matcher({"month": "2026-06"})])
    assert run("/usage", "-X", "GET", "-f", "month=2026-06").exit_code == 0


def test_http_error_exit_1_body_on_stdout(mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/task/nope", status=404, json={"detail": "Task not found"})
    result = run("/task/nope")
    assert result.exit_code == 1
    assert json.loads(result.stdout) == {"detail": "Task not found"}
    assert "HTTP 404" in result.stderr


def test_429_not_retried(mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/balance", status=429, json={"detail": "slow down"})
    assert run("/balance").exit_code == 1
    assert len(mocked.calls) == 1


def test_billable_refused_without_yes(mocked: responses.RequestsMock) -> None:
    result = run("/task", "-f", "text=one two three", "-f", "model=pangram-4")
    assert result.exit_code == 1
    assert "billable" in result.stderr
    assert "3 words, 1 blocks, $0.05" in result.stderr
    assert len(mocked.calls) == 0


def test_billable_sent_with_yes_and_typed_fields(mocked: responses.RequestsMock) -> None:
    mocked.post(f"{TEXT}/task", json={"task_id": "t1"}, match=[matchers.json_params_matcher(
        {"text": "hello", "model": "pangram-4", "public_dashboard_link": True})])
    result = run("/task", "-F", "text=@-", "-f", "model=pangram-4",
                 "-F", "public_dashboard_link=true", "--yes", input="hello")
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {"task_id": "t1"}


def test_bulk_input_and_header(mocked: responses.RequestsMock, tmp_path) -> None:
    body = {"items": [{"id": "a", "text": "x"}], "model": "pangram-4"}
    f = tmp_path / "b.json"
    f.write_text(json.dumps(body))
    refused = run("/bulk", "--input", str(f))
    assert "1 items, 1 blocks, $0.04 (bulk)" in refused.stderr
    mocked.post(f"{TEXT}/bulk", status=202, json={"bulk_id": "b1"}, match=[
        matchers.json_params_matcher(body), matchers.header_matcher({"Idempotency-Key": "k1"})])
    sent = run("/bulk", "--input", str(f), "-H", "Idempotency-Key: k1", "--yes")
    assert sent.exit_code == 0


def test_other_hosts_billable(mocked: responses.RequestsMock) -> None:
    assert "billable" in run("/", "--host", "plagiarism", "-f", "text=x").stderr
    assert "billable" in run("/v1/tasks", "--host", "image", "-f", "image_b64=x").stderr
    assert len(mocked.calls) == 0


def test_get_task_not_billable(mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/task/t1", json={"stage": "STAGE_SUCCESS"})
    assert run("/task/t1").exit_code == 0


def test_full_url_must_be_pangram_host(mocked: responses.RequestsMock) -> None:
    assert run("https://example.com/models").exit_code == 2
    mocked.get(f"{HOSTS['image']}/v1/tasks/t1", json={"stage": "STAGE_SUCCESS"})
    assert run(f"{HOSTS['image']}/v1/tasks/t1").exit_code == 0


def test_dry_run_needs_no_key_and_redacts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PANGRAM_API_KEY")
    result = run("-n", "/task", "-f", "text=hi", "-f", "model=pangram-4")
    assert result.exit_code == 0
    assert result.stdout.startswith(f"POST {TEXT}/task\n")
    assert "x-api-key: <redacted>" in result.stdout
    assert "test-key" not in result.stdout


def test_include_prints_status(mocked: responses.RequestsMock) -> None:
    mocked.get(f"{TEXT}/limits", json={"qps_limit": 5}, headers={"X-Thing": "1"})
    result = run("-i", "/limits")
    assert result.stdout.startswith("HTTP 200 OK\n")
    assert "X-Thing: 1" in result.stdout


def test_missing_key_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PANGRAM_API_KEY")
    result = run("/models")
    assert result.exit_code == 1
    assert "PANGRAM_API_KEY" in result.stderr


def test_file_named_api_with_dot_slash(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "api").write_text("one two")
    result = CliRunner().invoke(main, ["-n", "./api"])
    assert result.stdout.strip() == "2 words, 1 blocks, $0.05"
