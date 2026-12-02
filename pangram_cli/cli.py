"""Command-line interface for pangram-cli."""

import hashlib
import json
import os
import sys
from typing import Any

import click
import requests
from dotenv import load_dotenv

from . import __version__
from .client import Client, PangramError
from .pricing import (
    BULK_PRICE_PER_BLOCK_USD,
    MAX_BULK_BLOCKS,
    PREDICT_PRICE_PER_BLOCK_USD,
    pb_data,
)

load_dotenv()

DEFAULT_MODEL = "pangram-4"

Result = dict[str, Any]
ERRORS = (PangramError, TimeoutError, requests.RequestException)

__all__ = ["DEFAULT_MODEL", "main", "pb_data", "strip_fm"]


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


def bulk_chunks(inputs: list[tuple[str, str]]) -> tuple[list[list[tuple[str, str]]], list[str]]:
    """Pack inputs, in order, into bulk requests of at most MAX_BULK_BLOCKS billable blocks.

    Returns the chunks and the ids of inputs too large for any single request.
    """
    chunks: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] = []
    used = 0
    oversized: list[str] = []
    for i, text in inputs:
        blocks = pb_data(text, BULK_PRICE_PER_BLOCK_USD)["billable_blocks"]
        if blocks > MAX_BULK_BLOCKS:
            oversized.append(i)
            continue
        if current and used + blocks > MAX_BULK_BLOCKS:
            chunks.append(current)
            current, used = [], 0
        current.append((i, text))
        used += blocks
    if current:
        chunks.append(current)
    return chunks, oversized


OVERSIZED = f"over {MAX_BULK_BLOCKS} billable blocks; too large for a bulk request"


def run_bulk(client: Client, model: str, items: list[dict[str, str]]) -> dict[str, Result]:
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
        client = Client()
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
    except ERRORS as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    click.echo(json.dumps(data, indent=2) if output_json else text)


def show_estimate(
    ordered: list[str], texts: dict[str, str], empty: list[str], output_json: bool
) -> None:
    """Print the x-pb-data estimate for each input without calling the API."""
    bulk = len(texts) > 1
    price = BULK_PRICE_PER_BLOCK_USD if bulk else PREDICT_PRICE_PER_BLOCK_USD
    chunks, oversized = bulk_chunks([(i, texts[i]) for i in ordered if i in texts]) if bulk else ([], [])
    errors = {i: "empty input" for i in empty} | {i: OVERSIZED for i in oversized}
    est = {i: pb_data(texts[i], price) for i in ordered if i in texts and i not in errors}
    single = len(ordered) == 1

    if output_json:
        rows = [
            {"error": errors[i]} if i in errors else {"x-pb-data": est[i]} for i in ordered
        ]
        out: Any = rows[0] if single else [{"id": i, **r} for i, r in zip(ordered, rows)]
        click.echo(json.dumps(out, indent=2))
    else:
        for i in ordered:
            if i in errors:
                click.echo(f"{i}: error: {errors[i]}", err=True)
                continue
            d = est[i]
            line = f"{d['words_total']} words, {d['billable_blocks']} blocks, ${d['estimated_cost_usd']:.2f}"
            click.echo(line if single else f"{i}: {line}")
        if bulk:
            words = sum(d["words_total"] for d in est.values())
            blocks = sum(d["billable_blocks"] for d in est.values())
            cost = sum(d["estimated_cost_usd"] for d in est.values())
            requests_note = f" in {len(chunks)} requests" if len(chunks) > 1 else ""
            click.echo(
                f"total: {len(est)} inputs, {words} words, {blocks} blocks, ${cost:.2f} "
                f"(bulk{requests_note})"
            )

    sys.exit(1 if errors else 0)


class ClassifyCommand(click.Command):
    """The classification command, with `api` as a reserved first argument (DEC-012)."""

    def main(  # type: ignore[override]
        self, args: Any = None, prog_name: str | None = None, **extra: Any
    ) -> Any:
        argv = list(sys.argv[1:] if args is None else args)
        if argv[:1] == ["api"]:
            from .api import api

            return api.main(argv[1:], prog_name="pangram api", **extra)
        return super().main(argv, prog_name=prog_name, **extra)


@click.command(cls=ClassifyCommand)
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
    help="Detection model selector (list your key's models: pangram api /models).",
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

    'pangram api --help' sends raw API requests. To classify a file named
    'api', write './api'.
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
        client = Client()
        if len(inputs) == 1:
            only_id, only_text = inputs[0]
            results[only_id] = dict(client.predict(only_text, model=model))
        elif inputs:
            chunks, oversized = bulk_chunks(inputs)
            results.update({i: {"error": OVERSIZED} for i in oversized})
            for n, chunk in enumerate(chunks):
                items = [{"id": i, "text": text} for i, text in chunk]
                try:
                    results.update(run_bulk(client, model, items))
                except ERRORS as e:
                    if n == 0:
                        raise
                    # Keep results already paid for; mark this request's inputs failed.
                    click.echo(f"Error: bulk request {n + 1} of {len(chunks)}: {e}", err=True)
                    results.update({i: {"error": str(e)} for i, _ in chunk})
    except ERRORS as e:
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
