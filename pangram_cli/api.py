"""`pangram api`: send one raw request to the Pangram REST API (DEC-012).

Modeled on `gh api`. One invocation is one HTTP request; the response body is
printed as the server sent it. Billable endpoints need --yes (DEC-013).
"""

import json
import sys
from typing import Any
from urllib.parse import urlsplit

import click
import requests

from .client import HOSTS, STATUS_HINTS, Client, PangramError, parse_body
from .pricing import BULK_PRICE_PER_BLOCK_USD, PREDICT_PRICE_PER_BLOCK_USD, pb_data

# (host, method, path) for every request that bills.
BILLABLE = {
    (HOSTS["text"], "POST", "/task"),
    (HOSTS["text"], "POST", "/bulk"),
    (HOSTS["image"], "POST", "/v1/tasks"),
    (HOSTS["video"], "POST", "/v1/video/tasks"),
    (HOSTS["file"], "POST", "/"),
    (HOSTS["plagiarism"], "POST", "/"),
}


def resolve_url(endpoint: str, host: str) -> str:
    """A full https URL on a Pangram host, or a path on the chosen host."""
    if "://" in endpoint:
        parts = urlsplit(endpoint)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in HOSTS.values():
            raise click.UsageError(f"{origin} is not a Pangram API host; the key is not sent there.")
        return endpoint
    return f"{HOSTS[host]}/{endpoint.lstrip('/')}"


def typed_value(raw: str) -> Any:
    """-F conversion, as in gh: true/false/null and integers; @file and @- read text."""
    if raw.startswith("@"):
        source = raw[1:]
        if source == "-":
            return sys.stdin.read()
        with open(source, encoding="utf-8") as f:
            return f.read()
    if raw in ("true", "false"):
        return raw == "true"
    if raw == "null":
        return None
    try:
        return int(raw)
    except ValueError:
        return raw


def parse_fields(raw_fields: tuple[str, ...], typed_fields: tuple[str, ...]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for spec, typed in [(f, False) for f in raw_fields] + [(f, True) for f in typed_fields]:
        key, sep, value = spec.partition("=")
        if not sep or not key:
            raise click.UsageError(f"field {spec!r} must be key=value")
        fields[key] = typed_value(value) if typed else value
    return fields


def parse_headers(specs: tuple[str, ...]) -> dict[str, str]:
    headers: dict[str, str] = {}
    for spec in specs:
        name, sep, value = spec.partition(":")
        if not sep or not name.strip():
            raise click.UsageError(f"header {spec!r} must be 'Name: value'")
        headers[name.strip()] = value.strip()
    return headers


def billable(url: str, method: str) -> bool:
    parts = urlsplit(url)
    path = parts.path or "/"
    return (f"{parts.scheme}://{parts.netloc}", method, path.rstrip("/") or "/") in BILLABLE


def estimate(url: str, body: Any) -> str | None:
    """Cost line for text task and bulk bodies; None when the body can't be priced."""
    if not isinstance(body, dict):
        return None
    path = urlsplit(url).path.rstrip("/")
    if path == "/task" and isinstance(body.get("text"), str):
        d = pb_data(body["text"], PREDICT_PRICE_PER_BLOCK_USD)
        return f"{d['words_total']} words, {d['billable_blocks']} blocks, ${d['estimated_cost_usd']:.2f}"
    if path == "/bulk":
        texts = body.get("text") or [i.get("text", "") for i in body.get("items") or []]
        est = [pb_data(t, BULK_PRICE_PER_BLOCK_USD) for t in texts if isinstance(t, str)]
        if est:
            blocks = sum(d["billable_blocks"] for d in est)
            cost = sum(d["estimated_cost_usd"] for d in est)
            return f"{len(est)} items, {blocks} blocks, ${cost:.2f} (bulk)"
    return None


def show_request(method: str, url: str, params: dict[str, Any], headers: dict[str, str],
                 body: Any) -> None:
    prepared = requests.Request(method, url, params=params or None).prepare()
    click.echo(f"{method} {prepared.url}")
    for name, value in {"x-api-key": "<redacted>", **headers}.items():
        click.echo(f"{name}: {value}")
    if body is not None:
        click.echo("")
        click.echo(body if isinstance(body, str) else json.dumps(body, indent=2))


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.argument("endpoint")
@click.option("--host", type=click.Choice(sorted(HOSTS)), default="text", show_default=True,
              help="API host for a bare path.")
@click.option("-X", "--method", help="HTTP method (default GET, or POST with a body).")
@click.option("-f", "--raw-field", "raw_fields", multiple=True, metavar="KEY=VALUE",
              help="String field.")
@click.option("-F", "--field", "typed_fields", multiple=True, metavar="KEY=VALUE",
              help="Typed field: true, false, null, integers; @file or @- reads text.")
@click.option("--input", "input_file", type=click.File("r"), metavar="FILE",
              help="Request body as JSON ('-' for stdin). Fields then go in the query string.")
@click.option("-H", "--header", "header_specs", multiple=True, metavar="'NAME: VALUE'",
              help="Extra request header.")
@click.option("-i", "--include", is_flag=True, help="Print the status line and response headers.")
@click.option("-n", "--dry-run", is_flag=True, help="Print the request without sending it.")
@click.option("--yes", is_flag=True, help="Send a billable request without asking.")
def api(
    endpoint: str,
    host: str,
    method: str | None,
    raw_fields: tuple[str, ...],
    typed_fields: tuple[str, ...],
    input_file: Any,
    header_specs: tuple[str, ...],
    include: bool,
    dry_run: bool,
    yes: bool,
) -> None:
    """Send one request to the Pangram API and print the response body.

    ENDPOINT is a path as the API reference writes it (/models, /task/ID,
    /bulk/ID/results?offset=100) or a full URL on a Pangram host.

    Fields become a JSON body, or query parameters for GET and with --input.
    Requests that bill (POST /task, POST /bulk, image, video, file upload,
    plagiarism) need --yes, or confirmation at a terminal.
    """
    url = resolve_url(endpoint, host)
    fields = parse_fields(raw_fields, typed_fields)
    headers = parse_headers(header_specs)

    body: Any = None
    if input_file is not None:
        text = input_file.read()
        try:
            body = json.loads(text)
        except ValueError:
            raise click.UsageError("--input must be JSON.") from None
    verb = (method or ("POST" if body is not None or fields else "GET")).upper()
    params: dict[str, Any] = {}
    if body is None and fields and verb not in ("GET", "HEAD", "DELETE"):
        body = fields
    else:
        params = fields

    if dry_run:
        show_request(verb, url, params, headers, body)
        return

    if billable(url, verb) and not yes:
        cost = estimate(url, body)
        if sys.stdin.isatty() and sys.stderr.isatty():
            prompt = f"{verb} {urlsplit(url).path} bills" + (f": {cost}" if cost else "") + ". Send?"
            if not click.confirm(prompt, err=True):
                sys.exit(1)
        else:
            click.echo(
                f"Error: {verb} {urlsplit(url).path} is billable"
                + (f" ({cost})" if cost else "") + "; pass --yes to send it.",
                err=True,
            )
            sys.exit(1)

    try:
        response = Client().send(verb, url, retry_429=False, headers=headers or None,
                                 params=params or None, json=body)
    except (PangramError, requests.RequestException) as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    if include:
        click.echo(f"HTTP {response.status_code} {response.reason}")
        for name, value in response.headers.items():
            click.echo(f"{name}: {value}")
        click.echo("")
    data = parse_body(response)
    if isinstance(data, str):
        if data:
            click.echo(data)
    else:
        click.echo(json.dumps(data, indent=2))

    if response.status_code >= 400:
        hint = STATUS_HINTS.get(response.status_code, "error")
        click.echo(f"Error: HTTP {response.status_code} {hint}", err=True)
        sys.exit(1)
