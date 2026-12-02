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
