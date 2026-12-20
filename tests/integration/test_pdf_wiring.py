"""The PDF extractor is wired through the composition root."""

from spend_tracker.pdf.extractor import PdfplumberExtractor
from tests.conftest import AppFactory
from tests.fakes.pdf import FakePdfExtractor


def test_the_app_holds_the_extractor_it_was_given(
    app_factory: AppFactory, fake_pdf: FakePdfExtractor
) -> None:
    client = app_factory(pdf_extractor=fake_pdf)
    assert client.app.state.pdf_extractor is fake_pdf  # type: ignore[attr-defined]


def test_the_default_extractor_is_the_pdfplumber_adapter(app_factory: AppFactory) -> None:
    client = app_factory()
    assert isinstance(client.app.state.pdf_extractor, PdfplumberExtractor)  # type: ignore[attr-defined]
