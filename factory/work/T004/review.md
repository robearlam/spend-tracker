# QA Review — T004: Generic statement reader

Task: T004
Run: RUN-2026-12-20-T004-QA
Base commit: ad1fb03de76f657f5e30be24eaece852abb7da4c

## Verdict

**Pass With Minor Issues**

I found no blocking issues. `factory/validate all` passes (5/5): lint with 4 import contracts kept, mypy strict, build, 357 tests passed with 77 pending skipped, and screens. Two confirmed defects are non-blocking and are grouped as one follow-up below.

## Acceptance Criteria Review

1. **PRD Feature 2 examples in `read_statement` unit tests: met.** `tests/unit/test_read_statement.py` covers Layouts A, B and C, the foreign-amount line and the `MM/DD` and `DD/MM` date order. I did not re-derive every expected value. The suite passes, and the integration test repeats the examples on real PDFs.
2. **Further rules: met.** `test_reader_dates.py`, `test_reader_amounts.py` and `test_reader_lines.py` are table-driven. They cover formats, separators, 2-digit years, text months, year-end resolution, credit notations, foreign symbols and codes, zero-decimal currencies, overrides and unreadable lines.
3. **Period, totals and layout signature: met.** `test_reader_period_totals.py` covers period and totals. `tokens.py` and `layout.py` implement the signature rule.
4. **Real extractor: met.** `pdf/extractor.py` enforces the 200-page cap before extracting. It converts any library failure to `UnreadablePdfError` and raises the same error when no page has text (image-only). `tests/integration/test_pdfplumber_extractor.py` covers the generated layouts and the failure cases. The plan allowed encrypted-PDF coverage to be dropped, and it was.
5. **`FakePdfExtractor`, `fake_pdf`, `create_app(pdf_extractor=...)`, `app_factory(pdf_extractor=...)`: met.** The `app.py` and `conftest.py` diffs match the plan, and `test_fake_pdf.py` and `test_pdf_wiring.py` exist.
6. **`UnreadablePdfError` message: met.** It is a `SpendTrackerError` in `domain/errors.py`.
7. **Hygiene: met.** Repository hygiene reports clean and the fixtures are synthetic. I did not review the fixtures for banned names beyond that check.
8. **Scripts: met, with the reference run "not run".** Both scripts exist and `test_reader_report.py` checks that no description text is printed. The criterion allows "not run" when the sandbox cannot read the reference statement, and the build record says exactly that and names no path. This is acceptable to the acceptance criteria. The residual risk is real statements the synthetic layouts don't cover. The plan's Risks section already records that, and T007's totals check is the safety net. A person with access should still run `uv run python scripts/reader_report.py <path>` before relying on the reader.
9. **Layers: met.** `lint-imports` keeps all 4 contracts, and pdfplumber is imported only in `pdf/extractor.py`.
10. **`factory/validate all`: met.** I reproduced the pass.

Contract check: no file under `tests/acceptance/` is in the diff, so the pending tests are untouched. The task changed only `tests/conftest.py` among existing test files, and that change is additive. No acceptance test defines its own stand-in. `.github/` is outside what I can read with the allowed commands. The build record says there was no CI change and the diff stat lists none.

## Correctness Pass Findings

1. **`amounts.py:83` `_drop_loose_whole_numbers`: confirmed, non-blocking (Medium).** For a zero-decimal currency, `05/01/2025 SHOP 7 1,500 20,000` joins the store number `7` to the trailing whole-number run. The line reads as description `SHOP`, amount 700 minor, with `1,500` as the balance. The code follows plan decision 8, which makes the whole trailing run eligible. It does not cap the run at the number of amount columns. It affects only JPY and KRW users, and only when a number sits directly before the amount columns. It doesn't break a stated criterion, and the T007 totals warning can catch it when the statement prints a purchases total. See the follow-up.
2. **`totals.py:28`: confirmed, non-blocking (Low to Medium).** `Purchases 120.00 Credits 30.00` yields 3000, and `Interest on purchases 3.50` also matches the bare fallback. The plan says "last money token on the line" and "else `purchases|debits`", so the code matches the plan, but the plan's rule is weak. The only consequence today is a wrong or missing printed total. Nothing consumes the total until T007's mismatch warning, which would then warn falsely. See the follow-up.
3. **`lines.py:49` first own-currency amount: rejected as a defect, recorded as a spec question.** Plan decision 9 says the first amount is the transaction amount and the last is the balance. `PLAN 9.99 MONTHLY SUB 20.00 480.00` is outside the plan's described cases, because the description is defined as the text before the first money token. Recorded in the decision log.
4. **`classify.py:12` substring `PAYMENT`: rejected as a defect, recorded as a spec question.** The plan and the PRD-derived `REPAYMENT_KEYWORD` specify a case-insensitive substring. The user can recategorise a misclassified credit. Recorded in the decision log.
5. **`extractor.py:28`: partly confirmed, non-blocking (Low).** `extract_tables()` runs on every page up to the 200-page cap, as plan Approach and Risks accept. It is only needed for the header fallback, so a lazy or first-pages-only fallback is a possible optimisation. `file_name` is unused in the real adapter because the port signature requires it for the fake (plan decision 2). Nothing needs to change now.

## Issues

| # | Severity | Blocking | Issue |
|---|---|---|---|
| 1 | Medium | No | Zero-decimal user: a store number before the amounts can be read as the amount (finding 1). It is limited to JPY/KRW, and the totals check in T007 is a partial safety net. |
| 2 | Low/Medium | No | Totals fallback takes the last token of any line containing bare `purchases`, `debits` or `credits` (finding 2). It is not consumed until T007. |
| 3 | Low | No | `extract_tables()` runs on every page for a fallback needed rarely (finding 5). It is bounded by the page cap. |
| 4 | Low | No | Spec questions for findings 3 and 4 (amount choice and the `PAYMENT` substring). They follow the plan as written and are not defects. |

Follow-ups (one candidate task, "Tighten the statement reader's edge cases"):
- Cap the trailing whole-number run in `_drop_loose_whole_numbers` to the plausible number of amount columns (at most three), or require thousands separators or at least three digits.
- Restrict the totals fallback to lines that are mostly a label plus one amount. For example, require that the pattern match start the line, and take the first token after the label.
- Run `extract_tables()` only when no text line qualifies as a header.

## Test Coverage Review

- Every acceptance criterion has a test that would fail without the change: table-driven unit tests per rule, plus end-to-end tests on generated PDFs.
- The new tests use the shared `FakePdfExtractor` and the `fake_pdf` and `app_factory` fixtures. No acceptance test defines a stand-in.
- Gap: no tests cover the two defects above (a store number before whole-number amounts for a zero-decimal user, and a multi-label totals line). Add them when the follow-up is done.
- Not run: the plan's local reference-statement run. It affects only the "real statements" confidence in criterion 8, not the pass/fail criteria.
