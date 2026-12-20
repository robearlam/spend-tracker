"""The currencies a person can choose, and the date format each one suggests."""

from dataclasses import dataclass

DEFAULT_CURRENCY = "AUD"

DATE_FORMATS = ("DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD")

_MONTH_FIRST_CURRENCIES = frozenset({"USD"})
_YEAR_FIRST_CURRENCIES = frozenset({"JPY", "CNY", "KRW"})


@dataclass(frozen=True, slots=True)
class Currency:
    code: str
    name: str
    symbol: str
    decimals: int


# The 30 currencies of the PRD, in the order they are listed. Symbols that end in a letter are
# printed with a space before the amount (see domain/money.py).
CURRENCIES: tuple[Currency, ...] = (
    Currency("AUD", "Australian dollar", "$", 2),
    Currency("USD", "US dollar", "$", 2),
    Currency("EUR", "Euro", "€", 2),
    Currency("GBP", "British pound", "£", 2),
    Currency("NZD", "New Zealand dollar", "$", 2),
    Currency("CAD", "Canadian dollar", "$", 2),
    Currency("JPY", "Japanese yen", "¥", 0),
    Currency("CNY", "Chinese yuan", "¥", 2),
    Currency("KRW", "South Korean won", "₩", 0),
    Currency("CHF", "Swiss franc", "CHF", 2),
    Currency("SEK", "Swedish krona", "kr", 2),
    Currency("NOK", "Norwegian krone", "kr", 2),
    Currency("DKK", "Danish krone", "kr", 2),
    Currency("SGD", "Singapore dollar", "S$", 2),
    Currency("HKD", "Hong Kong dollar", "HK$", 2),
    Currency("INR", "Indian rupee", "₹", 2),
    Currency("ZAR", "South African rand", "R", 2),
    Currency("BRL", "Brazilian real", "R$", 2),
    Currency("MXN", "Mexican peso", "MX$", 2),
    Currency("PLN", "Polish zloty", "zł", 2),
    Currency("CZK", "Czech koruna", "Kč", 2),
    Currency("HUF", "Hungarian forint", "Ft", 2),
    Currency("THB", "Thai baht", "฿", 2),
    Currency("MYR", "Malaysian ringgit", "RM", 2),
    Currency("IDR", "Indonesian rupiah", "Rp", 2),
    Currency("PHP", "Philippine peso", "₱", 2),
    Currency("AED", "UAE dirham", "AED", 2),
    Currency("ILS", "Israeli shekel", "₪", 2),
    Currency("TRY", "Turkish lira", "₺", 2),
    Currency("TWD", "New Taiwan dollar", "NT$", 2),
)

_BY_CODE = {currency.code: currency for currency in CURRENCIES}


def get_currency(code: str) -> Currency:
    """The currency with this code; ``KeyError`` when it is not one of the 30."""
    return _BY_CODE[code]


def is_currency(code: str) -> bool:
    return code in _BY_CODE


def currency_label(currency: Currency) -> str:
    """How the currency is listed in a picker: ``AUD - Australian dollar``."""
    return f"{currency.code} - {currency.name}"


def default_date_format(code: str) -> str:
    """The date format a currency suggests until the person picks one by hand."""
    if code in _MONTH_FIRST_CURRENCIES:
        return "MM/DD/YYYY"
    if code in _YEAR_FIRST_CURRENCIES:
        return "YYYY-MM-DD"
    return "DD/MM/YYYY"
