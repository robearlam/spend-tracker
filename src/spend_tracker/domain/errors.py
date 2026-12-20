"""Errors with user-facing messages. The wording is the PRD's, character for character."""

from spend_tracker.domain.thresholds import LOGIN_LOCKOUT_MINUTES, MIN_PASSWORD_LENGTH


class SpendTrackerError(Exception):
    """Base of every error a person can be told about."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class PasswordTooShortError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")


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


class AccountExistsError(SpendTrackerError):
    def __init__(self) -> None:
        super().__init__("An account already exists")
