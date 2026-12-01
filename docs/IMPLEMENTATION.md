# pangram-cli Implementation

CLI tool for detecting AI-generated text using the Pangram Labs API.

## Phase Overview

| Phase | Name | Status |
|-------|------|--------|
| 0 | MVP | Complete |
| 1 | Pangram 4 rewrite + bulk | In progress |

## Phase 0: MVP (Complete)

**Goal**: Minimal working CLI — `pangram "text"` or `echo "text" | pangram` returns a classification.

### Tasks

- [x] Project scaffolding (pyproject.toml, package structure, .gitignore)
- [x] `cli.py` with click, stdin support, dotenv loading
- [x] `uv sync` — install deps and verify
- [x] End-to-end test with real API key
- [x] Fix response parsing: SDK returns dict, use `result["prediction_short"]`
- [x] Clean error for missing API key (no traceback)
- [x] Empty input shows help text
- [x] TDD test suite: 3 tests passing
- [x] Initial commits
- [x] `--json` flag: full API response as indented JSON
- [x] `x-pb-data` pocket: `words_total`, `credit_cost` (ceil / 1000)
- [x] MIT license + README with pangram.com links
- [x] v0.1.0 released to GitHub
- [x] v0.2.0 release
- [x] Strip frontmatter before classify (done in Phase 1 as `-s`)

### Notes

- SDK: `pangram-sdk==0.3.1`
- Auth: `PANGRAM_API_KEY` env var, loaded from `.env` via python-dotenv
- Response is a dict with `prediction_short` (Human/AI/AI-Assisted/Mixed) and `windows[]` for segments
- `x-pb-data` is our extension namespace — safe to add fields there without conflicting with API

---

## Phase 1: Pangram 4 rewrite + bulk (In progress)

**Goal**: Rewrite for Pangram 4 / `pangram-sdk` 1.2.0, add multi-file bulk support, and settle the `--json` contract that tlapoatl depends on.

### Tasks

- [x] Upgrade `pangram-sdk` 0.3.1 to 1.2.0, require `>=1.2.0`
- [x] Arguments are files, stdin for text (DEC-004)
- [x] `--model`, default `pangram-4` (DEC-005)
- [x] One input uses predict, several use bulk, with idempotency key (DEC-006)
- [x] Partial bulk failure: results on stdout, errors on stderr, exit 1
- [x] `x-pb-data` cost fields from measured billing (DEC-007)
- [x] `-s` / `--strip-frontmatter` (DEC-008)
- [x] Live test: single predict and a two-file bulk job
- [x] README and CHANGELOG (Unreleased)
- [x] CLAUDE.md with project facts and output contract
- [x] `--usage` / `--balance` free account queries for tlapoatl (DEC-009)
- [x] `-n` / `--dry-run` cost estimate without an API call (DEC-010)
- [ ] Cut v0.3.0 (breaking: argument and `x-pb-data` changes)
- [ ] Split bulk jobs over 1,000 billable blocks (API returns 413)
- [ ] Consider a stdin multi-input mode (JSON lines with `id` and `text`) so tlapoatl can use bulk without temp files or `-s`

### Notes

- SDK: `pangram-sdk` 1.2.0. Results are TypedDicts (plain dicts).
- Errors: mostly `ValueError`, plus `TimeoutError` and `requests.RequestException`
- Bulk: `submit_bulk(items, model, idempotency_key)`, `wait_for_bulk`, `get_bulk_results` (`items` with `result`, plus `failed_items`). Results kept 48 hours.
- Models on this key: `default`, `pangram-4`, `pangram-4.1`. Server also lists `pangram-3`, `pangram-4.1-d`, `pangram-nano-1.7b` (403 here).
- Pricing: $0.05 per started 100 words, bulk $0.04 (verified 2026-11-30). Pangram 3 was $0.05 per 1,000 words.
