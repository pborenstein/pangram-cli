---
phase: 1
phase_name: Pangram 4 rewrite + bulk
updated: 2026-11-30
last_commit: 6a4abcc
last_entry: phase-1, entry 5
---

## Current Focus

CLI rewritten for Pangram 4 / SDK 1.2.0 with file arguments, `--model`, bulk for several inputs, and `-s` to strip frontmatter. Its main purpose is to be the detection engine for tlapoatl.

## Active Tasks

- [x] SDK 1.2.0, Pangram 4 rewrite, bulk, `-s` (commit 6a4abcc)
- [x] Pricing measured; CLAUDE.md with output contract
- [ ] Cut v0.3.0 (breaking: arguments, `x-pb-data` fields)
- [ ] Split bulk jobs over 1,000 billable blocks
- [ ] Consider stdin multi-input (JSON lines `id`/`text`) for tlapoatl bulk

## Blockers

None.

## Context

- Pricing: $0.05 per started 100 words, bulk $0.04; words = whitespace split (DEC-007). Pangram 3 was 10x cheaper per word and was retired 2026-09-30.
- Live calls cost money: ask first. Free: list_models, get_balance, get_usage, get_limits, rejected requests.
- `--json` shape, exit status, and stdin are the contract with tlapoatl (CLAUDE.md "Output contract")
- tlapoatl docs were updated this session but are uncommitted there; Philip will handle that repo
- `uv.lock` is gitignored

## Next Session

Cut v0.3.0 with the releaserator. Then decide on bulk splitting and a stdin multi-input mode for tlapoatl.
