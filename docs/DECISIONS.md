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

**Status**: Active; amended by DEC-012 (2026-12-01)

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

---

### DEC-011: Call the REST API directly, not through pangram-sdk (2026-12-01)

**Status**: Active

**Context**: The CLI was a thin wrapper over `pangram-sdk` because the SDK once mapped closely onto the API. By SDK 1.2.0 it no longer does: `predict()` submits and polls in one call and keeps the text `task_id` private (a retry bills again), nearly every failure is a `ValueError` (the missing-key check reads the environment for this reason), and model selection carries deprecation handling the API does not need. The SDK's `predict()` and `get_bulk_results()` return the API's JSON unchanged, so dropping the SDK does not change output shapes.

**Decision**: Replace the SDK with `pangram_cli/client.py`, a `requests`-based client that raises one `ApiError(status, body, url)`. Classification keeps its `--json` shapes, exit status, and stdin behavior.

**Alternatives considered**: Keep the SDK and call its private `_submit_prediction_task` / `_poll_prediction_task` (fragile across releases); keep the SDK for classification and use raw HTTP only for `pangram api` (two clients to maintain).

**Consequences**: Supersedes the "thin wrapper over pangram-sdk" principle in CLAUDE.md. We track API changes ourselves, including 429 handling and polling. Tests mock HTTP instead of patching `Pangram`.

---

### DEC-012: `api` is a reserved first argument (2026-12-01)

**Status**: Active

**Context**: A `gh api`-style raw command needs a name. DEC-009 rejected subcommands because a word like `usage` collides with a file argument of that name.

**Decision**: `pangram api ...` is dispatched on `argv[1] == "api"` before Click parses, so the classification command's options and help stay as they are. A file named `api` is classified with `pangram ./api`. `--usage` and `--balance` stay flags.

**Alternatives considered**: A Click group with a default command (changes help and parsing of the existing command); a separate `pangram-api` executable (a second entry point to install and document).

**Consequences**: Small breaking change for a bare file named `api`; CHANGELOG entry and note to tlapoatl. `pangram api` mirrors the real API: one invocation is one request, the body is printed as sent, with no `x-pb-data`, polling, paging, or 429 retry. Image and video get no special handling beyond `--host`.

---

### DEC-013: Billable `pangram api` requests need `--yes` (2026-12-01)

**Status**: Active

**Context**: Every live inference call costs money, and the project rule is that nothing runs one by accident. A raw request command makes an accidental `POST /task` one typo away.

**Decision**: Requests to billable endpoints (`POST /task`, `POST /bulk`, image and video task creation, file upload, plagiarism) refuse to send without `--yes`. On a TTY they show the estimate for text endpoints and ask instead. GETs and account endpoints never ask. The guard changes neither the request nor the response.

**Alternatives considered**: No guard, as in `gh api` (conflicts with the cost rule); an environment variable to disable it (easy to leave set).

**Consequences**: Scripts that create tasks through `pangram api` must pass `--yes`. Classification (`pangram FILES`) is unchanged and has no prompt.
