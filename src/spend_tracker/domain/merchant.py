"""Merchant names: the same business recognised across statements (PRD Feature 4).

The PRD gives the normalisation as (assumed) heuristics and three examples, so this module keeps
to conservative rules and no place-name list:

1. upper-case and collapse spaces;
2. strip a payment-processor prefix (``SQ *``, ``PAYPAL *``, ``LS `` ...);
3. cut at the first store or reference number when text precedes it (the number and whatever
   location follows it go);
4. drop a trailing state or country code, and the suburb word before it when enough name remains;
5. when a processor prefix was stripped and no number or code marked the location, drop the last
   word of a name of three or more words as the suburb.

The result is never empty for a non-empty description.
"""

import re
from collections.abc import Mapping

from spend_tracker.domain.categorisation import normalise_text
from spend_tracker.domain.thresholds import MERCHANT_SUBURB_MIN_WORDS

# Payment-processor prefixes the PRD lists, written the way statements print them.
PROCESSOR_PREFIXES = re.compile(r"^(?:(?:SQ|SP|PAYPAL|ZLR|TST|SMP|PP)\s*\*\s*|LS\s+)")

# A store, terminal or reference number: digits only, optionally after a ``#``.
_NUMBER_TOKEN = re.compile(r"^#?\d+$")

# Trailing location codes. States are Australian; countries are two or three letter codes.
STATE_CODES = frozenset({"NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"})
COUNTRY_CODES = frozenset({"AU", "AUS", "NZ", "US", "USA", "UK", "GB", "CA", "SG", "IE"})

_EDGE_PUNCTUATION = " -*.,"


def _drop_trailing_code(words: list[str]) -> tuple[list[str], bool]:
    """Remove a trailing state or country code, and the suburb word before it when enough
    name remains. Returns the words and whether a code was found."""
    if len(words) < 2:
        return words, False
    last = words[-1]
    is_state = last in STATE_CODES
    if not is_state and last not in COUNTRY_CODES:
        return words, False
    kept = words[:-1]
    if len(kept) >= MERCHANT_SUBURB_MIN_WORDS or (is_state and len(kept) >= 2):
        kept = kept[:-1]
    return kept, True


def normalise_merchant(description: str) -> str:
    """The merchant name for a transaction description (see the module docstring)."""
    cleaned = " ".join(description.upper().split())
    text = PROCESSOR_PREFIXES.sub("", cleaned, count=1)
    prefix_stripped = text != cleaned
    words = text.strip(_EDGE_PUNCTUATION).split()
    if not words:
        return cleaned

    location_removed = False
    for index, word in enumerate(words):
        if index > 0 and _NUMBER_TOKEN.match(word):
            words = words[:index]
            location_removed = True
            break
    if not location_removed:
        words, location_removed = _drop_trailing_code(words)
    if prefix_stripped and not location_removed and len(words) >= MERCHANT_SUBURB_MIN_WORDS:
        words = words[:-1]

    name = " ".join(words).strip(_EDGE_PUNCTUATION)
    return name or cleaned


def merchant_key(name: str) -> str:
    """The form in which merchant names are compared: upper case, spaces collapsed."""
    return normalise_text(name)


def apply_alias(merchant: str, aliases: Mapping[str, str]) -> str:
    """The name the user chose for this merchant (``aliases`` maps a key to its new name), or the
    merchant unchanged. Matching ignores case and repeated spaces. A chain (A to B, B to C) is
    followed to its end; a cycle stops at the first name seen twice."""
    name = merchant
    seen = {merchant_key(merchant)}
    while True:
        target = aliases.get(merchant_key(name))
        if target is None:
            return name
        key = merchant_key(target)
        if key in seen:
            return target
        seen.add(key)
        name = target
