"""Every tunable constant of the product lives here, named after the PRD's wording."""

from datetime import date

# PRD Feature 1: minimum password length.
MIN_PASSWORD_LENGTH = 12

# (assumed) Longest username; matches the width of the account.username column.
MAX_USERNAME_LENGTH = 64

# PRD Feature 1: a session ends after this many days without a visit.
SESSION_IDLE_DAYS = 30

# (assumed) A session's last-seen time is refreshed at most once per this many seconds.
SESSION_REFRESH_SECONDS = 60

# PRD Feature 1: this many failed logins within the window lock login.
LOGIN_MAX_FAILURES = 5

# PRD Feature 1: failed logins count when they happened within this many minutes.
LOGIN_WINDOW_MINUTES = 15

# PRD Feature 1: login stays locked for this many minutes after the last allowed failure.
LOGIN_LOCKOUT_MINUTES = 15

# PRD Feature 2: a PDF longer than this many pages is refused rather than half read.
PDF_PAGE_CAP = 200

# PRD Feature 2: card digits are a token of exactly this many digits after the dates.
CARD_DIGITS_LENGTH = 4

# PRD Feature 2: a credit whose description holds this word is a repayment, any other is a refund.
REPAYMENT_KEYWORD = "PAYMENT"

# PRD Feature 2 (assumed): a statement upload holds at most this many files.
MAX_UPLOAD_FILES = 24

# PRD Feature 2 (assumed): a statement file may be at most this many bytes (10 MB).
MAX_UPLOAD_FILE_BYTES = 10 * 1024 * 1024

# (assumed) A whole upload request, files and form fields: the file limits plus 1 MB of overhead.
MAX_UPLOAD_BODY_BYTES = MAX_UPLOAD_FILES * MAX_UPLOAD_FILE_BYTES + 1024 * 1024

# (assumed) Any form request but an authenticated import: a login or settings form is a few hundred
# bytes, so 64 KB is generous and far below a statement.
MAX_FORM_BODY_BYTES = 64 * 1024

# (assumed) Longest password; argon2 hashes whatever it is given, so this keeps the cost bounded.
MAX_PASSWORD_LENGTH = 128

# PRD Feature 2: an import preview waits this many minutes for a confirm before it expires.
PENDING_IMPORT_MINUTES = 60

# PRD Feature 6 (assumed): the transactions list shows this many rows per page.
TRANSACTIONS_PAGE_SIZE = 50

# PRD Feature 5 (assumed): the Review page lists this many flagged transactions per page.
REVIEW_PAGE_SIZE = 50

# PRD Feature 5: a purchase more than this many times its category's median is "unusual".
ANOMALY_AMOUNT_MULTIPLE = 3

# PRD Feature 5: the amount and new merchant checks need this many calendar months of history.
ANOMALY_HISTORY_MONTHS = 3

# PRD Feature 5: the category median is taken over this many months before the payment.
ANOMALY_MEDIAN_MONTHS = 12

# PRD Feature 5: a first payment to a merchant is flagged when over this (hundredths).
NEW_MERCHANT_MIN_MINOR = 15000

# PRD Feature 5 (assumed): a merchant is recurring after at least this many monthly charges.
RECURRING_MIN_CHARGES = 3

# PRD Feature 5 (assumed): consecutive charges of a recurring merchant are at least this many days
# apart.
RECURRING_GAP_DAYS_MIN = 25

# PRD Feature 5 (assumed): ... and at most this many days apart.
RECURRING_GAP_DAYS_MAX = 35

# PRD Feature 5: a recurring payment is flagged when its amount differs from the latest earlier
# charge by more than this many percent.
PRICE_CHANGE_PERCENT = 10

# PRD Feature 7: a purchase is a fee or interest charge when its description holds one of these
# words (case-insensitive), whatever its category.
FEE_KEYWORDS = (
    "INTEREST",
    "LATE FEE",
    "OVERLIMIT",
    "FOREIGN TRANSACTION FEE",
    "INTL TRANSACTION FEE",
    "CASH ADVANCE",
)

# PRD Feature 7: the fees saving is the total of this many months, ending at the selected one.
FEES_WINDOW_MONTHS = 12

# PRD Feature 7: recommendations that need history wait for this many calendar months of data.
INSIGHTS_MIN_MONTHS = 3

# PRD Feature 7: category creep is flagged when the month is this many percent above the 12-month
# average ...
CREEP_PERCENT = 20

# ... and this much above it, in hundredths.
CREEP_MIN_MINOR = 2000

# PRD 006 (Feature 7): a category increase shows this many months before the selected one ...
CREEP_PREVIOUS_MONTHS = 3

# ... and at most this many of the merchants behind it (PRD 006).
CREEP_MERCHANTS_SHOWN = 5

# PRD Feature 7: the subscriptions audit looks at this many months ...
SUBSCRIPTION_WINDOW_MONTHS = 4

# ... for payments that appear in at least this many of them ...
SUBSCRIPTION_MIN_MONTHS = 3

# ... with amounts within this many percent of each other.
SUBSCRIPTION_AMOUNT_TOLERANCE_PERCENT = 10

# PRD Feature 7: a subscription is new when it first appeared within this many months.
SUBSCRIPTION_NEW_MONTHS = 3

# PRD Feature 7: price rises are reported for this many months, ending at the selected one.
PRICE_RISE_WINDOW_MONTHS = 12

# PRD Feature 7: frequent small purchases: at least this many at one merchant in the month ...
SMALL_PURCHASE_MIN_COUNT = 8

# ... each at most this much, in hundredths.
SMALL_PURCHASE_MAX_MINOR = 2500

# PRD Feature 7: the biggest risers list this many merchants ...
RISER_COUNT = 3

# ... each up at least this much above their 12-month monthly average, in hundredths.
RISER_MIN_INCREASE_MINOR = 3000

# PRD Feature 7: a suggested budget is this many percent below the average ...
BUDGET_SUGGEST_PERCENT_BELOW = 10

# ... of this many months ...
BUDGET_SUGGEST_AVERAGE_MONTHS = 3

# ... rounded to a multiple of this much, in hundredths.
BUDGET_ROUND_MINOR = 1000

# PRD Feature 6 and PRD 006: the top merchants of the Dashboard and of Reporting number this many.
TOP_MERCHANTS = 10

# PRD 006: "Changes in regular spending" lists this many merchants that rose and this many that
# fell ...
REPORT_MOVERS_SHOWN = 5

# PRD 007: a merchant is regular with a purchase in at least this many different calendar months ...
REGULAR_MERCHANT_MONTHS = 3

# ... of the whole months ending with the month the chosen timeframe ends in.
REGULAR_MERCHANT_WINDOW_MONTHS = 12

# ... and "Biggest purchases" this many purchases.
BIGGEST_PURCHASES_SHOWN = 10

# PRD 006: the Reporting chart of a custom range has one bar per day up to this many days ...
REPORT_DAY_BARS_MAX_DAYS = 31

# ... and, like all time, one per month while it touches at most this many calendar months, else
# one per year.
REPORT_MONTH_BARS_MAX_MONTHS = 24

# PRD Feature 6: "12-month average": the months before the selected one that are averaged.
AVERAGE_MONTHS = 12

# Design standard: the spend-over-time chart names this many categories (or, with a category
# chosen, merchants); the rest are "other".
CHART_TOP_CATEGORIES = 5

# (assumed) PRD Feature 6: the dashboard's transactions card shows this many rows.
DASHBOARD_TRANSACTIONS_SHOWN = 8

# Design standard: on a phone, a dashboard list shows this many rows until expanded.
PHONE_LIST_SHOWN = 5

# PRD Feature 6/7: the dashboard's recommendations card shows the "top three recommendations".
DASHBOARD_RECOMMENDATIONS_SHOWN = 3

# (assumed) PRD F4: the Categories & Rules page lists this many rules per page.
RULES_PAGE_SIZE = 10

# PRD F4: a category name is 1 to this many characters ("1 to 40 characters").
CATEGORY_NAME_MAX_LENGTH = 40

# Design standard: the category palette has this many colours (the 13 --chart-N tokens).
CATEGORY_COLOUR_COUNT = 13

# PRD Feature 4 (assumed): a merchant name of this many words may lose its last word as a suburb.
MERCHANT_SUBURB_MIN_WORDS = 3

# (assumed) A line is a table header when it holds at least this many header words.
MIN_HEADER_WORDS = 2

# (assumed) A zero-decimal currency line ends in at most this many whole-number amounts: the
# amount plus a running balance. A third whole number is a store code.
MAX_TRAILING_WHOLE_AMOUNTS = 2

# (assumed) PRD F8: an edited transaction date may not be earlier than this.
TRANSACTION_DATE_MIN = date(2000, 1, 1)

# (assumed) PRD F8: an edited transaction date may be at most this many days after today.
TRANSACTION_DATE_FUTURE_DAYS = 366

# (assumed) PRD F8: an edited amount is at most 9,999,999.99, in hundredths.
MAX_AMOUNT_MINOR = 999_999_999

# (assumed) PRD F8: an edited merchant name is 1 to this many characters (the column's width).
MERCHANT_NAME_MAX_LENGTH = 255

# (assumed) PRD F4: a learned rule's keyword is at most this many characters (the column's width).
RULE_VALUE_MAX_LENGTH = 255
