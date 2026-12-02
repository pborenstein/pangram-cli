"""Tests for the pangram CLI."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from pangram_cli.cli import DEFAULT_MODEL, main, pb_data, strip_fm
from pangram_cli.client import PangramError


@pytest.fixture(autouse=True)
def api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PANGRAM_API_KEY", "test-key")


@pytest.fixture
def client():
    with patch("pangram_cli.cli.Client") as mock_pangram:
        yield mock_pangram.return_value


def write(tmp_path: Path, name: str, text: str) -> str:
    p = tmp_path / name
    p.write_text(text)
    return str(p)


def test_empty_stdin_shows_help() -> None:
    result = CliRunner().invoke(main, input="")
    assert result.exit_code == 0
    assert "Usage:" in result.output


def test_missing_api_key_shows_clean_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PANGRAM_API_KEY")
    with patch("pangram_cli.cli.load_dotenv"):
        result = CliRunner().invoke(main, input="the struggle is real")
    assert result.exit_code == 1
    assert "PANGRAM_API_KEY" in result.output
    assert "Traceback" not in result.output


def test_stdin_uses_predict_with_default_model(client: MagicMock) -> None:
    client.predict.return_value = {"prediction_short": "Human", "windows": []}
    result = CliRunner().invoke(main, input="Some text.")
    assert result.exit_code == 0
    assert result.output.strip() == "Human"
    client.predict.assert_called_once_with("Some text.", model=DEFAULT_MODEL)
    client.submit_bulk.assert_not_called()


def test_model_option(client: MagicMock, tmp_path: Path) -> None:
    client.predict.return_value = {"prediction_short": "AI", "windows": []}
    f = write(tmp_path, "a.md", "text")
    CliRunner().invoke(main, ["--model", "pangram-4.1", f])
    client.predict.assert_called_once_with("text", model="pangram-4.1")


def test_single_file_json_has_pb_data(client: MagicMock, tmp_path: Path) -> None:
    client.predict.return_value = {"prediction_short": "Human", "windows": [{"word_count": 999}]}
    f = write(tmp_path, "a.md", " ".join(["word"] * 201))
    result = CliRunner().invoke(main, ["--json", f])
    parsed = json.loads(result.output)
    assert parsed["prediction_short"] == "Human"
    assert parsed["x-pb-data"] == {
        "words_total": 201,
        "billable_blocks": 3,
        "estimated_cost_usd": 0.15,
    }


def test_pb_data_blocks() -> None:
    assert pb_data("one", 0.05)["billable_blocks"] == 1
    assert pb_data(" ".join(["w"] * 100), 0.05)["billable_blocks"] == 1
    assert pb_data(" ".join(["w"] * 101), 0.05)["billable_blocks"] == 2
    assert pb_data(" ".join(["w"] * 2428), 0.04)["estimated_cost_usd"] == 1.0


def bulk_client(client: MagicMock, items: list, failed: list | None = None) -> None:
    client.submit_bulk.return_value = {"bulk_id": "b1", "status": "queued"}
    client.wait_for_bulk.return_value = {"status": "succeeded"}
    client.get_bulk_results.return_value = {
        "bulk_id": "b1",
        "total_items": len(items) + len(failed or []),
        "items": items,
        "failed_items": failed or [],
    }


def test_multiple_files_use_bulk(client: MagicMock, tmp_path: Path) -> None:
    a = write(tmp_path, "a.md", "alpha")
    b = write(tmp_path, "b.md", "beta")
    bulk_client(client, [
        {"id": b, "result": {"prediction_short": "AI", "windows": []}},
        {"id": a, "result": {"prediction_short": "Human", "windows": []}},
    ])
    result = CliRunner().invoke(main, [a, b])
    assert result.exit_code == 0
    assert result.output.splitlines() == [f"{a}: Human", f"{b}: AI"]
    kwargs = client.submit_bulk.call_args.kwargs
    assert kwargs["items"] == [{"id": a, "text": "alpha"}, {"id": b, "text": "beta"}]
    assert kwargs["model"] == DEFAULT_MODEL
    assert kwargs["idempotency_key"]
    client.predict.assert_not_called()


def test_bulk_partial_failure(client: MagicMock, tmp_path: Path) -> None:
    a = write(tmp_path, "a.md", "alpha")
    b = write(tmp_path, "b.md", "beta")
    bulk_client(
        client,
        [{"id": a, "result": {"prediction_short": "Human", "windows": []}}],
        [{"id": b, "stage": "STAGE_FAILED", "error": "too short"}],
    )
    result = CliRunner().invoke(main, [a, b])
    assert result.exit_code == 1
    assert result.stdout.strip() == f"{a}: Human"
    assert f"{b}: error: too short" in result.stderr


def test_bulk_json_is_array_with_ids(client: MagicMock, tmp_path: Path) -> None:
    a = write(tmp_path, "a.md", "alpha")
    b = write(tmp_path, "b.md", "beta")
    bulk_client(client, [
        {"id": a, "result": {"prediction_short": "Human", "windows": [{"word_count": 5}]}},
        {"id": b, "result": {"prediction_short": "AI", "windows": [{"word_count": 5}]}},
    ])
    result = CliRunner().invoke(main, ["--json", a, b])
    parsed = json.loads(result.output)
    assert [r["id"] for r in parsed] == [a, b]
    assert parsed[0]["x-pb-data"] == {
        "words_total": 1,
        "billable_blocks": 1,
        "estimated_cost_usd": 0.04,
    }


def test_empty_file_reported_not_submitted(client: MagicMock, tmp_path: Path) -> None:
    a = write(tmp_path, "a.md", "alpha")
    e = write(tmp_path, "empty.md", "  \n")
    client.predict.return_value = {"prediction_short": "Human", "windows": []}
    result = CliRunner().invoke(main, [a, e])
    assert result.exit_code == 1
    assert result.stdout.strip() == f"{a}: Human"
    assert f"{e}: error: empty input" in result.stderr
    client.submit_bulk.assert_not_called()


def test_api_error_is_clean(client: MagicMock) -> None:
    client.predict.side_effect = PangramError("Pangram API error 402: insufficient balance")
    result = CliRunner().invoke(main, input="text")
    assert result.exit_code == 1
    assert "insufficient balance" in result.output
    assert "Traceback" not in result.output


def test_strip_fm() -> None:
    assert strip_fm("---\ntitle: x\ntags: []\n---\n\nBody text.\n") == "Body text.\n"
    assert strip_fm("\ufeff---\r\na: 1\r\n...\r\nBody") == "Body"
    assert strip_fm("No frontmatter\n---\nlater rule") == "No frontmatter\n---\nlater rule"
    assert strip_fm("---\nunterminated: true\nBody") == "---\nunterminated: true\nBody"


def test_strip_frontmatter_flag(client: MagicMock, tmp_path: Path) -> None:
    client.predict.return_value = {"prediction_short": "Human", "windows": []}
    f = write(tmp_path, "a.md", "---\ntitle: x\n---\nBody.")
    CliRunner().invoke(main, ["-s", f])
    client.predict.assert_called_once_with("Body.", model=DEFAULT_MODEL)


def test_frontmatter_kept_without_flag(client: MagicMock, tmp_path: Path) -> None:
    client.predict.return_value = {"prediction_short": "Human", "windows": []}
    f = write(tmp_path, "a.md", "---\ntitle: x\n---\nBody.")
    CliRunner().invoke(main, [f])
    client.predict.assert_called_once_with("---\ntitle: x\n---\nBody.", model=DEFAULT_MODEL)


def test_frontmatter_only_file_is_empty(client: MagicMock, tmp_path: Path) -> None:
    f = write(tmp_path, "a.md", "---\ntitle: x\n---\n\n")
    result = CliRunner().invoke(main, ["-s", f])
    assert result.exit_code == 1
    assert "empty input" in result.stderr
    client.predict.assert_not_called()


USAGE = {"month": "2026-12", "total_requests": 4, "total_cost_usd": "1.760000"}
BALANCE = {
    "purchased_balance_usd": "42.15000",
    "subscription_included_balance_usd": "10.00000",
    "available_balance_usd": "52.15000",
}


def test_usage_plain(client: MagicMock) -> None:
    client.get_usage.return_value = USAGE
    result = CliRunner().invoke(main, ["--usage"])
    assert result.exit_code == 0
    assert result.stdout.strip() == "2026-12 (UTC): 4 requests, $1.76"
    client.get_usage.assert_called_once_with(None)
    client.predict.assert_not_called()


def test_usage_json_with_month(client: MagicMock) -> None:
    client.get_usage.return_value = {**USAGE, "month": "2026-06"}
    result = CliRunner().invoke(main, ["--usage", "--month", "2026-06", "--json"])
    assert json.loads(result.stdout) == {**USAGE, "month": "2026-06"}
    client.get_usage.assert_called_once_with("2026-06")


def test_balance_plain_and_json(client: MagicMock) -> None:
    client.get_balance.return_value = BALANCE
    plain = CliRunner().invoke(main, ["--balance"])
    assert plain.stdout.strip() == "$52.15 available ($42.15 purchased, $10.00 subscription)"
    as_json = CliRunner().invoke(main, ["--balance", "--json"])
    assert json.loads(as_json.stdout) == BALANCE


def test_account_flags_do_not_read_stdin(client: MagicMock) -> None:
    client.get_usage.return_value = USAGE
    result = CliRunner().invoke(main, ["--usage"], input="some text")
    assert result.exit_code == 0
    client.predict.assert_not_called()
    client.submit_bulk.assert_not_called()


def test_account_flags_reject_files_and_each_other(client: MagicMock, tmp_path: Path) -> None:
    f = write(tmp_path, "a.md", "text")
    assert CliRunner().invoke(main, ["--usage", f]).exit_code == 2
    assert CliRunner().invoke(main, ["--usage", "--balance"]).exit_code == 2
    assert CliRunner().invoke(main, ["--month", "2026-06"]).exit_code == 2
    client.get_usage.assert_not_called()


def test_account_error_is_clean(client: MagicMock) -> None:
    client.get_balance.side_effect = PangramError("Pangram API error 401")
    result = CliRunner().invoke(main, ["--balance"])
    assert result.exit_code == 1
    assert "401" in result.stderr
    assert result.stdout == ""


def test_dry_run_single_needs_no_key(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("PANGRAM_API_KEY")
    f = write(tmp_path, "a.md", "---\ntitle: x\n---\n" + " ".join(["w"] * 250))
    with patch("pangram_cli.cli.Client") as mock_pangram, patch("pangram_cli.cli.load_dotenv"):
        result = CliRunner().invoke(main, ["-n", "-s", f])
    assert result.exit_code == 0
    assert result.stdout.strip() == "250 words, 3 blocks, $0.15"
    mock_pangram.assert_not_called()


def test_dry_run_bulk_plain_with_total(client: MagicMock, tmp_path: Path) -> None:
    a = write(tmp_path, "a.md", " ".join(["w"] * 2428))
    b = write(tmp_path, "b.md", " ".join(["w"] * 1363))
    result = CliRunner().invoke(main, ["--dry-run", a, b])
    assert result.exit_code == 0
    assert result.stdout.splitlines() == [
        f"{a}: 2428 words, 25 blocks, $1.00",
        f"{b}: 1363 words, 14 blocks, $0.56",
        "total: 2 inputs, 3791 words, 39 blocks, $1.56 (bulk)",
    ]
    client.submit_bulk.assert_not_called()


def test_dry_run_json(client: MagicMock, tmp_path: Path) -> None:
    a = write(tmp_path, "a.md", "one two")
    single = json.loads(CliRunner().invoke(main, ["-n", "--json", a]).stdout)
    assert single == {
        "x-pb-data": {"words_total": 2, "billable_blocks": 1, "estimated_cost_usd": 0.05}
    }
    b = write(tmp_path, "b.md", "three")
    multi = json.loads(CliRunner().invoke(main, ["-n", "--json", a, b]).stdout)
    assert [r["id"] for r in multi] == [a, b]
    assert multi[0]["x-pb-data"]["estimated_cost_usd"] == 0.04


def test_dry_run_splits_over_bulk_limit(client: MagicMock, tmp_path: Path) -> None:
    a = write(tmp_path, "a.md", " ".join(["w"] * 60000))
    b = write(tmp_path, "b.md", " ".join(["w"] * 50000))
    e = write(tmp_path, "e.md", "")
    result = CliRunner().invoke(main, ["-n", a, b, e])
    assert result.exit_code == 1
    assert f"{e}: error: empty input" in result.stderr
    assert "1100 blocks, $44.00 (bulk in 2 requests)" in result.stdout


def test_dry_run_oversized_input(client: MagicMock, tmp_path: Path) -> None:
    a = write(tmp_path, "a.md", "small")
    big = write(tmp_path, "big.md", " ".join(["w"] * 100001))
    result = CliRunner().invoke(main, ["-n", "--json", a, big])
    assert result.exit_code == 1
    rows = json.loads(result.stdout)
    assert "too large" in rows[1]["error"]
    assert rows[0]["x-pb-data"]["billable_blocks"] == 1


def test_bulk_split_into_requests(client: MagicMock, tmp_path: Path) -> None:
    a = write(tmp_path, "a.md", " ".join(["w"] * 60000))
    b = write(tmp_path, "b.md", " ".join(["w"] * 50000))
    c = write(tmp_path, "c.md", "tiny")
    client.submit_bulk.side_effect = [{"bulk_id": "b1"}, {"bulk_id": "b2"}]
    client.get_bulk_results.side_effect = [
        {"items": [{"id": a, "result": {"prediction_short": "AI"}}], "failed_items": []},
        {"items": [{"id": b, "result": {"prediction_short": "Human"}},
                   {"id": c, "result": {"prediction_short": "Mixed"}}], "failed_items": []},
    ]
    result = CliRunner().invoke(main, [a, b, c])
    assert result.exit_code == 0
    assert result.stdout.splitlines() == [f"{a}: AI", f"{b}: Human", f"{c}: Mixed"]
    sent = [[i["id"] for i in call.kwargs["items"]] for call in client.submit_bulk.call_args_list]
    assert sent == [[a], [b, c]]


def test_later_bulk_request_failure_keeps_paid_results(
    client: MagicMock, tmp_path: Path
) -> None:
    a = write(tmp_path, "a.md", " ".join(["w"] * 60000))
    b = write(tmp_path, "b.md", " ".join(["w"] * 50000))
    client.submit_bulk.side_effect = [{"bulk_id": "b1"}, PangramError("HTTP 402 insufficient credits")]
    client.get_bulk_results.return_value = {
        "items": [{"id": a, "result": {"prediction_short": "AI"}}], "failed_items": []}
    result = CliRunner().invoke(main, [a, b])
    assert result.exit_code == 1
    assert result.stdout.strip() == f"{a}: AI"
    assert "bulk request 2 of 2" in result.stderr
    assert f"{b}: error: HTTP 402" in result.stderr


def test_dry_run_rejects_account_flags(client: MagicMock) -> None:
    assert CliRunner().invoke(main, ["-n", "--usage"]).exit_code == 2

