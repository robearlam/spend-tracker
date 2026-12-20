"""The shared PdfExtractor fake: pages, pages_by_name, fail_with and calls."""

import pytest

from spend_tracker.domain.errors import SpendTrackerError, UnreadablePdfError
from spend_tracker.domain.statement_reader.models import ExtractedPage
from tests.fakes.pdf import FakePdfExtractor


def page(text: str) -> ExtractedPage:
    return ExtractedPage(1, [text])


def test_it_returns_the_pages_it_was_given_and_records_calls() -> None:
    fake = FakePdfExtractor(pages=[page("a")])
    assert fake.extract("one.pdf", b"x").pages == [page("a")]
    assert fake.extract("two.pdf", b"y").pages == [page("a")]
    assert fake.calls == ["one.pdf", "two.pdf"]


def test_pages_by_name_win_for_a_known_file() -> None:
    fake = FakePdfExtractor(pages=[page("default")], pages_by_name={"a.pdf": [page("a")]})
    assert fake.extract("a.pdf", b"").pages == [page("a")]
    assert fake.extract("b.pdf", b"").pages == [page("default")]


def test_it_has_no_pages_until_told() -> None:
    assert FakePdfExtractor().extract("a.pdf", b"").pages == []


def test_fail_with_raises_and_still_records_the_call() -> None:
    fake = FakePdfExtractor()
    fake.fail_with = UnreadablePdfError()
    with pytest.raises(UnreadablePdfError):
        fake.extract("a.pdf", b"")
    assert fake.calls == ["a.pdf"]


def test_unreadable_pdf_error_has_the_prd_message() -> None:
    error = UnreadablePdfError()
    assert isinstance(error, SpendTrackerError)
    assert error.message == "Couldn't read any transactions from this PDF"
