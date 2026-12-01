"""Command-line interface for pangram-cli."""

import hashlib
import json
import math
import os
import sys
from typing import Any

import click
import requests
from dotenv import load_dotenv
from pangram import Pangram

from . import __version__

load_dotenv()

DEFAULT_MODEL = "pangram-4"

# Pangram 4 bills per started 100-word block, minimum one block per input.
# Words are counted by whitespace split of the submitted text (window word_count
# runs higher). Rates measured 2026-11-30 against get_usage():
#   predict: 50 words = $0.05, 250 words = $0.15
#   bulk:    2428 + 1363 words = 25 + 14 blocks = $1.56
WORDS_PER_BLOCK = 100
PREDICT_PRICE_PER_BLOCK_USD = 0.05
BULK_PRICE_PER_BLOCK_USD = 0.04
# The bulk API rejects a request over this many billable blocks (HTTP 413).
MAX_BULK_BLOCKS = 1000

Result = dict[str, Any]


def pb_data(text: str, price_per_block: float) -> dict[str, Any]:
    """Client-computed fields for the x-pb-data pocket, from the text as submitted."""
    words = len(text.split())
    blocks = max(1, math.ceil(words / WORDS_PER_BLOCK))
    return {
        "words_total": words,
        "billable_blocks": blocks,
        "estimated_cost_usd": round(blocks * price_per_block, 2),
    }


def strip_fm(text: str) -> str:
    """Remove a leading YAML frontmatter block (--- ... --- or ...). Unterminated blocks are kept."""
    lines = text.lstrip("\ufeff").splitlines(keepends=True)
    if not lines or lines[0].rstrip() != "---":
        return text
    for n, line in enumerate(lines[1:], start=1):
        if line.rstrip() in ("---", "..."):
            return "".join(lines[n + 1 :]).lstrip("\r\n")
    return text


def read_inputs(files: tuple[str, ...]) -> list[tuple[str, str]]:
    """Return (id, text) pairs. No files means stdin. Duplicate paths are dropped."""
    paths = list(dict.fromkeys(files)) or ["-"]
    inputs = []
    for path in paths:
        if path == "-":
            inputs.append(("-", sys.stdin.read()))
        else:
            with open(path, encoding="utf-8") as f:
                inputs.append((path, f.read()))
    return inputs


def idempotency_key(model: str, items: list[dict[str, str]]) -> str:
    """Stable key so a retried submission replays the original job instead of billing again."""
    payload = json.dumps({"model": model, "items": items}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def run_bulk(client: Pangram, model: str, items: list[dict[str, str]]) -> dict[str, Result]:
    """Submit items as one bulk job. Returns id -> result, or id -> {"error": ...}."""
    job = client.submit_bulk(
        items=items, model=model, idempotency_key=idempotency_key(model, items)
    )
    bulk_id = str(job["bulk_id"])
    if sys.stderr.isatty():
        click.echo(f"Bulk job {bulk_id}: {len(items)} inputs, waiting...", err=True)
    client.wait_for_bulk(bulk_id)
    results = client.get_bulk_results(bulk_id)

    out: dict[str, Result] = {}
    for item in results["items"]:
        if item.get("result") is not None:
            out[str(item["id"])] = dict(item["result"])  # type: ignore[arg-type]
        else:
            out[str(item["id"])] = {"error": item.get("error") or item.get("stage")}
    for failed in results["failed_items"]:
        out[str(failed["id"])] = {"error": failed.get("error") or failed.get("stage")}
    return out


def require_api_key() -> None:
    if not os.environ.get("PANGRAM_API_KEY"):
        click.echo(
            "Error: PANGRAM_API_KEY is not set. Add it to .env or set it in your environment.",
            err=True,
        )
        sys.exit(1)


def show_account(usage: bool, balance: bool, month: str | None, output_json: bool) -> None:
    """Print usage or balance. Both are free account queries, no billable call."""
    require_api_key()
    try:
        client = Pangram()
        if usage:
            u = client.get_usage(month)
            text = f"{u['month']} (UTC): {u['total_requests']} requests, ${float(u['total_cost_usd']):.2f}"
            data: dict[str, Any] = dict(u)
        else:
            b = client.get_balance()
            text = (
                f"${float(b['available_balance_usd']):.2f} available "
                f"(${float(b['purchased_balance_usd']):.2f} purchased, "
                f"${float(b['subscription_included_balance_usd']):.2f} subscription)"
            )
            data = dict(b)
    except (ValueError, TimeoutError, requests.RequestException) as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    click.echo(json.dumps(data, indent=2) if output_json else text)


def show_estimate(
    ordered: list[str], texts: dict[str, str], empty: list[str], output_json: bool
) -> None:
    """Print the x-pb-data estimate for each input without calling the API."""
    bulk = len(texts) > 1
    price = BULK_PRICE_PER_BLOCK_USD if bulk else PREDICT_PRICE_PER_BLOCK_USD
    est = {i: pb_data(texts[i], price) for i in ordered if i in texts}
    single = len(ordered) == 1

    if output_json:
        rows = [
            {"error": "empty input"} if i in empty else {"x-pb-data": est[i]} for i in ordered
        ]
        out: Any = rows[0] if single else [{"id": i, **r} for i, r in zip(ordered, rows)]
        click.echo(json.dumps(out, indent=2))
    else:
        for i in ordered:
            if i in empty:
                click.echo(f"{i}: error: empty input", err=True)
                continue
            d = est[i]
            line = f"{d['words_total']} words, {d['billable_blocks']} blocks, ${d['estimated_cost_usd']:.2f}"
            click.echo(line if single else f"{i}: {line}")
        if bulk:
            words = sum(d["words_total"] for d in est.values())
            blocks = sum(d["billable_blocks"] for d in est.values())
            cost = sum(d["estimated_cost_usd"] for d in est.values())
            click.echo(
                f"total: {len(est)} inputs, {words} words, {blocks} blocks, ${cost:.2f} (bulk)"
            )

    blocks = sum(d["billable_blocks"] for d in est.values())
    too_big = bulk and blocks > MAX_BULK_BLOCKS
    if too_big:
        click.echo(
            f"Error: {blocks} blocks exceeds the bulk limit of {MAX_BULK_BLOCKS} per request.",
            err=True,
        )
    sys.exit(1 if empty or too_big else 0)


@click.command()
@click.version_option(version=__version__, prog_name="pangram")
@click.option("--json", "output_json", is_flag=True, help="Output full JSON response.")
@click.option(
    "--strip-frontmatter",
    "-s",
    is_flag=True,
    help="Remove a leading YAML frontmatter block before classifying.",
)
@click.option(
    "--model",
    default=DEFAULT_MODEL,
    show_default=True,
    help="Detection model selector (see your key's models with the SDK's list_models()).",
)
@click.option(
    "--dry-run",
    "-n",
    is_flag=True,
    help="Show words, billable blocks, and estimated cost without calling the API.",
)
@click.option("--usage", is_flag=True, help="Show this key's usage for a UTC month (free).")
@click.option(
    "--month", metavar="YYYY-MM", help="Month for --usage (default: current UTC month)."
)
@click.option("--balance", is_flag=True, help="Show the account's credit balance (free).")
@click.argument(
    "files", nargs=-1, type=click.Path(exists=True, dir_okay=False, allow_dash=True)
)
def main(
    files: tuple[str, ...],
    output_json: bool,
    strip_frontmatter: bool,
    model: str,
    dry_run: bool,
    usage: bool,
    month: str | None,
    balance: bool,
) -> None:
    """Detect AI-generated text using the Pangram Labs API.

    FILES are text files to classify. With no FILES, or '-', read from stdin.
    Multiple files are submitted as a single bulk job.

    --dry-run estimates cost without calling the API or needing a key.
    --usage and --balance query the account instead and read no input.
    """
    if month and not usage:
        raise click.UsageError("--month requires --usage.")
    if usage or balance:
        if usage and balance:
            raise click.UsageError("--usage and --balance cannot be combined.")
        if files:
            raise click.UsageError("--usage and --balance take no FILES.")
        if dry_run:
            raise click.UsageError("--dry-run cannot be combined with --usage or --balance.")
        show_account(usage, balance, month, output_json)
        return

    inputs = read_inputs(files)
    if strip_frontmatter:
        inputs = [(i, strip_fm(text)) for i, text in inputs]
    empty = [i for i, text in inputs if not text.strip()]
    inputs = [(i, text) for i, text in inputs if text.strip()]

    if not inputs and not files:
        click.echo(main.get_help(click.Context(main)))
        sys.exit(0)

    texts = dict(inputs)
    ordered = list(dict.fromkeys(files)) or ["-"]
    if dry_run:
        show_estimate(ordered, texts, empty, output_json)

    require_api_key()

    results: dict[str, Result] = {i: {"error": "empty input"} for i in empty}
    price = PREDICT_PRICE_PER_BLOCK_USD if len(inputs) == 1 else BULK_PRICE_PER_BLOCK_USD
    try:
        client = Pangram()
        if len(inputs) == 1:
            only_id, only_text = inputs[0]
            results[only_id] = dict(client.predict(only_text, model=model))
        elif inputs:
            items = [{"id": i, "text": text} for i, text in inputs]
            results.update(run_bulk(client, model, items))
    except (ValueError, TimeoutError, requests.RequestException) as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    failed = [i for i in ordered if "error" in results.get(i, {"error": "missing"})]
    single = len(ordered) == 1

    if output_json:
        rows = []
        for i in ordered:
            r = results.get(i, {"error": "no result returned"})
            row = r if "error" in r else {**r, "x-pb-data": pb_data(texts[i], price)}
            rows.append(row if single else {"id": i, **row})
        click.echo(json.dumps(rows[0] if single else rows, indent=2))
    else:
        for i in ordered:
            r = results.get(i, {"error": "no result returned"})
            if "error" in r:
                click.echo(f"{i}: error: {r['error']}", err=True)
            elif single:
                click.echo(r["prediction_short"])
            else:
                click.echo(f"{i}: {r['prediction_short']}")

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
