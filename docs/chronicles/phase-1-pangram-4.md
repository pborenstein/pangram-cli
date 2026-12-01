# Phase 1: Pangram 4 rewrite + bulk

## Entry 5: Rewrite for Pangram 4, bulk, frontmatter stripping (2026-11-30)

**What**: Upgraded `pangram-sdk` 0.3.1 to 1.2.0 and rewrote the CLI for Pangram 4: file arguments, `--model`, bulk for several inputs, `-s` to strip frontmatter, and cost fields from measured billing. Added CLAUDE.md.

**Why**: Pangram 4 (2026-07-29) changed the model API and billing ($0.05 per 100 words instead of per 1,000). The old CLI never passed a model and its cost formula was 10x off. Its main consumer is tlapoatl, which needs a stable `--json` contract.

**How**:

- Read SDK GitHub releases (the docs site has no changelog). 1.0.0 added model selection; 1.2.0 added balance, usage, and limits.
- Measured pricing with `get_usage()`: predict $0.05 per block; bulk $0.04 per block (39 blocks = $1.56); billing counts words by whitespace split, not window `word_count`
- Probed models: `pangram-3` exists but gives 403 on this key; a bad name returns 422 with the full catalog
- Live bulk run on two vault notes with `-s`: Goodbye, World = Human, Practitioner Voice = AI
- Updated tlapoatl docs (uncommitted there) for the new pricing and contract
- Spent $1.76 on live calls

**Decisions**: DEC-004 through DEC-008

**Files**: `pangram_cli/cli.py`, `tests/test_cli.py`, `README.md`, `CHANGELOG.md`, `pyproject.toml`, `CLAUDE.md`

## Entry 6: --usage and --balance for tlapoatl (2026-11-30)

**What**: Added `--usage [--month YYYY-MM]` and `--balance` flags, free account queries, with plain and `--json` output.

**Why**: The tlapoatl session (at Philip's request) needed to confirm actual billed cost after its first live call, without importing the SDK.

**How**:

- Flags, not subcommands; usage error on FILES or both flags together
- `--json` prints the SDK response unchanged (decimal strings)
- Live check: usage went from $1.76 / 4 requests to $3.46 / 8 requests during tlapoatl's work. Its one 2,323-word call should be $1.20, so 3 more requests came from elsewhere; monthly totals can't attribute them.
- Output contract in CLAUDE.md extended (Philip approved)

**Decisions**: DEC-009

**Files**: `pangram_cli/cli.py`, `tests/test_cli.py`, `README.md`, `CHANGELOG.md`, `CLAUDE.md`, commit `9355d72`

## Entry 7: --dry-run and v0.3.0 (2026-11-30)

**What**: Added `-n` / `--dry-run`, which prints words, billable blocks, and estimated cost per input (plus a bulk total) without calling the API. Cut v0.3.0.

**Why**: With Pangram 4 pricing, knowing the cost before a run matters, and the estimate needs only the text.

**How**:

- Reuses `pb_data()` and the single/bulk rate choice; applies `-s`
- Live check on the two vault notes: $1.56 total, matching the measured bulk charge
- Usage rose to $5.51 / 10 requests from calls outside this session (likely tlapoatl)

**Decisions**: DEC-010

**Files**: `pangram_cli/cli.py`, `tests/test_cli.py`, `README.md`, `CHANGELOG.md`, `CLAUDE.md`

