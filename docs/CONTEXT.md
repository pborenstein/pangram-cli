---
phase: 2
phase_name: Direct API client + pangram api
updated: 2026-12-02
last_commit: d152b50
last_entry: phase-2, entry 11
---

## Current Focus

v0.4.0 is released from main: the CLI calls the REST API directly (no `pangram-sdk`), `pangram api` sends raw requests, and bulk sets over 1,000 blocks are split. Phase 2 is complete.

## Active Tasks

- [x] Client, `pangram api`, SDK removal, bulk splitting (b76c423)
- [x] Idempotency verified: `/bulk` honors the key, `/task` ignores it
- [x] tlapoatl confirmed it is unaffected
- [x] Merge and cut v0.4.0
- [ ] Optional: multipart uploads (file, video) in `pangram api`, only if needed
- [ ] Optional: stdin multi-input (JSON lines `id`/`text`); tlapoatl uses temp files and has not asked

## Blockers

None.

## Context

- `pangram api` mirrors the real API: one request per invocation, body printed as sent; billable endpoints need `--yes` (DEC-012, DEC-013)
- tlapoatl relies on the bulk idempotency key: it writes bulk files at fixed paths so a retry replays the job
- Single-input retries bill again; a timeout prints the `task_id` for a free `pangram api /task/ID`
- Live calls cost money: ask first. `pangram -n`, `--usage`, `--balance`, and GETs are free.

## Next Session

No planned work. Start from tlapoatl requests or the optional tasks above.
