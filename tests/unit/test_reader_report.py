"""The developer scripts: reader_report prints counts only; make_sample_statements writes PDFs."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from tests.support import statements

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_report_prints_counts_and_pass(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = statements.layout_a(tmp_path, "secret-name.pdf", summary=["Total purchases  $192.60"])
    assert load("reader_report").main([str(path)]) == 0
    out = capsys.readouterr().out
    assert "transactions: 7" in out
    assert "purchases: 5" in out
    assert "refunds: 1" in out
    assert "repayments: 1" in out
    assert "unreadable: 0" in out
    assert "period found: yes" in out
    assert "balance column found: yes" in out
    assert "purchases total found: yes" in out
    assert "purchases total matches: yes" in out
    assert out.strip().endswith("RESULT: pass")


def test_report_holds_no_statement_text(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = statements.layout_a(tmp_path, "secret-name.pdf")
    load("reader_report").main([str(path)])
    out = capsys.readouterr().out
    for forbidden in ("EXAMPLE", "PROVIDORE", "secret-name", str(tmp_path), "2026", "$", "55.35"):
        assert forbidden not in out


def test_report_fails_when_the_purchases_total_does_not_match(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = statements.layout_a(tmp_path, "a.pdf", summary=["Total purchases  $1.00"])
    assert load("reader_report").main([str(path)]) == 1
    out = capsys.readouterr().out
    assert "purchases total matches: no" in out
    assert out.strip().endswith("RESULT: fail")


def test_report_fails_with_no_transactions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert load("reader_report").main([str(statements.no_transactions(tmp_path))]) == 1
    assert "transactions: 0" in capsys.readouterr().out


def test_report_says_not_found_when_there_is_no_total(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert load("reader_report").main([str(statements.layout_c(tmp_path, "c.pdf"))]) == 0
    assert "purchases total matches: not found" in capsys.readouterr().out


def test_report_honours_currency_and_date_format(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = statements.layout_c(tmp_path, "c.pdf", ["03/04/2026  EXAMPLE CAFE  5.50"])
    args = [str(path), "--currency", "USD", "--date-format", "MM/DD/YYYY"]
    assert load("reader_report").main(args) == 0
    assert "transactions: 1" in capsys.readouterr().out


@pytest.mark.parametrize("content", [None, b"not a pdf"])
def test_report_exits_2_for_a_missing_or_non_pdf_file_without_naming_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: bytes | None
) -> None:
    path = tmp_path / "missing-file.pdf"
    if content is not None:
        path.write_bytes(content)
    assert load("reader_report").main([str(path)]) == 2
    out = capsys.readouterr().out
    assert out.strip() == "RESULT: not readable"


def test_report_exits_2_on_a_usage_error() -> None:
    with pytest.raises(SystemExit) as raised:
        load("reader_report").main([])
    assert raised.value.code == 2


def test_make_sample_statements_writes_three_pdfs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "samples" / "nested"
    assert load("make_sample_statements").main([str(folder)]) == 0
    names = ["sample-layout-a.pdf", "sample-layout-b.pdf", "sample-layout-c.pdf"]
    assert sorted(p.name for p in folder.iterdir()) == names
    assert capsys.readouterr().out.split() == names
    assert all(p.read_bytes().startswith(b"%PDF") for p in folder.iterdir())
