# Phase 2: Direct API client + `pangram api`

## Entry 8: Plan to drop the SDK and add `pangram api` (2026-12-01)

**What**: Compared the [Pangram API reference](https://docs.pangram.com/api-reference/) with `pangram-sdk` 1.2.0 source and planned Phase 2 on branch `api-rewrite`: our own HTTP client, a `gh api`-style raw command, and the classification path ported onto the client with the tlapoatl contract unchanged.

**Why**: The SDK no longer matches the API closely. It hides the text `task_id`, reports failures as `ValueError`, and offers no way to use the API's status codes (413 for bulk splitting, 402 for credit).

**How**:

- API facts (fetched 2026-12-01): no endpoint lists past tasks or jobs; bulk results kept 48 h, video 24 h; `Idempotency-Key` is not in the API docs, only in the SDK (`submit_bulk` sends one on every call)
- SDK `predict()` returns the `GET /task/{id}` body unchanged, so output shapes survive the switch
- Philip settled: no special image/video handling, no `x-pb-data` in `api` output, `api` stays as close to the real API as possible (dropped `--wait` and `--paginate`)

**Decisions**: DEC-011, DEC-012, DEC-013

**Files**: `docs/IMPLEMENTATION.md`, `docs/DECISIONS.md`

## Entry 9: Client, `pangram api`, bulk splitting (2026-12-01)

**What**: Built Phase 2 2b-2e: `pangram_cli/client.py` replaces `pangram-sdk`, `pangram api` sends raw requests, and bulk sets over 1,000 blocks are split.

**Why**: Carry out DEC-011/012/013 on branch `api-rewrite`.

**How**:

- `Client` keeps the SDK's method names (`predict`, `submit_bulk`, `wait_for_bulk`, `get_bulk_results`, `get_usage`, `get_balance`), so the CLI tests changed only their patch target and two `side_effect` exception types
- `api` dispatch: `click.Command` subclass overriding `main`, so `CliRunner` tests and the console script both work
- Fields default the method to POST, as in `gh api`; `-i` prints headers on stdout, as in `gh api`
- Free live check: account reads, 404 task, 422 bad model; usage stayed at 24 requests / $13.04
- The 422 catalog now lists `pangram-4.1-nano`; `pangram-nano-1.7b` is gone
- `--dry-run` on a set over 1,000 blocks now exits 0 (marked breaking in CHANGELOG)

**Decisions**: DEC-011, DEC-012, DEC-013

**Files**: `pangram_cli/{client,api,pricing,cli}.py`, `tests/test_{client,api,cli}.py`, commit `b76c423`

## Entry 10: Live checks on the new client (2026-12-02)

**What**: Ran the billable checks Philip approved and sent tlapoatl a note about the two breaking changes.

**Why**: The bulk retry protection depended on an `Idempotency-Key` behavior that only the SDK documented.

**How**:

- `POST /bulk` twice with one key: same `bulk_id`, billed once ($0.04)
- `POST /task` twice with one key: two task ids, billed twice ($0.10)
- `pangram a.txt`: $0.05; `pangram a.txt b.txt`: $0.08; both matched `-n`. Running the same bulk set a second time was replayed without a charge, so the CLI's own key works.
- Total spent: $0.27 (usage $13.04 to $13.31, 24 to 30 requests)
- Submit responses for `pangram-4` now carry a `notice` that it is served by `pangram-4.1`

**Decisions**: none

**Files**: `CLAUDE.md`, `docs/IMPLEMENTATION.md`

## Entry 11: v0.4.0 (2026-12-02)

**What**: Fast-forward merged `api-rewrite` into main and released v0.4.0.

**Why**: tlapoatl confirmed it is unaffected. It calls `pangram --json` with absolute paths or stdin, keeps batches under 1,000 blocks itself, never uses `-n`, and relies on the bulk idempotency key by writing bulk files at fixed paths.

**How**: Version bump in `pyproject.toml` and `__init__.py`, CHANGELOG `[0.4.0]`, tag `v0.4.0`, GitHub release.

**Decisions**: none

**Files**: commit `d152b50`

## Entry 12: Result retention (2026-12-03)

**What**: Measured how long the API keeps results, using the task and bulk ids from Entry 10. All checks were free GETs.

**Why**: Philip noticed `GET /task/{id}` returns a finished result again, and the API reference gives no retention for text tasks.

**How**:

- `/task/{id}` for both text tasks: result at 0.5 hours, `Task not found` (404) at 25.5 hours
- `/bulk/{id}`: `expires_at` is 777,600 s (9 days) after `created_at`; the bulk docs say 48 hours
- `/bulk/{id}/results` at 25.5 hours still held the full result for `b9cf980f-...`, whose `/task/` lookup was already 404
- Earlier sessions have no task ids to test with: the SDK never exposed them

**Decisions**: none

**Files**: `CLAUDE.md`
