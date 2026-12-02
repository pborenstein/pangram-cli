---
phase: 2
phase_name: Direct API client + pangram api
updated: 2026-12-01
last_commit: b816e3d
last_entry: phase-2, entry 8
---

## Current Focus

On branch `api-rewrite`: replacing `pangram-sdk` with our own HTTP client and adding `pangram api`, a `gh api`-style raw request command. The tlapoatl contract does not change. Plan in `docs/IMPLEMENTATION.md` Phase 2.

## Active Tasks

- [x] Compare API reference with SDK 1.2.0; write Phase 2 plan
- [x] DEC-011 (direct API), DEC-012 (`api` reserved word), DEC-013 (`--yes` billing guard)
- [ ] 2a: record response fixtures; idempotency tests are billable (ask first)
- [ ] 2b: `pangram_cli/client.py` with `ApiError`
- [ ] 2c: `pangram api` command
- [ ] 2d: port classification, drop `pangram-sdk`
- [ ] 2e: bulk splitting over 1,000 blocks
- [ ] 2f: docs and v0.4.0

## Blockers

None.

## Context

- `pangram api` mirrors the real API: one request per invocation, body printed as sent, no `x-pb-data`, no polling, paging, or 429 retry, no special image/video handling (Philip, 2026-12-01)
- Billable endpoints in `pangram api` need `--yes` (DEC-013)
- SDK `predict()` returns the `GET /task/{id}` body unchanged, so output shapes survive the switch; existing test assertions must still pass
- `Idempotency-Key` on `POST /bulk` is only in the SDK, not the API docs: unverified
- Live calls cost money: ask first. `pangram -n`, `--usage`, `--balance` are free.

## Next Session

Continue Phase 2 at the first unchecked task: 2b client, then 2c `pangram api`.
