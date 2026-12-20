"""Formatting of money held as integer hundredths (``*_minor``)."""

from spend_tracker.domain.currencies import Currency

MINUS = "\u2212"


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
