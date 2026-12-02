# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.0] - 2026-12-02

### Changed

- **BREAKING**: `api` is a reserved first argument. A file named `api` is classified with `pangram ./api`. ([b76c423](https://github.com/pborenstein/pangram-cli/commit/b76c423))
- Calls the Pangram REST API directly; `pangram-sdk` is no longer a dependency. Output, exit status, and stdin behavior are unchanged. Errors now name the HTTP status. ([b76c423](https://github.com/pborenstein/pangram-cli/commit/b76c423))
- **BREAKING** (exit status): Bulk sets over 1,000 billable blocks are split into several requests instead of failing, so `--dry-run` on such a set now exits 0 and shows `(bulk in N requests)`. A single input over 1,000 blocks in a bulk set is reported as an error. ([b76c423](https://github.com/pborenstein/pangram-cli/commit/b76c423))
- A single-input timeout names the `task_id` so the result can be fetched without paying again. ([b76c423](https://github.com/pborenstein/pangram-cli/commit/b76c423))

### Added

- `pangram api`: send one raw request to the Pangram API, modeled on `gh api`. Billable endpoints need `--yes`. ([b76c423](https://github.com/pborenstein/pangram-cli/commit/b76c423))

## [0.3.0] - 2026-11-30

### Changed

- **BREAKING**: Positional arguments are now file paths; text comes from stdin (`-` or no arguments). Text can no longer be passed as an argument. ([6a4abcc](https://github.com/pborenstein/pangram-cli/commit/6a4abcc))
- **BREAKING**: `--json` `x-pb-data` replaces `credit_cost` with `billable_blocks` and `estimated_cost_usd`; `words_total` is now a whitespace word count of the submitted text, matching how Pangram bills ([6a4abcc](https://github.com/pborenstein/pangram-cli/commit/6a4abcc))
- Rewritten for Pangram 4 and `pangram-sdk` 1.2.0 (now required) ([6a4abcc](https://github.com/pborenstein/pangram-cli/commit/6a4abcc))
- Errors go to stderr; exit status is 1 if any input fails ([6a4abcc](https://github.com/pborenstein/pangram-cli/commit/6a4abcc))

### Added

- `--model` (default `pangram-4`); the model is always passed explicitly ([6a4abcc](https://github.com/pborenstein/pangram-cli/commit/6a4abcc))
- Multiple files are submitted as one bulk job (20% cheaper), with an idempotency key so retries are not billed twice. `--json` gives an array with `id` per file. ([6a4abcc](https://github.com/pborenstein/pangram-cli/commit/6a4abcc))
- `-s` / `--strip-frontmatter` removes a leading YAML frontmatter block ([6a4abcc](https://github.com/pborenstein/pangram-cli/commit/6a4abcc))
- `--usage [--month YYYY-MM]` and `--balance`: free account queries; with `--json` they print the SDK response unchanged ([9355d72](https://github.com/pborenstein/pangram-cli/commit/9355d72))
- `-n` / `--dry-run`: words, billable blocks, and estimated cost per input (and a bulk total) without calling the API or needing a key ([82d7ef8](https://github.com/pborenstein/pangram-cli/commit/82d7ef8))
- `CLAUDE.md` with project facts and the output contract for [tlapoatl](https://github.com/pborenstein/tlapoatl) ([3ab796a](https://github.com/pborenstein/pangram-cli/commit/3ab796a))

## [0.2.0] - 2026-06-17

### Added

- `x-pb-data` field in `--json` output with `words_total` and `credit_cost` (ceiling division by 1000 per Pangram pricing) ([5840126](https://github.com/pborenstein/pangram-cli/commit/5840126))
- MIT license ([2c3b821](https://github.com/pborenstein/pangram-cli/commit/2c3b821))
- README links to pangram.com ([2c3b821](https://github.com/pborenstein/pangram-cli/commit/2c3b821))

## [0.1.0] - 2026-06-17

### Added

- `pangram "text"` and `echo "text" | pangram` — classify text as Human, AI, or AI-Assisted ([bf34e07](https://github.com/pborenstein/pangram-cli/commit/bf34e07))
- `--json` flag outputs full Pangram API response including per-segment scores and confidence ([bf34e07](https://github.com/pborenstein/pangram-cli/commit/bf34e07))
- Clean error message when `PANGRAM_API_KEY` is missing (no traceback) ([5df9b30](https://github.com/pborenstein/pangram-cli/commit/5df9b30))
- Help text shown on empty input ([5df9b30](https://github.com/pborenstein/pangram-cli/commit/5df9b30))
- stdin support — pipe text directly ([5df9b30](https://github.com/pborenstein/pangram-cli/commit/5df9b30))
- `.env` file support via python-dotenv ([e6b37c9](https://github.com/pborenstein/pangram-cli/commit/e6b37c9))

[0.3.0]: https://github.com/pborenstein/pangram-cli/releases/tag/v0.3.0
[0.2.0]: https://github.com/pborenstein/pangram-cli/releases/tag/v0.2.0
[0.1.0]: https://github.com/pborenstein/pangram-cli/releases/tag/v0.1.0
[Unreleased]: https://github.com/pborenstein/pangram-cli/compare/v0.3.0...HEAD
