---
phase: 1
phase_name: Pangram 4 rewrite + bulk
updated: 2026-11-30
last_commit: 82d7ef8
last_entry: phase-1, entry 7
---

## Current Focus

v0.3.0 is cut: CLI rewritten for Pangram 4 / SDK 1.2.0, with file arguments, `--model`, bulk, `-s`, `--dry-run`, and free `--usage` / `--balance`. Its main purpose is to be the detection engine for tlapoatl.

## Active Tasks

- [x] Pangram 4 rewrite, bulk, `-s` (6a4abcc)
- [x] `--usage` / `--balance` for tlapoatl (9355d72)
- [x] `--dry-run` (82d7ef8)
- [x] Cut v0.3.0
- [ ] Split bulk jobs over 1,000 billable blocks
- [ ] Consider stdin multi-input (JSON lines `id`/`text`) for tlapoatl bulk

## Blockers

None.

## Context

- Pricing: $0.05 per started 100 words, bulk $0.04; words = whitespace split (DEC-007)
- Live calls cost money: ask first. `pangram -n` estimates for free; `pangram --usage` / `--balance` are free.
- `--json` shape, exit status, stdin, dry-run, and account flags are the contract with tlapoatl (CLAUDE.md "Output contract")
- tlapoatl is a live consumer; its session sends feature requests via cross-session messages
- `uv.lock` is gitignored; the installed `pangram` is a uv tool that tracks this checkout

## Next Session

Decide on bulk splitting and a stdin multi-input mode, driven by what tlapoatl needs.
