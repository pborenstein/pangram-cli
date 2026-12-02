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

One input is sent as a single task (`POST /task`). Two or more are submitted
as a bulk job, with each file's path as its item id. A bulk request holds at
most 1,000 billable blocks, so larger sets are split into several requests in
input order; the output is the same either way.

### Options

| Flag | Description |
|------|-------------|
| `--model NAME` | Detection model selector (default `pangram-4`, which tracks the latest 4.x) |
| `-s`, `--strip-frontmatter` | Remove a leading YAML frontmatter block before classifying |
| `-n`, `--dry-run` | Show words, billable blocks, and estimated cost per input without calling the API (no key needed) |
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

### Estimating cost

`--dry-run` applies `-s` if given, counts words, and prints what a real run
would bill, without calling the API:

```
$ pangram -n -s essay.md notes.md
essay.md: 2428 words, 25 blocks, $1.00
notes.md: 1363 words, 14 blocks, $0.56
total: 2 inputs, 3791 words, 39 blocks, $1.56 (bulk)
```

With `--json` each result has only `x-pb-data` (plus `id` for several inputs).
A bulk set that needs more than one request shows `(bulk in N requests)` on the
total line. Empty inputs, and a single input over 1,000 blocks in a bulk set,
are reported on stderr with exit status 1, since a real run would fail on them.

### Account queries

`--usage` and `--balance` make no billable call and refuse FILES. They can't
be combined with each other.

```
$ pangram --usage
2026-12 (UTC): 8 requests, $3.46
$ pangram --balance
$48.69 available ($42.15 purchased, $6.54 subscription)
```

With `--json` they print the API response unchanged:

```json
{"month": "2026-12", "total_requests": 8, "total_cost_usd": "3.460000"}
{"purchased_balance_usd": "42.15000", "subscription_included_balance_usd": "6.54000", "available_balance_usd": "48.69000"}
```

Amounts are decimal strings. To measure what a call cost, compare
`total_cost_usd` before and after; the totals update within seconds.

## Raw API requests

`pangram api` sends one request to the
[Pangram REST API](https://docs.pangram.com/api-reference/) and prints the
response body as the server sent it. It is modeled on
[`gh api`](https://cli.github.com/manual/gh_api).

```
pangram api [OPTIONS] ENDPOINT
```

`ENDPOINT` is a path as the API reference writes it, on the text host by
default, or a full URL on a Pangram host.

| Flag | Description |
|------|-------------|
| `--host NAME` | `text` (default), `image`, `video`, `file`, or `plagiarism` |
| `-X`, `--method` | HTTP method; default GET, or POST when there is a body |
| `-f key=value` | String field |
| `-F key=value` | Typed field: `true`, `false`, `null`, integers; `@file` or `@-` reads text |
| `--input FILE` | JSON request body (`-` for stdin); fields then go in the query string |
| `-H 'Name: value'` | Extra header, such as `Idempotency-Key` |
| `-i`, `--include` | Print the status line and response headers before the body |
| `-n`, `--dry-run` | Print the request (key redacted) without sending it; no key needed |
| `--yes` | Send a billable request without asking |

Fields make a JSON body, or query parameters with `-X GET` or `--input`.

```bash
pangram api /models                                  # free
pangram api -X GET /usage -f month=2026-11           # free
pangram api /task -F text=@essay.md -f model=pangram-4 --yes
pangram api /task/TASK_ID                            # poll a task
pangram api '/bulk/BULK_ID/results?offset=0&limit=1000'
pangram api --input job.json -H 'Idempotency-Key: abc' /bulk --yes
```

Requests that bill (`POST /task`, `POST /bulk`, image and video task creation,
file upload, plagiarism) refuse to send without `--yes`. At a terminal they show
the estimated cost for text requests and ask instead.

One invocation is one request: there is no polling, paging, or retry on 429,
and no `x-pb-data`. An HTTP status of 400 or above prints the body on stdout,
the status on stderr, and exits 1. Multipart uploads (file upload, video) are
not supported.

Because `api` is reserved, classify a file named `api` with `pangram ./api`.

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
