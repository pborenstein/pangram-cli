# pangram-cli

CLI tool for detecting AI-generated text using the [Pangram Labs](https://pangram.com) API.

## Quick Start

```bash
# Install dependencies
uv sync

# Set your API key (get one at https://pangram.com)
echo "PANGRAM_API_KEY=your-key-here" > .env

# Run
echo "some text" | pangram
pangram essay.md
pangram drafts/*.md
pangram --json essay.md
```

## Usage

```
pangram [OPTIONS] [FILES]...
```

`FILES` are text files to classify. With no files, or `-`, text is read from stdin.

One input is classified with a single `predict()` call. Two or more are submitted
as one bulk job, with each file's path as its item id.

### Options

| Flag | Description |
|------|-------------|
| `--model NAME` | Detection model selector (default `pangram-4`, which tracks the latest 4.x) |
| `-s`, `--strip-frontmatter` | Remove a leading YAML frontmatter block before classifying |
| `--usage` | Show this key's request count and cost for a UTC month (free, reads no input) |
| `--month YYYY-MM` | Month for `--usage` (default: current UTC month) |
| `--balance` | Show the account's credit balance in USD (free, reads no input) |
| `--json` | Output full JSON response (scores, windows, humanizer scores) |
| `--version` | Show version and exit |
| `--help` | Show help and exit |

### Output

One input: one word, `Human`, `AI`, or `Mixed`.

Several inputs: one line per file, `path: Human`. Failed or empty files are
reported on stderr as `path: error: ...`, and the exit status is 1.

With `--json`: the full Pangram 4 response (`version`, `fraction_ai`,
`fraction_ai_assisted`, `fraction_human`, per-window `label`, `confidence`,
`class_probabilities`, `is_humanized`, `humanizer_score`). Several inputs produce
an array of these, each with an `id`.

Each result also carries an `x-pb-data` object computed by this CLI:

| Field | Meaning |
|-------|---------|
| `words_total` | Whitespace-separated words in the text as submitted (after `-s`) |
| `billable_blocks` | Started 100-word blocks, minimum 1 |
| `estimated_cost_usd` | `billable_blocks` x $0.05 for a single input, x $0.04 per block in a bulk job (rates measured 2026-11-30) |

### Account queries

`--usage` and `--balance` make no billable call and refuse FILES. They can't
be combined with each other.

```
$ pangram --usage
2026-12 (UTC): 8 requests, $3.46
$ pangram --balance
$48.69 available ($42.15 purchased, $6.54 subscription)
```

With `--json` they print the SDK response unchanged:

```json
{"month": "2026-12", "total_requests": 8, "total_cost_usd": "3.460000"}
{"purchased_balance_usd": "42.15000", "subscription_included_balance_usd": "6.54000", "available_balance_usd": "48.69000"}
```

Amounts are decimal strings. To measure what a call cost, compare
`total_cost_usd` before and after; the totals update within seconds.

## API Key

Get an API key at [pangram.com](https://pangram.com). Set it in `.env`:

```
PANGRAM_API_KEY=your-key-here
```

Or export it directly:

```bash
export PANGRAM_API_KEY=your-key-here
```

## Development

```bash
uv sync
uv run pangram --version
uv run pytest
```

## License

MIT — see [LICENSE](./LICENSE).
