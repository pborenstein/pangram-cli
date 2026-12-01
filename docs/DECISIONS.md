# Decisions

Architectural decisions for pangram-cli. Search with `grep -i "keyword" docs/DECISIONS.md`.

## Active Decisions

### DEC-001: stdin as default input (2026-06-17)

**Status**: Superseded by DEC-004 (2026-11-30)

**Context**: CLI should support both `pangram "text"` and piped input.

**Decision**: Use `click.argument("text", default="-")` — `-` means read from stdin, matching Unix conventions.

**Alternatives considered**: Separate `--text` flag; require explicit `-` for stdin.

**Consequences**: `pangram` with no args reads stdin; `pangram "text"` passes inline. Natural and composable.

---

### DEC-002: python-dotenv for API key (2026-06-17)

**Status**: Active

**Context**: API key must not be committed; needs to be available at runtime.

**Decision**: Load `.env` via `python-dotenv` at startup; `.env` is gitignored.

**Alternatives considered**: Require env var to be set externally (no dotenv); use a config file.

**Consequences**: Simple local dev (`echo "PANGRAM_API_KEY=..." > .env`); production deploys set the env var directly.

---

### DEC-003: x-pb-data as extension namespace in JSON output (2026-06-17)

**Status**: Active (fields changed by DEC-007)

**Context**: Wanted to add client-computed fields (word count, credit cost) to `--json` output without mixing them into the API response fields.

**Decision**: Add a single `x-pb-data` dict to the response. `x-` prefix signals "not from the API." All client-added fields go inside this dict.

**Alternatives considered**: Top-level fields (`words_total`, `credit_cost` directly); separate `--stats` flag; stderr output.

**Consequences**: Clean separation between API data and client metadata. Easy to extend without risk of future API field name collisions.

---

### DEC-004: Arguments are files; text comes from stdin (2026-11-30)

**Status**: Active

**Context**: Multi-file support needs positional arguments to be paths. The old CLI treated its argument as text, and nobody depended on that.

**Decision**: `pangram [FILES]...`. With no files, or `-`, read stdin. Repeated paths are classified once. Globs are left to the shell.

**Alternatives considered**: `--text` flag for inline strings; auto-detect (an argument is a file if it exists, otherwise text).

**Consequences**: Breaking change from 0.2.0. No ambiguity between a filename and a short text. tlapoatl pipes note bodies on stdin, which still works.

---

### DEC-005: Default model `pangram-4`, always passed explicitly (2026-11-30)

**Status**: Active

**Context**: SDK 1.0.0 added a `model` argument; omitting it gives a DeprecationWarning. The old CLI never passed one, so it stayed on Pangram 3 until that was retired on 2026-09-30, and then moved to the new pricing.

**Decision**: `--model` defaults to `pangram-4`, which moves to newer 4.x versions without changing name (4.1 as of 2026-11-30). The response's `version` field shows which model ran.

**Alternatives considered**: Pin `pangram-4.1` (comparable over time, misses upgrades); `default` (Pangram can switch series without notice).

**Consequences**: Results may come from different 4.x versions over time; callers that care record `version`.

---

### DEC-006: One input uses predict, several use bulk (2026-11-30)

**Status**: Active

**Context**: `predict()` is faster for one text. The bulk API is 20% cheaper and needs a single wait for many items.

**Decision**: One input calls `predict()`. Two or more go through `submit_bulk(items=...)` with the file path as item `id`, then `wait_for_bulk` and `get_bulk_results`. The idempotency key is a SHA-256 of the model and items, so a retried job is replayed instead of billed again.

**Alternatives considered**: Always bulk (one code path, slower for one file).

**Consequences**: Plain and `--json` output differ by input count: one input gives a bare label or object, several give `path: label` lines or an array with `id`. Bulk requests over 1,000 billable blocks are rejected by the API (413), and the CLI does not split them.

---

### DEC-007: Cost fields measured from billing, not windows (2026-11-30)

**Status**: Active

**Context**: The 0.2.0 `credit_cost` used Pangram 3's 1,000-word unit and summed window `word_count`. Measured against `get_usage()` on 2026-11-30: a 50-word call cost $0.05 and a 250-word call $0.15 (predict); a two-file bulk job of 2,428 + 1,363 words cost $1.56. Window `word_count` sums ran higher than billing (2,567 against 2,428).

**Decision**: `x-pb-data` holds `words_total` (whitespace split of the submitted text), `billable_blocks` (started 100-word blocks, minimum 1), and `estimated_cost_usd` (blocks x $0.05, or x $0.04 in a bulk job).

**Alternatives considered**: Report only `words_total`; report blocks without USD.

**Consequences**: Estimates matched the measured charges exactly. The rates are constants in `cli.py` and need updating if Pangram changes pricing.

---

### DEC-008: Frontmatter stripping is opt-in (2026-11-30)

**Status**: Active

**Context**: Vault notes carry YAML frontmatter, which is billed and classified along with the body.

**Decision**: `-s` / `--strip-frontmatter` removes a leading block opened by a `---` line and closed by `---` or `...`. Off by default. An unterminated block is kept, and a file with only frontmatter is reported as empty input.

**Alternatives considered**: Strip by default (wrong for non-Markdown input that starts with `---`).

**Consequences**: Callers that hash the body themselves (tlapoatl, its DEC-005) should strip before piping rather than rely on `-s`, so hashed and classified text match.

---

### DEC-009: Account queries are flags, not subcommands (2026-11-30)

**Status**: Active

**Context**: tlapoatl needs to confirm actual billed cost by comparing `get_usage()` before and after a call. It treats pangram-cli as a black box and must not import the SDK, so the query belongs here.

**Decision**: `--usage [--month YYYY-MM]` and `--balance` flags. They read no input, refuse FILES and each other (usage error, exit 2), and with `--json` print the SDK's AccountUsage / AccountBalance unchanged. API errors exit 1 with stderr, as for classification.

**Alternatives considered**: Subcommands (`pangram usage`): would collide with a positional file named `usage` and change the argument interface that is part of the contract. A group with a default command: more structure than two queries need.

**Consequences**: Additive change to the output contract (CLAUDE.md). Amounts stay decimal strings, so callers parse them with Decimal.

---

### DEC-010: Dry run uses the same estimate as a real run (2026-11-30)

**Status**: Active

**Context**: Cost is 10x what it was under Pangram 3, and the only estimate was `x-pb-data`, which arrives after the call is billed. `pb_data()` already works from the text alone.

**Decision**: `-n` / `--dry-run` runs the normal input path (read, `-s`, drop empties, choose single or bulk rate) and prints `pb_data()` for each input without creating a client or needing a key. `--json` reuses the classification shapes with only `x-pb-data`. Conditions a real run would fail on (empty input, bulk over 1,000 blocks) exit 1.

**Alternatives considered**: A separate `--estimate` that ignores `-s` (would not match what a real run sends); estimating from the API's window counts (not available without a call, and higher than billing).

**Consequences**: The dry-run estimate matched the measured $1.56 bulk charge exactly. tlapoatl can use `pangram -n --json` for its own dry-run mode.

