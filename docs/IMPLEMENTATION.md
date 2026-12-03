# pangram-cli Implementation

CLI tool for detecting AI-generated text using the Pangram Labs API.

## Phase Overview

| Phase | Name | Status |
|-------|------|--------|
| 0 | MVP | Complete |
| 1 | Pangram 4 rewrite + bulk | Complete |
| 2 | Direct API client + `pangram api` | Complete |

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

## Phase 1: Pangram 4 rewrite + bulk (Complete)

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
- [x] Cut v0.3.0 (breaking: argument and `x-pb-data` changes)
- Moved to Phase 2: bulk splitting over 1,000 blocks; stdin multi-input mode

### Notes

- SDK: `pangram-sdk` 1.2.0. Results are TypedDicts (plain dicts).
- Errors: mostly `ValueError`, plus `TimeoutError` and `requests.RequestException`
- Bulk: `submit_bulk(items, model, idempotency_key)`, `wait_for_bulk`, `get_bulk_results` (`items` with `result`, plus `failed_items`). Results kept 48 hours.
- Models on this key: `default`, `pangram-4`, `pangram-4.1`. Server also lists `pangram-3`, `pangram-4.1-d`, `pangram-nano-1.7b` (403 here).
- Pricing: $0.05 per started 100 words, bulk $0.04 (verified 2026-11-30). Pangram 3 was $0.05 per 1,000 words.

---

## Phase 2: Direct API client + `pangram api` (Complete)

**Goal**: Replace `pangram-sdk` with a small HTTP client of our own, add a `pangram api` command modeled on [`gh api`](https://cli.github.com/manual/gh_api), and keep every existing behavior in the tlapoatl contract unchanged.

**Why**: The SDK and the [REST API](https://docs.pangram.com/api-reference/) no longer match closely (compared 2026-12-01). The SDK hides the text `task_id` (`predict()` submits and polls in one call, so a retry bills again), reports nearly every failure as `ValueError`, and adds deprecation handling that the API does not need. "Thin wrapper over pangram-sdk" made sense when the two were close; it no longer does.

**Constraint**: What tlapoatl sees (`--json` shapes, exit status, stdin, `-n`, `--usage`, `--balance`) does not change. The existing test assertions must pass unchanged against the new client. The SDK's `predict()` returns the `GET /task/{id}` body unchanged and `get_bulk_results()` concatenates the `/results` pages (checked in SDK 1.2.0 source), so raw responses already have the shapes we emit.

### Design

**Command shape**

| Invocation | Meaning |
|---|---|
| `pangram [FILES]` | Classify, as now |
| `pangram api <path> [flags]` | Raw API request |
| `pangram ./api` | Classify a file named `api` |

`api` becomes a reserved first argument (amends DEC-009, which rejected subcommands because of this collision). Dispatch on `argv[1] == "api"` before Click parses, rather than turning `main` into a group, so the classification command's help and options stay as they are.

**`pangram api` flags** (borrowed from `gh api`)

| Flag | Behavior |
|---|---|
| `<path>` | The API path as documented (`/models`, `/task/ID`, `/bulk/ID/results?offset=100`); leading `/` optional. A full `https://` URL on a Pangram host is accepted as is. |
| `--host text\|image\|video\|file\|plagiarism` | Choose the host for a bare path. Default `text`. |
| `-X, --method` | Default GET, or POST when any field or `--input` is given |
| `-f key=value` | String field |
| `-F key=value` | Typed field: `true`/`false`/`null`/numbers, `@file` reads a file, `@-` reads stdin |
| `--input FILE\|-` | Raw JSON body |
| `-H 'Name: value'` | Extra header, such as `Idempotency-Key` |
| `-i, --include` | Print status line and response headers before the body, on stdout (as `gh api -i`) |
| `-n, --dry-run` | Print the method, URL, headers (key redacted), and body without sending |

The command stays as close to the real API as possible: one invocation is one HTTP request, and the response body is printed as the server sent it (pretty-printed JSON, no `x-pb-data`, no merged pages, no polling). Image and video endpoints get no special handling beyond `--host`. Errors go to stderr, exit 1 on HTTP status >= 400. No `--jq`; pipe to `jq`.

**Billing guard**: The billable endpoints (`POST /task`, `POST /bulk`, image and video task creation, file upload, plagiarism) refuse to run unless `--yes` is passed. On a TTY they show the `pb_data` estimate (text endpoints) and ask instead. GETs and the account endpoints never ask. This keeps "nothing runs one by accident" true for the raw command.

**Client module** (`pangram_cli/client.py`): `requests` session with the hosts, `x-api-key` header, timeouts, and 429 `Retry-After` (classification path only; `pangram api` sends exactly one request and reports the 429). Raises one `ApiError(status, body, url)`. It does not validate response shapes beyond what the classification path reads.

### Tasks

**2a. Verify before building** (free unless noted)

- [x] Record the response shapes the current CLI relies on (in `tests/test_client.py` and `tests/test_api.py` mocks)
- [x] Find out whether the server honors `Idempotency-Key` on `POST /bulk` (not in the API docs, only in the SDK). The cheapest test is a one-word, one-item bulk job sent twice with the same key, checking `/usage` between calls: $0.04 if honored, $0.08 if not. **Billable: ask first.** Result 2026-12-02: honored, replay not billed.
- [x] Find out whether `POST /task` accepts an `Idempotency-Key` (same test with `predict`, $0.05-0.10). **Billable: ask first.**

**2b. Client**

- [x] `client.py` with `ApiError`, hosts, auth, 429 handling; tests with `responses` (new dev dependency)
- [x] DEC-011: call the REST API directly instead of through `pangram-sdk`; update CLAUDE.md principles and the SDK-error facts

**2c. `pangram api`**

- [x] Dispatch on `argv[1] == "api"` (a `click.Command` subclass overriding `main`); DEC-012 (reserved `api` word, amends DEC-009)
- [x] Path/host resolution, `-X`, `-f`, `-F`, `--input`, `-H`, `-i`
- [x] Billing guard with `--yes`; DEC-013
- [x] `--dry-run`
- [x] Free live check (2026-12-01): `/models`, `/limits`, `/usage`, `--usage`, `--balance`, a 404 task, and a 422 bad-model `POST /task` (not billed)

**2d. Port classification**

- [x] CLI tests patch `pangram_cli.cli.Client` (same method names as before), every assertion kept; client tests mock HTTP
- [x] Single input: `POST /task` + poll; on timeout, print the `task_id` to stderr so `pangram api task/ID` can fetch the result without paying again
- [x] Bulk: `POST /bulk` with the existing idempotency key, poll, page through results
- [x] `--usage`, `--balance`, `list_models` over the client
- [x] Specific error messages from status: 401 bad key, 402 out of credit, 403 model not enabled, 413 too large, 422 bad request
- [x] Remove `pangram-sdk` from dependencies

**2e. Use what the API allows**

- [x] Split bulk jobs over 1,000 billable blocks into several requests, merge results in input order. Output shapes unchanged; `--dry-run` on such a set now exits 0 (CHANGELOG marks it breaking). A later request's failure keeps paid results.
- [ ] Stdin multi-input (JSON lines `id`/`text`) behind a flag, if tlapoatl wants it

**2f. Release**

- [x] README: `pangram api` section with examples
- [x] CHANGELOG: `api` reserved word, bulk splitting exit status
- [x] Note to tlapoatl about both breaking changes (2026-12-02)
- [ ] Multipart uploads (file, video) are unsupported in `pangram api`; add only if needed
- [ ] `client.wait_for_bulk` timeout message says results are kept 48 hours; the server reports `expires_at` 9 days out. Use `expires_at` or drop the number.
- [x] One live check of single and bulk against the new client. **Billable: ask first.**
- [x] Merge `api-rewrite` (fast-forward) and cut v0.4.0 (2026-12-02)

### Settled (2026-12-01)

- No special handling for image and video; they are reached with `--host` like any other path.
- No `x-pb-data` in `pangram api` output.
- No `--wait` or `--paginate`: polling and paging are done by repeating requests, as with the real API.
