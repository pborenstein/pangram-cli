---
phase: 2
phase_name: Direct API client + pangram api
updated: 2026-12-03
last_commit: 4d39975
last_entry: phase-2, entry 12
---

## Current Focus

v0.4.0 is released. Phase 2 is complete. Since then, observed how long results are kept: text tasks somewhere between 0.5 and 25.5 hours, bulk results 9 days.

## Active Tasks

- [x] v0.4.0 released (d152b50)
- [x] Retention observed: `/task/{id}` 404 by 25.5 h; bulk `expires_at` 9 days, and its results outlive `/task/{id}`
- [ ] Small fix: `wait_for_bulk` timeout message says 48 hours; server says 9 days
- [ ] Optional: multipart uploads (file, video) in `pangram api`, only if needed
- [ ] Optional: stdin multi-input (JSON lines `id`/`text`); tlapoatl has not asked

## Blockers

None.

## Context

- `pangram api` mirrors the real API: one request per invocation, body printed as sent; billable endpoints need `--yes` (DEC-012, DEC-013)
- Bulk `Idempotency-Key` is honored (tlapoatl depends on it); `/task` ignores it, so single-input retries bill again
- A single-input timeout's `task_id` is only useful for about a day; bulk results last 9 days
- Live calls cost money: ask first. `pangram -n`, `--usage`, `--balance`, and GETs are free.

## Next Session

No planned work. Start with the `wait_for_bulk` message fix, or tlapoatl requests.
