# QA Review — T048: Add a favicon and remove the text over the Spend over time chart

Task: T048
Run: RUN-2026-12-24-T048-QA
Date: 2026-12-24

## Verdict

Pass With Minor Issues

No blocking issue. Two checks could not be run here: a rendered view of the icon at 16x16 on light and dark tab backgrounds, and the Docker build. Neither is counted as passed.

Validation reproduced with `factory/validate all`: PASS (5/5). Tests: 2532 passed, 43 skipped. Screens: 19 passed.

## Acceptance Criteria Review

Criteria are those of the task file, with the plan's more detailed list checked alongside.

| Criterion | Result | Evidence |
|---|---|---|
| Every templated page links an SVG icon, an ICO fallback and a 180x180 PNG `apple-touch-icon` from `/static/icons/`, served without a login; no new runtime dependency | Met | Three links in `base.html`, `rel` exactly `icon` or `apple-touch-icon`. AT-156 passes (before and after an account exists, 200, `image/*`, 180x180). `test_icons.py` shows `base.html` is the only template with a `<head>`. `pyproject.toml` and `uv.lock` are unchanged |
| The mark is the sidebar's white symbol on the accent rounded square | Met | SVG path `d` equals the `brand` path in `macros/icons.html`; fill `#0f766e` is the light `--color-accent`; stroke `#ffffff`. The committed touch icon was viewed: white on teal, centred, opaque to the corners |
| Recognisable at 16x16 on light and dark tabs | Not verified by viewing | The ICO cannot be read by the review tools and no render command is allowed. By geometry only: at 16 px the three bars are 3 px apart with a 1.2 px stroke, and the white mark sits on its own teal square, so it does not depend on the tab colour. This is an estimate, not a check. See Issues, 1 |
| ICO holds 16 and 32 px PNGs; touch icon is a 180x180 PNG (plan) | Met | `test_icons.py` reads the committed files' directory entries and IHDR sizes |
| The icons are included in the built package (checked by a test) | Met by static checks; Docker build not run | `test_icons.py` (files exist, not excluded by `.dockerignore`, wheel packages `src/spend_tracker`) and the extended `test_docker_files.py`. The new `test -f` lines in the Dockerfile have not been executed. The Proxmox scripts install the same source tree with `uv sync --no-editable`, so need no change |
| `Spend by month and category` is gone; the table stays, invisible in an `sr-only` wrapper, labelled by the heading; heading, legend, chart and data unchanged | Met | The diff only removes the caption, adds the wrapper and `aria-labelledby`; `thead` and `tbody` content is the same. AT-157 and the new browser test (parent at most 1x1, table found by name `Spend over time`) pass. `dashboard.png` and `dashboard-phone.png` show no text over the chart |
| AT-156 and AT-157 enabled and passing | Met | `acceptance.toml` enables both. The test diffs remove only the skip decorator and the then-unused `import pytest` and `PENDING`; no assertion changed |
| `CHANGELOG.md` mentions both changes under `[Unreleased]` (plan) | Met | One line under Added, one under a new Fixed section |

**Screens.** `dashboard.png` and `dashboard-phone.png` were compared with their mockups. Layout, hierarchy and colours of the chart panel match. The differences seen are in the seeded data, or in parts of the page this task did not change.

**Other checks.** No change under `.github/`. No earlier acceptance test file was touched. The SVG has no script, style or external reference, and the existing CSP (`img-src 'self'`) covers the icons.

## Correctness Pass Findings

The correctness pass reported no findings. Its notes are resolved as follows.

- The chart table's accessible name no longer includes "the 12 months to {month}": not a defect. The task and plan require the caption to go and the table to be named by the heading, the plan's decision is already in the decision log, and the month row headers still give the range.
- `favicon.ico` not viewed: it could not be viewed here either. Its structure and image sizes are covered by tests. See Issues, 1.
- Design standard not checked: checked here. The literal colours in the SVG are the exception allowed by the ADR-005 amendment, and the chart keeps its hidden table as its text equivalent.

## Issues

No blocking issues.

1. **Low, non-blocking: the 16x16 rendering has not been looked at.** Neither Build nor QA could view the icon at tab size on light and dark backgrounds. It does not block because the mark is the existing brand symbol at the plan's geometry on its own background, and the 180 px render is correct. A person should glance at a browser tab in both colour schemes.

Not run: the Docker build (no Docker in the sandbox), so the packaging criterion rests on the static tests until CI runs it. The Docker and installer tests that need Docker were skipped.

## Test Coverage Review

| Criterion | Test that would fail without the change |
|---|---|
| Head links, served without login | AT-156 |
| ICO and touch icon formats | `test_icons.py` |
| Mark matches the brand symbol and accent | `test_icons.py::test_the_mark_is_the_sidebar_brand_path_on_the_light_accent` |
| Recognisable at 16x16 | None; a visual judgement (Issues, 1) |
| In the built package | `test_docker_files.py` (extended), `test_icons.py` |
| Caption removed, table labelled | AT-157 |
| Table takes no room | `test_the_chart_table_is_named_by_the_heading_and_takes_no_room` |

No new or changed test defines a stand-in for an internal interface.

## Follow-ups

No follow-up task is proposed.
