"""Formatting of money held as integer hundredths (``*_minor``)."""

import re

from spend_tracker.domain.currencies import Currency

MINUS = "\u2212"

# 45, 45.3, 45.35, 1234.56 or 1,234.56: digits, optional thousands commas, up to two decimals.
_AMOUNT = re.compile(r"^(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?$", re.ASCII)


def parse_amount_minor(text: str) -> int | None:
    """Typed major units (``45.35``, ``1,234.5``, ``1234``) as hundredths, or None.

    None means "not a positive amount with at most two decimals": blank, text, a sign, a currency
    symbol, three decimals, zero.
    """
    match = _AMOUNT.match(text.strip())
    if match is None:
        return None
    whole = text.strip().split(".")[0].replace(",", "")
    fraction = (match.group(1) or "").ljust(2, "0")
    amount = int(whole) * 100 + int(fraction or "0")
    return amount if amount > 0 else None


def format_money(amount_minor: int, currency: Currency) -> str:
    """Symbol first, English separators, a real minus sign: ``\u2212$15.00``.

    Amounts are always stored in hundredths. A zero-decimal currency (JPY, KRW) shows whole
    units, rounded half away from zero.
    """
    magnitude = abs(amount_minor)
    if currency.decimals == 0:
        whole = (magnitude + 50) // 100
        digits = f"{whole:,}"
        is_zero = whole == 0
    else:
        whole, fraction = divmod(magnitude, 100)
        digits = f"{whole:,}.{fraction:02d}"
        is_zero = magnitude == 0
    gap = " " if currency.symbol[-1].isalpha() else ""
    sign = MINUS if amount_minor < 0 and not is_zero else ""
    return f"{sign}{currency.symbol}{gap}{digits}"
