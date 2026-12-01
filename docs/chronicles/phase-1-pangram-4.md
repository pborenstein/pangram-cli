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
