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
- Thin wrapper over `pangram-sdk`; no logic the SDK already provides
- Every live API call costs money; nothing runs one by accident

### Technology Stack

- **Language**: Python >=3.11
- **Package Manager**: uv
- **CLI**: click
- **API client**: `pangram-sdk` >=1.2.0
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
  that bills (`predict`, `submit_bulk`). `list_models`, `get_balance`,
  `get_usage`, and `get_limits` are free, and so are requests the API
  rejects (403/422).
- **Measuring cost**: `get_usage()` before and after a call; totals
  update within seconds. The month is UTC, so after 19:00 EST it is
  already the next month.
- **Billing** (verified 2026-11-30 against `get_usage()` and
  pangram.com/pricing): Pangram 4 bills $0.05 per started 100-word block,
  minimum one block per input; the bulk API is 20% off ($0.04). Words
  are counted by whitespace split of the submitted text. Window
  `word_count` sums run higher and must not be used for cost.
- **Pangram 3** billed $0.05 per started 1,000 words (Max Spero's
  2026-07-29 launch post). It was deprecated 2026-09-30 and returns 403
  on this key.
- **Models**: always pass `model=` explicitly; omitting it triggers a
  DeprecationWarning. Default is `pangram-4`, which tracks the latest 4.x
  (4.1 as of 2026-11-30). This key is enabled for `default`, `pangram-4`,
  and `pangram-4.1`. The server also knows `pangram-3`, `pangram-4.1-d`,
  and `pangram-nano-1.7b` (403 here). A bad name returns 422 with the
  full catalog, which is the cheapest way to see it.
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
    several inputs). Plain output adds a `total:` line for bulk. Empty
    inputs or a bulk job over 1,000 blocks exit 1.
  - `--usage [--month YYYY-MM]` and `--balance` are free account queries
    that read no input. With `--json` they print the SDK's AccountUsage
    (`month`, `total_requests`, `total_cost_usd`) or AccountBalance
    (`purchased_balance_usd`, `subscription_included_balance_usd`,
    `available_balance_usd`) unchanged. Amounts are decimal strings.
    Exit status and stderr behave as for classification; combining
    them with FILES or each other is a usage error (exit 2).
  - Any change to these shapes needs a CHANGELOG entry marked breaking
    and a note to tlapoatl.
- **`x-pb-data`** (DEC-003): fields this CLI computes go in this one
  key in `--json` output, never at the top level. Currently
  `words_total`, `billable_blocks`, and `estimated_cost_usd`.
- **SDK errors** are mostly `ValueError` (API errors, bad args), plus
  `TimeoutError` and `requests.RequestException`. The missing-key check
  reads `PANGRAM_API_KEY` directly, because a caught `ValueError` can't
  be told apart from an API error.
- **`.env` loading**: `load_dotenv()` fails with an AssertionError in
  scripts piped through stdin (`python - <<EOF`). Use
  `load_dotenv(".env")` there.
- **Tests** patch `pangram_cli.cli.Pangram` and never touch the network.
  A test that needs `PANGRAM_API_KEY` unset must also patch
  `pangram_cli.cli.load_dotenv`. Under Click 8.2, `CliRunner` keeps
  stderr separate (`result.stderr`), and `mix_stderr` no longer exists.
- **Vendor docs**: https://docs.pangram.com (index at `/llms.txt`), SDK
  source at https://github.com/pangramlabs/pangram-sdk. The docs site
  has no changelog; use the repo's GitHub releases.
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
- Don't call `predict` or `submit_bulk` without `model=`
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
