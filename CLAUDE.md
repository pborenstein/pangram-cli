# pangram-cli Development Guide

Development guide for AI-assisted sessions on this project.

## Project Overview

CLI for the [Pangram Labs](https://pangram.com) AI-text detection API.
Classifies files or stdin as `Human`, `AI`, or `Mixed`; several files go
out as one bulk job.

It is meant to be usable by hand, but its main purpose is to serve as
the detection engine for
[tlapoatl](https://github.com/pborenstein/tlapoatl)
(`~/projects/nahuatl-PROJECTS/tlapoatl`), which tags Obsidian notes as
human- or AI-written. tlapoatl runs `pangram --json` as a subprocess and
depends only on its output (tlapoatl DEC-004); it never imports this
package.

### Key Principles

- CLI-first: plain output for humans, `--json` for scripts, exit status 1
  on any failed input
- `--json` output, exit status, and the stdin interface are the contract
  with tlapoatl; changing them is a breaking change
- Vault concerns (frontmatter triggers, caching, writing labels back)
  belong in tlapoatl, not here
- Calls the REST API directly (DEC-011); `pangram api` mirrors the API:
  one request per invocation, body printed as sent (DEC-012)
- Every live API call costs money; nothing runs one by accident

### Technology Stack

- **Language**: Python >=3.11
- **Package Manager**: uv
- **CLI**: click
- **API client**: `requests`, in `pangram_cli/client.py` (no SDK)
- **Testing**: pytest
- **Type Checking**: mypy
- **Linting**: ruff

## Commands

```bash
uv sync                      # install
uv run pangram [args]        # run the CLI
uv run pytest                # tests (no network)
uv run mypy pangram_cli      # type check
uv run ruff check pangram_cli tests
```

## Development Workflow

- Session start: `/handoff:session-pickup` (reads `docs/CONTEXT.md`)
- Session end: `/handoff:session-wrapup`
- "Plan like waterfall, implement in agile": plan in `IMPLEMENTATION.md`,
  build in small tested steps, update the plan when reality diverges

## Documentation System

| File | Purpose |
|------|---------|
| `docs/CONTEXT.md` | Current session state (hot state, 30-50 lines) |
| `docs/IMPLEMENTATION.md` | Phase plan and task tracking |
| `docs/DECISIONS.md` | Architectural decision registry |
| `docs/chronicles/phase-X-name.md` | Session-by-session history |
| `CHANGELOG.md` | Keep a Changelog format, entries link commits |

## Project Facts

Stable facts that sessions need. Current work state lives in
`docs/CONTEXT.md`, not here.

- **Live API calls cost money.** Confirm with Philip before any call
  that bills (`POST /task`, `POST /bulk`, image, video, file upload,
  plagiarism; in `pangram api` these need `--yes`, DEC-013). `/models`,
  `/balance`, `/usage`, `/limits`, and GETs on tasks and bulk jobs are
  free, and so are requests the API rejects (403/422; a bad model name
  re-verified free 2026-12-01).
- **Measuring cost**: `pangram --usage` before and after a call; totals
  update within seconds. The month is UTC, so after 19:00 EST it is
  already the next month.
- **Billing** (verified 2026-11-30 against `/usage` and
  pangram.com/pricing): Pangram 4 bills $0.05 per started 100-word block,
  minimum one block per input; the bulk API is 20% off ($0.04). Words
  are counted by whitespace split of the submitted text. Window
  `word_count` sums run higher and must not be used for cost.
- **Pangram 3** billed $0.05 per started 1,000 words (Max Spero's
  2026-07-29 launch post). It was deprecated 2026-09-30 and returns 403
  on this key.
- **Models**: always send `model` explicitly (the API defaults to
  `default` when it is omitted). Default here is `pangram-4`, which
  tracks the latest 4.x (4.1 as of 2026-11-30). This key is enabled for
  `default`, `pangram-4`, and `pangram-4.1`. As of 2026-12-01 the 422
  catalog also lists `pangram-4.1-d`, `pangram-4.1-nano`, and
  `pangram-3` (not enabled here). A bad name returns 422 with the full
  catalog, which is the cheapest way to see it.
- **Output contract** (what tlapoatl parses):
  - One input (stdin or one file) gives a single JSON object: the API
    response plus `x-pb-data`.
  - Two or more inputs give a JSON array; each element is that object
    plus an `id` (the file path), or `{"id", "error"}` if the input
    failed.
  - Exit status is 0 if every input succeeded and 1 if any input failed
    or the API call errored.
  - Errors go to stderr; stdout carries only results.
  - `--dry-run` (`-n`) makes no API call and needs no key. Its `--json`
    output has the same shapes with only `x-pb-data` (plus `id` for
    several inputs). Plain output adds a `total:` line for bulk, ending
    `(bulk in N requests)` when the set is split. Empty inputs, or one
    input over 1,000 blocks in a bulk set, exit 1.
  - Bulk sets over 1,000 billable blocks are split into several
    requests; the output shapes do not change.
  - `--usage [--month YYYY-MM]` and `--balance` are free account queries
    that read no input. With `--json` they print the API's usage body
    (`month`, `total_requests`, `total_cost_usd`) or balance body
    (`purchased_balance_usd`, `subscription_included_balance_usd`,
    `available_balance_usd`) unchanged. Amounts are decimal strings.
    Exit status and stderr behave as for classification; combining
    them with FILES or each other is a usage error (exit 2).
  - Any change to these shapes needs a CHANGELOG entry marked breaking
    and a note to tlapoatl.
- **`x-pb-data`** (DEC-003): fields this CLI computes go in this one
  key in `--json` output, never at the top level. Currently
  `words_total`, `billable_blocks`, and `estimated_cost_usd`.
- **Errors**: `client.py` raises `ApiError` (has `.status`, `.body`) for
  HTTP >= 400 and `PangramError` (its base) for failed tasks and a
  missing key; also `TimeoutError` and `requests.RequestException`.
  `cli.ERRORS` is that tuple.
- **`Idempotency-Key`** (not in the API reference; verified 2026-12-02
  against `/usage`): `POST /bulk` honors it, and a repeat with the same
  key returns the original `bulk_id` without billing. `POST /task`
  ignores it, so a repeat creates a new task and bills again.
- **Retention** (observed 2026-12-01 to 2026-12-03, not documented for
  text tasks): `GET /task/{id}` returned the result at 0.5 hours and 404
  at 25.5 hours. A bulk job reports `expires_at` 9 days after
  `created_at` (the bulk docs say 48 hours), and at 25.5 hours
  `/bulk/{id}/results` still held the full result for a task whose
  `/task/{id}` was already 404.
- **`notice`**: submit responses for `pangram-4` carry a `notice` object
  saying it is served by `pangram-4.1` (seen 2026-12-02). Task results
  report `version: "4.1"`.
- **`.env` loading**: `load_dotenv()` fails with an AssertionError in
  scripts piped through stdin (`python - <<EOF`). Use
  `load_dotenv(".env")` there.
- **Tests** never touch the network. CLI tests patch
  `pangram_cli.cli.Client`; client and `api` tests mock HTTP with
  `responses`.
  A test that needs `PANGRAM_API_KEY` unset must also patch
  `pangram_cli.cli.load_dotenv`. Under Click 8.2, `CliRunner` keeps
  stderr separate (`result.stderr`), and `mix_stderr` no longer exists.
- **Vendor docs**: https://docs.pangram.com (index at `/llms.txt`; API
  reference at `/api-reference/`). The docs site has no changelog; the
  SDK repo's GitHub releases (https://github.com/pangramlabs/pangram-sdk)
  are the nearest record of API changes.
- **Releases**: bump `pyproject.toml` and `pangram_cli/__version__`
  together, add a CHANGELOG entry, tag `vX.Y.Z`, and publish a GitHub
  release. `uv.lock` is gitignored.
- **Public repo**: https://github.com/pborenstein/pangram-cli. Anything
  committed is published. `.env` holds the API key and is gitignored.

### Doc Style

The [documentation principles gist](https://gist.github.com/pborenstein/80b6e1a9011b4a02ad13dfbc06874141)
governs all prose docs:

- Explain the mechanism; do not coin a label for it
- Answer the question asked -- a yes/no question gets yes/no
- Link to what you reference
- Vendor facts are verified-with-date, or listed as unverified
- Chronicles and DECISIONS.md are never rewritten

## What NOT to Do

- Don't make a billable API call without asking
- Don't estimate cost from window `word_count`
- Don't send a task or bulk request without `model`
- Don't put client-computed fields outside `x-pb-data`
- Don't add emojis to files
- Don't use pip or poetry (uv only)

## Code Style

- PEP 8, line length 100 (ruff)
- Type hints on all functions; mypy clean
- Docstrings for public functions
- Tests first for new behavior

## Git

Commit format: `type: short description`, then a body that explains
what changed and why. Types: feat, fix, docs, refactor, test, chore.
Reference `DEC-XXX` when a decision is involved.
