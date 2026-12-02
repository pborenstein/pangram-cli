---
phase: 2
phase_name: Direct API client + pangram api
updated: 2026-12-02
last_commit: b76c423
last_entry: phase-2, entry 10
---

## Current Focus

On branch `api-rewrite`: replacing `pangram-sdk` with our own HTTP client and adding `pangram api`, a `gh api`-style raw request command. Code is done and tested; output shapes are unchanged, with two breaking changes (reserved `api`, dry-run exit on split sets). Plan in `docs/IMPLEMENTATION.md` Phase 2.

## Active Tasks

- [x] Plan, DEC-011/012/013
- [x] 2b client, 2c `pangram api`, 2d port + drop SDK, 2e bulk splitting (b76c423)
- [x] README, CHANGELOG, CLAUDE.md
- [x] Idempotency-Key: honored on `/bulk`, ignored on `/task` (2026-12-02)
- [x] Live single + bulk on the new client: costs matched estimates
- [x] Note to tlapoatl sent (2026-12-02)
- [ ] Merge `api-rewrite`, cut v0.4.0

## Blockers

None.

## Context

- `pangram api` mirrors the real API: one request per invocation, body printed as sent, no `x-pb-data`, no polling, paging, or 429 retry, no special image/video handling (Philip, 2026-12-01)
- Billable endpoints in `pangram api` need `--yes` (DEC-013)
- SDK `predict()` returns the `GET /task/{id}` body unchanged, so output shapes survive the switch; existing test assertions must still pass
- `Idempotency-Key`: `/bulk` replays without billing; `/task` ignores it (verified 2026-12-02)
- Live calls cost money: ask first. `pangram -n`, `--usage`, `--balance` are free.

## Next Session

Merge `api-rewrite` into main and cut v0.4.0, after any reply from tlapoatl.
