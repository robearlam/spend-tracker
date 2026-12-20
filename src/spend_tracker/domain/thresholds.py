"""Every tunable constant of the product lives here, named after the PRD's wording."""

# PRD Feature 1: minimum password length.
MIN_PASSWORD_LENGTH = 12

# (assumed) Longest username; matches the width of the account.username column.
MAX_USERNAME_LENGTH = 64

# PRD Feature 2: a PDF longer than this many pages is refused rather than half read.
PDF_PAGE_CAP = 200

# PRD Feature 2: card digits are a token of exactly this many digits after the dates.
CARD_DIGITS_LENGTH = 4

# PRD Feature 2: a credit whose description holds this word is a repayment, any other is a refund.
REPAYMENT_KEYWORD = "PAYMENT"

# (assumed) A line is a table header when it holds at least this many header words.
MIN_HEADER_WORDS = 2
