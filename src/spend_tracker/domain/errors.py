"""Errors with user-facing messages. The wording is the PRD's, character for character."""

from spend_tracker.domain.thresholds import (
    CATEGORY_NAME_MAX_LENGTH,
    LOGIN_LOCKOUT_MINUTES,
    MAX_PASSWORD_LENGTH,
    MAX_UPLOAD_FILE_BYTES,
    MAX_UPLOAD_FILES,
    MIN_PASSWORD_LENGTH,
    RULE_VALUE_MAX_LENGTH,
)


class SpendTrackerError(Exception):
    """Base of every error a person can be told about."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class PasswordTooShortError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")


class PasswordTooLongError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__(f"Password must be at most {MAX_PASSWORD_LENGTH} characters")


class PasswordMismatchError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("Passwords don't match")


class InvalidAccountDetailsError(SpendTrackerError):
    """One or more create-account fields are wrong; ``field_errors`` maps field name to message."""

    def __init__(self, field_errors: dict[str, str]) -> None:
        super().__init__(next(iter(field_errors.values()), "Invalid details"))
        self.field_errors = field_errors


class InvalidCredentialsError(SpendTrackerError):
    """Wrong username or password; the same message for both so neither is revealed."""

    def __init__(self) -> None:
        super().__init__("Invalid username or password")


class LockedOutError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__(f"Too many failed attempts. Try again in {LOGIN_LOCKOUT_MINUTES} minutes.")


class UnreadablePdfError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("Couldn't read any transactions from this PDF")


class TooManyFilesError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__(f"You can upload up to {MAX_UPLOAD_FILES} files at a time")


class FileTooLargeError(SpendTrackerError):
    def __init__(self, name: str) -> None:
        super().__init__(f"{name} is larger than {MAX_UPLOAD_FILE_BYTES // (1024 * 1024)} MB")


class NotAPdfError(SpendTrackerError):
    def __init__(self, name: str) -> None:
        super().__init__(f"{name} isn't a PDF")


class NoFilesError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("Choose at least one PDF")


class PreviewExpiredError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("This preview has expired. Upload your statements again.")


class CorrectionError(SpendTrackerError):
    """A column correction that was refused; the stored preview is left as it was."""


class CorrectionNotApplicableError(CorrectionError):
    def __init__(self) -> None:
        super().__init__("That correction doesn't apply to this statement")


class EmptyRereadError(CorrectionError):
    def __init__(self) -> None:
        super().__init__(
            "That change would leave no transactions, so the previous reading was kept"
        )


class NothingToImportError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("There is nothing to import")


class AccountExistsError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("An account already exists")


class IncorrectPasswordError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("Current password is incorrect")


class TransactionNotFoundError(SpendTrackerError):
    """No transaction with that id."""

    def __init__(self) -> None:
        super().__init__("That transaction doesn't exist")


class BulkStaleError(SpendTrackerError):
    """A bulk change that was refused: what was posted no longer matches what is stored."""

    def __init__(self) -> None:
        super().__init__(
            "Nothing was changed. The list may have changed since you selected those rows. "
            "Select them again."
        )


class ImportNotFoundError(SpendTrackerError):
    """No import with that id."""

    def __init__(self) -> None:
        super().__init__("That import doesn't exist")


class UnknownCategoryError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("Choose a category")


class CategoryNameError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__(f"Category name must be 1 to {CATEGORY_NAME_MAX_LENGTH} characters")


class CategoryNotFoundError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("That category doesn't exist")


class InvalidColourError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("Choose a colour")


class DuplicateCategoryError(SpendTrackerError):
    def __init__(self, existing_name: str) -> None:
        super().__init__(f'A category called "{existing_name}" already exists')


class OtherProtectedError(SpendTrackerError):
    """Other is the fallback category: it cannot be renamed, recoloured, moved or deleted."""

    def __init__(self) -> None:
        super().__init__("Other is used for transactions that don't match a rule")


class RuleNotFoundError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("That rule doesn't exist")


class RuleValueError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("Enter a merchant name or keyword")


class DuplicateRuleError(SpendTrackerError):
    def __init__(self, value: str) -> None:
        super().__init__(f'A rule for "{value}" already exists')


class RuleValueTooLongError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__(f"Keyword must be {RULE_VALUE_MAX_LENGTH} characters or fewer")


class InvalidTransactionError(SpendTrackerError):
    """One or more edit fields are wrong; ``field_errors`` maps field name to message."""

    def __init__(self, field_errors: dict[str, str]) -> None:
        super().__init__(next(iter(field_errors.values()), "Invalid details"))
        self.field_errors = field_errors


class DateRangeError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("The end date must be on or after the start date")


class BudgetAmountError(SpendTrackerError):
    """A typed budget is not a usable amount; the message says why (as the transaction edit)."""


class InvalidBudgetsError(SpendTrackerError):
    """One or more budgets of a bulk save are wrong; ``errors`` maps category id to message."""

    def __init__(self, errors: dict[int, str]) -> None:
        super().__init__(next(iter(errors.values()), "Invalid budgets"))
        self.errors = errors


class RecommendationNotFoundError(SpendTrackerError):
    """No current recommendation or subscription matches what was dismissed."""

    def __init__(self) -> None:
        super().__init__("That recommendation no longer exists")


class AliasNotFoundError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("That alias doesn't exist")


class NoAccountError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("No account exists yet. Open the app in a browser to create one.")
