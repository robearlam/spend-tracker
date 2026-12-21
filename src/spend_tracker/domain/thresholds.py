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

# PRD Feature 6: the dashboard's top merchants card lists this many merchants.
TOP_MERCHANTS = 10

# PRD Feature 6: the spend-over-time chart shows this many months, ending at the selected one.
SPEND_OVER_TIME_MONTHS = 12

# PRD Feature 6: "12-month average": the months before the selected one that are averaged.
AVERAGE_MONTHS = 12

# Design standard: the spend-over-time chart names this many categories; the rest are "other".
CHART_TOP_CATEGORIES = 5

# (assumed) PRD Feature 6: the dashboard's transactions card shows this many rows.
DASHBOARD_TRANSACTIONS_SHOWN = 8

# Design standard: on a phone, a dashboard list shows this many rows until expanded.
PHONE_LIST_SHOWN = 5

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
