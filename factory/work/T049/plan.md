# Task Plan — T049: Share the timeframe resolver and picker

Task: T049
Run: RUN-2026-12-28-T049-PLAN
Date: 2026-12-28

## Goal

The Transactions page's timeframe resolver and picker can be used by another page (Reporting, T050), as ADR-014 and the ADR-013 amendment require. A user of the Transactions page sees no change at all. This is a pure move and parameterisation.

## Acceptance Criteria

1. `spend_tracker/services/timeframes.py` defines `TimeframeView` and `resolve_timeframe`. `services/transactions.py` imports both and holds no second copy of the resolver or the picker choices.
2. `transactions.TimeframeView` is the same class as `timeframes.TimeframeView` and passes mypy strict. `list_transactions` keeps its signature, its result and its fallback behaviour.
3. `templates/macros/timeframe_picker.html` holds the picker, the arrows, the custom range form and the range error. The form's action and its extra hidden fields are arguments; nothing in the macro names `/transactions` or a Transactions filter.
4. `transactions/index.html` calls the macro with action `/transactions`. Test ids (`timeframe-picker`, `month-picker`, `month-label`, `month-prev`, `month-next`), link texts, addresses, `aria-current`, `aria-label`s, element ids (`range-from`, `range-to`, `range-error`), classes and hidden fields (`shown_from`, `shown_to`, then `q`, `category`, `type` when set) are unchanged.
5. All existing tests pass without edits, including the PRD examples numbered AT-140 to AT-148.
6. `factory/screens/transactions.png` and `transactions-phone.png` match the layout, components and states of the mockups at 1440 px and 390 px, as before the change.

Acceptance tests turned on by this task: none. Out of scope: any visible change, the Reporting page, `domain/periods.py`, `domain/thresholds.py`, routes, repositories.

## Design

### Service (`services/timeframes.py`)

Moved unchanged from `services/transactions.py`:

- `TimeframeView` (frozen, slots), with the same fields in the same order and the same `label(date_format)` method.
- `_choices(session, period, first, last)`, still private.
- `_resolve_timeframe` renamed to `resolve_timeframe`, with the same signature:

```python
def resolve_timeframe(
    session: Session, first: dt.date, last: dt.date, *,
    month: str | None, week: str | None, year: str | None,
    date_from: str | None, date_to: str | None,
    shown_from: str | None, shown_to: str | None,
) -> TimeframeView:
```

`MonthPicker`, `_month_picker`, `TransactionList` and the `queries.month_range` call (the data span, and the no-data case) stay in `services/transactions.py`.

In `services/transactions.py` the import must be an explicit re-export, on its own line:

```python
from spend_tracker.services.timeframes import TimeframeView as TimeframeView
from spend_tracker.services.timeframes import resolve_timeframe
```

### UI (`templates/macros/timeframe_picker.html`)

```
timeframe_picker(timeframe, date_format, href, action, hidden=())
```

- `timeframe`: a `TimeframeView`, never None (the page keeps its `{% if timeframe %}`).
- `href`: a callable from address parameters to a URL; the Transactions page passes `links.to`.
- `action`: the range form's action.
- `hidden`: `(name, value)` pairs written as hidden inputs after `shown_from` and `shown_to`, in the order given. A pair whose value is `None` or `""` is left out.
- The macro contains the whole of the current block: the wrapper `div` (`flex min-w-0 flex-col items-end gap-3 max-md:items-stretch`), the `nav` with the `names` mapping, then either the range form with its error or the `month_picker` call.
- It imports `month_picker` from `macros/month_picker.html` and `control_class` from `macros/field.html`.

The call in `transactions/index.html`:

```jinja
{% if timeframe %}
{{ timeframe_picker(timeframe, date_format, links.to, "/transactions",
                    [("q", listing.search), ("category", listing.category_id), ("type", listing.kind)]) }}
{% endif %}
```

No data model, route or CLI change. Mockup: `factory/design/screens/transactions.png` (unchanged screen).

## Approach

Move the code as it stands; change only what the new boundary needs (the public name, the macro arguments). No new abstraction for Reporting beyond what ADR-014 names.

Files:

- `src/spend_tracker/services/timeframes.py` (new), with a short module docstring citing ADR-013 and ADR-014.
- `src/spend_tracker/services/transactions.py`: remove the moved code; add the two imports; remove imports that become unused (`DateRangeError`, `clamp_month`, `month_bounds`, and from `domain.periods` everything but `PeriodKind`). Keep `day_groups`, `month_of`, `shift_month`.
- `src/spend_tracker/web/templates/macros/timeframe_picker.html` (new).
- `src/spend_tracker/web/templates/transactions/index.html`: replace the header block with the macro call; drop the `month_picker` import. Keep the `control_class` and `icon` imports, which the filters and rows still use. The `list-filters` hidden inputs for `timeframe.params` and the bulk form's `date_from`/`date_to` stay in the page.

Layering is unaffected: the new service imports only `db.repositories.transactions` and `domain`.

## Slices

1. Create `services/timeframes.py`, point `services/transactions.py` at it, add the unit test. `factory/validate lint`, `typecheck`, `test` pass.
2. Create the macro, use it on the Transactions page, add the rendering test. `factory/validate test` passes.
3. `factory/validate all`; compare `transactions.png` and `transactions-phone.png` with the mockups.

## Test Plan

| Criterion | Proof |
|---|---|
| 1, 2 | New `tests/unit/test_timeframes_service.py`: call `timeframes.resolve_timeframe` on `db_session` with seeded rows (for example a `week` address) and assert kind, `params`, arrows and `choices`; assert `transactions.TimeframeView is timeframes.TimeframeView`. Existing `tests/unit/test_transactions_service.py` passes unedited; `typecheck` passes. |
| 3 | New `tests/integration/test_timeframe_picker.py`: render the macro through `templates.env` (`spend_tracker.web.templating`) with a custom-range `TimeframeView`, another action (for example `/elsewhere`), a stub `href` and hidden pairs including a `None` and an `""`. Assert the form's action and fields, the empty pairs absent, and no `/transactions` in the output. |
| 4 | Existing `tests/integration/test_transactions_routes.py` (picker links, current choice, arrows, range form fields, reversed range), `test_transactions_browser.py`, `test_bulk_routes.py` and `test_hidden_equivalence.py`, all unedited. |
| 5 | `factory/validate test`; `git diff` shows no change to an existing test file. |
| 6 | `factory/validate screens`; review the two Transactions screens against the mockups. |

## Risks

- mypy strict rejects `transactions.TimeframeView` if the import is not the explicit re-export form above.
- A Jinja macro imported with `from` does not see the page's variables, so everything it needs must be an argument or an import inside the macro file. A missed one renders as empty rather than failing; check the week label (uses `date_format`) and the custom range inputs.
- The stylesheet is built from the templates, so run `factory/validate build` before screens (part of `all`).

## Decisions

Each is also in the decision log.

- The macro takes `(timeframe, date_format, href, action, hidden=())`, skips empty hidden pairs and includes the column wrapper. ADR-014 names only the action and hidden fields; each page builds its own addresses.
- `TimeframeView` is re-exported with `import TimeframeView as TimeframeView`, because mypy strict forbids implicit re-export and existing tests use `transactions.TimeframeView`.
- One new unit test and one new rendering test are added, with no existing test edited: the existing ones cover Transactions only, not the reuse this task exists for.
