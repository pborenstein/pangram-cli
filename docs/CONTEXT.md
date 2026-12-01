---
phase: 1
phase_name: Pangram 4 rewrite + bulk
updated: 2026-11-30
last_commit: 9355d72
last_entry: phase-1, entry 6
---

## Current Focus

CLI rewritten for Pangram 4 / SDK 1.2.0, with file arguments, `--model`, bulk, `-s`, and free `--usage` / `--balance` queries. Its main purpose is to be the detection engine for tlapoatl.

## Active Tasks

- [x] Pangram 4 rewrite, bulk, `-s` (6a4abcc)
- [x] `--usage` / `--balance` for tlapoatl (9355d72)
- [ ] Cut v0.3.0 (breaking: arguments, `x-pb-data` fields)
- [ ] Split bulk jobs over 1,000 billable blocks
- [ ] Consider stdin multi-input (JSON lines `id`/`text`) for tlapoatl bulk

## Blockers

None.

## Context

- Pricing: $0.05 per started 100 words, bulk $0.04; words = whitespace split (DEC-007)
- Live calls cost money: ask first. `pangram --usage` / `--balance` are free; compare `--usage --json` before and after to measure a call.
- `--json` shape, exit status, stdin, and the account flags are the contract with tlapoatl (CLAUDE.md "Output contract")
- December usage was $3.46 / 8 requests at 22:00 EST; 3 requests beyond tlapoatl's one call are unaccounted for
- tlapoatl is a live consumer now; its session sends feature requests via cross-session messages

## Next Session

Cut v0.3.0 with the releaserator. Then decide on bulk splitting and a stdin multi-input mode for tlapoatl.
