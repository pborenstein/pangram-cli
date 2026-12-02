"""Billing estimates computed from the text alone, before any API call."""

import math
from typing import Any

# Pangram 4 bills per started 100-word block, minimum one block per input.
# Words are counted by whitespace split of the submitted text (window word_count
# runs higher). Rates measured 2026-11-30 against get_usage():
#   predict: 50 words = $0.05, 250 words = $0.15
#   bulk:    2428 + 1363 words = 25 + 14 blocks = $1.56
WORDS_PER_BLOCK = 100
PREDICT_PRICE_PER_BLOCK_USD = 0.05
BULK_PRICE_PER_BLOCK_USD = 0.04
# The bulk API rejects a request over this many billable blocks (HTTP 413).
MAX_BULK_BLOCKS = 1000


def pb_data(text: str, price_per_block: float) -> dict[str, Any]:
    """Client-computed fields for the x-pb-data pocket, from the text as submitted."""
    words = len(text.split())
    blocks = max(1, math.ceil(words / WORDS_PER_BLOCK))
    return {
        "words_total": words,
        "billable_blocks": blocks,
        "estimated_cost_usd": round(blocks * price_per_block, 2),
    }
