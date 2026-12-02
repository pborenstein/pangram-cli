---
phase: 2
phase_name: Direct API client + pangram api
updated: 2026-12-01
last_commit: b76c423
last_entry: phase-2, entry 9
---

## Current Focus

On branch `api-rewrite`: replacing `pangram-sdk` with our own HTTP client and adding `pangram api`, a `gh api`-style raw request command. Code is done and tested; output shapes are unchanged, with two breaking changes (reserved `api`, dry-run exit on split sets). Plan in `docs/IMPLEMENTATION.md` Phase 2.

## Active Tasks

- [x] Plan, DEC-011/012/013
- [x] 2b client, 2c `pangram api`, 2d port + drop SDK, 2e bulk splitting (b76c423)
- [x] README, CHANGELOG, CLAUDE.md
- [ ] Idempotency-Key tests on `/bulk` and `/task` (billable, ask first)
- [ ] Live single + bulk check on the new client (billable, ask first)
- [ ] Note to tlapoatl: `api` reserved word; dry-run over 1,000 blocks now exits 0
- [ ] Merge `api-rewrite`, cut v0.4.0

## Blockers

None.

## Context

- `pangram api` mirrors the real API: one request per invocation, body printed as sent, no `x-pb-data`, no polling, paging, or 429 retry, no special image/video handling (Philip, 2026-12-01)
- Billable endpoints in `pangram api` need `--yes` (DEC-013)
- SDK `predict()` returns the `GET /task/{id}` body unchanged, so output shapes survive the switch; existing test assertions must still pass
- `Idempotency-Key` on `POST /bulk` is only in the SDK, not the API docs: unverified
- Live calls cost money: ask first. `pangram -n`, `--usage`, `--balance` are free.

## Next Session

Get approval for the billable checks (idempotency, live single + bulk), notify tlapoatl, then merge and release v0.4.0.
