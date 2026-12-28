"""The acceptance-test driver: Spend Tracker as the user sees it, through HTTP only.

``Site`` wraps a ``TestClient`` (a browser without JavaScript). Every method sends the requests a
person's browser would send (forms with their CSRF token, redirects, HTMX endpoints that also work
as plain forms) and returns what the user sees, parsed into the small dataclasses below. Tests
never touch ORM rows or services.

The methods marked ``pending`` are implemented by the task that delivers the page they drive
(the task names them). Until then they raise ``NotImplementedError``; acceptance tests that use
them stay skipped. The contract in each docstring is fixed: a delivering task may change how a
method works, never what it returns.

Page contract the templates must keep, so this driver can read them (design standard):
dates are rendered as ``<time datetime="YYYY-MM-DD">`` in the account's date format; each
transaction row, preview row and review card carries ``data-testid`` attributes named in the
dataclasses below (``description``, ``merchant``, ``amount``, ``kind``, ``category``, ...).
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
from httpx import Response

from spend_tracker.domain.currencies import default_date_format
from tests.fakes.clock import FakeClock
from tests.support.html import (
    PageElement,
    elements_with_testid,
    elements_with_testids,
    form_by_action,
    form_value,
    form_with_field,
    forms_by_action,
    hidden_fields,
    link_href,
    links,
    rel_href,
    select_options,
    table_rows,
    visible_text,
    whole_forms_by_action,
)

USERNAME = "owner"
PASSWORD = "correct-horse-1234"  # noqa: S105
NEW_PASSWORD = "new-password-123"  # noqa: S105

# Where the edit drawer returns to after a save: every month, so the driver reads every row.
EDIT_RETURN = "/transactions?month=all"

AppFactory = Callable[..., TestClient]


def pending(task: str) -> NotImplementedError:
    return NotImplementedError(f"Implemented by the task that delivers {task}")


@dataclass
class TxRow:
    """One transaction as listed (import preview, transactions list or review page)."""

    description: str = ""
    merchant: str = ""
    amount: str = ""  # as displayed, e.g. "$55.35" or "\u2212$15.00"
    kind: str = ""  # "Purchase", "Refund" or "Repayment"
    category: str = ""
    iso_date: str = ""  # from <time datetime="...">, unambiguous
    date: str = ""  # as displayed, in the account's date format
    id: str = ""  # empty for preview rows
    edited: bool = False
    original: str = ""  # the "original values" text shown for an edited transaction
    note: str = ""
    reasons: list[str] = field(default_factory=list)  # review flag reasons, as displayed


@dataclass
class HideToast:
    """What Review shows after a Hide, and what its Undo would post."""

    text: str
    undo: dict[str, str] = field(default_factory=dict)


@dataclass
class ReviewLoad:
    """One load of the Review list: the cards it brought and the link to the next one."""

    cards: list["ReviewCardView"]
    next_url: str | None
    html: str
    text: str
    to_review: str  # the "To review" count


@dataclass
class DeleteQuestion:
    """A "delete?" question as shown, with what its Delete button would post."""

    text: str
    action: str
    fields: dict[str, list[str]]
    cancel_url: str | None = None


@dataclass
class ListView:
    """The Transactions page at one address: one page of its rows."""

    path: str  # the address, with its query
    html: str
    text: str
    label: str  # the timeframe's label ("November 2026"); empty when there is none
    summary: str  # "6 transactions · spend $93.35"
    rows: list[TxRow] = field(default_factory=list)


@dataclass
class ReviewCardView:
    """One card on the Review page: a single transaction, or a merchant's group (ADR-009)."""

    grouped: bool
    merchant: str
    rows: list[TxRow] = field(default_factory=list)  # as listed on the card
    count: str = ""  # a group's "3 transactions"
    total: str = ""  # a group's total, as displayed


@dataclass
class Preview:
    """The import preview for one upload."""

    text: str = ""
    to_import: list[TxRow] = field(default_factory=list)
    duplicates: list[TxRow] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    date_column: str = ""  # which date column the reader used, as the preview words it
    token: str = ""  # opaque handle for confirm / correction


@dataclass
class Dashboard:
    text: str = ""
    total: str = ""  # "$93.35"
    by_category: dict[str, str] = field(default_factory=dict)
    top_merchants: list[str] = field(default_factory=list)  # best first


@dataclass
class RuleRow:
    source: str  # "Starter" or "Yours"
    keyword: str
    category: str
    matches: int = 0


@dataclass
class CategoryControls:
    can_rename: bool
    can_delete: bool
    reason: str = ""  # why a button is disabled


@dataclass
class ImportRecord:
    id: str
    files: list[str]
    imported: int
    duplicates: int
    text: str = ""


@dataclass
class IncreaseMerchant:
    """A merchant behind a category increase (increment 6, ADR-014)."""

    name: str
    spend: str
    increase: str
    new: str = ""  # "New", or empty


@dataclass
class Recommendation:
    title: str
    text: str
    saving: str = ""  # e.g. "$1,080/year"
    months: list[str] = field(default_factory=list)  # a category increase's months, oldest first
    merchants: list[IncreaseMerchant] = field(default_factory=list)  # largest increase first
    reporting_url: str | None = None  # where "See in Reporting" leads


@dataclass
class ReportBar:
    """One bar of "Spend over time", as the screen reader table lists it."""

    label: str
    values: dict[str, str]  # series name -> amount as displayed
    url: str | None  # where pressing it leads


@dataclass
class ReportLine:
    """One row of the report's Breakdown."""

    name: str
    spend: str
    share: str
    change: str


@dataclass
class ReportMerchant:
    name: str
    spend: str
    count: str  # "4 transactions"


@dataclass
class Mover:
    """One merchant under "What changed"."""

    name: str
    before: str
    now: str
    change: str
    new: str  # "New", or empty
    text: str = ""  # everything the row shows


@dataclass
class ReportPurchase:
    description: str
    amount: str
    category: str
    iso_date: str


@dataclass
class ReportView:
    """The Reporting page at one address."""

    path: str  # the address, with its query
    html: str
    text: str
    label: str  # the timeframe's label; empty when there is none
    total: str
    change: str  # the comparison with the previous timeframe; empty when there is none
    no_comparison: str
    empty: str  # "No spending in this timeframe", or empty
    bars: list[ReportBar] = field(default_factory=list)
    series: list[str] = field(default_factory=list)  # the chart's series, in legend order
    breakdown: list[ReportLine] = field(default_factory=list)
    merchants: list[ReportMerchant] = field(default_factory=list)  # top merchants, best first
    risen: list[Mover] = field(default_factory=list)
    fallen: list[Mover] = field(default_factory=list)
    biggest: list[ReportPurchase] = field(default_factory=list)
    see_all_url: str | None = None
    no_regular_changes: str = ""  # the panel's "No changes in your regular spending", or empty


@dataclass
class Insights:
    text: str = ""
    total_saving: str = ""  # e.g. "$1,764/year"
    recommendations: list[Recommendation] = field(default_factory=list)  # as listed, top first

    def find(self, snippet: str) -> Recommendation:
        """The first recommendation whose text contains ``snippet`` (case-insensitive)."""
        for recommendation in self.recommendations:
            if snippet.lower() in f"{recommendation.title} {recommendation.text}".lower():
                return recommendation
        raise AssertionError(f"No recommendation mentions {snippet!r}")


def _tx_rows(html: str) -> list[TxRow]:
    """The import preview's ``tx-row`` elements, read through their ``data-testid`` attributes."""
    rows: list[TxRow] = []
    for element in elements_with_testid(html, "tx-row"):
        iso_date, shown_date = element.times[0] if element.times else ("", "")
        rows.append(
            TxRow(
                description=element.child_text("description"),
                merchant=element.child_text("merchant"),
                amount=element.child_text("amount"),
                kind=element.child_text("kind"),
                category=element.child_text("category"),
                iso_date=iso_date,
                date=shown_date,
            )
        )
    return rows


def _duplicate_rows(html: str) -> list[TxRow]:
    """The import preview's skipped ``duplicate-row`` elements."""
    rows: list[TxRow] = []
    for element in elements_with_testid(html, "duplicate-row"):
        iso_date, shown_date = element.times[0] if element.times else ("", "")
        rows.append(
            TxRow(
                description=element.child_text("description"),
                amount=element.child_text("amount"),
                iso_date=iso_date,
                date=shown_date,
            )
        )
    return rows


def _listed_rows(html: str) -> list[TxRow]:
    """The transactions list's ``tx-row`` elements (a row's ``data-kind`` and ``data-id``)."""
    rows: list[TxRow] = []
    for element in elements_with_testid(html, "tx-row"):
        iso_date, shown_date = element.times[0] if element.times else ("", "")
        rows.append(
            TxRow(
                description=element.child_text("description"),
                merchant=element.child_text("merchant"),
                amount=element.child_text("amount"),
                kind=element.attrs.get("data-kind", "").title(),
                category=element.child_text("category"),
                iso_date=iso_date,
                date=shown_date,
                id=element.attrs.get("data-id", ""),
                edited=any(child.testid == "edited" for child in element.nested),
                note=element.child_text("note"),
                original=element.child_text("original"),
            )
        )
    return rows


def _review_row(element: PageElement, merchant: str) -> TxRow:
    """One transaction of a review card (a single card, or a group card's row)."""
    iso_date, shown_date = element.times[0] if element.times else ("", "")
    return TxRow(
        description=element.child_text("description"),
        merchant=merchant,
        amount=element.child_text("amount"),
        kind=element.child_text("kind"),
        category=element.child_text("category"),
        iso_date=iso_date,
        date=shown_date,
        id=element.attrs.get("data-id", ""),
        reasons=[child.text for child in element.nested if child.testid == "review-reason"],
    )


def _review_cards(html: str) -> list[ReviewCardView]:
    cards: list[ReviewCardView] = []
    for element in elements_with_testids(html, "review-card", "review-group"):
        merchant = element.child_text("merchant")
        if element.testid == "review-card":
            cards.append(ReviewCardView(False, merchant, [_review_row(element, merchant)]))
            continue
        rows = [
            _review_row(child, merchant)
            for child in element.nested
            if child.testid == "review-group-row"
        ]
        cards.append(
            ReviewCardView(
                True,
                merchant,
                rows,
                count=element.child_text("group-count"),
                total=element.child_text("group-total"),
            )
        )
    return cards


def _group_form(html: str, transaction_id: str) -> dict[str, str] | None:
    """The fields of the group card's form that holds this transaction, if it is on the page."""
    for fields in whole_forms_by_action(html, "/review/group"):
        if transaction_id in fields.get("transaction_ids", "").split("."):
            return fields
    return None


def _testid_text(html: str, testid: str) -> str:
    found = elements_with_testid(html, testid)
    return found[0].text if found else ""


def _movers(html: str, testid: str) -> list[Mover]:
    return [
        Mover(
            name=row.child_text("mover-name"),
            before=row.child_text("mover-before"),
            now=row.child_text("mover-now"),
            change=row.child_text("mover-change"),
            new=row.child_text("mover-new"),
            text=row.text,
        )
        for row in elements_with_testid(html, testid)
    ]


def _purchase(element: PageElement) -> ReportPurchase:
    return ReportPurchase(
        description=element.child_text("description"),
        amount=element.child_text("amount"),
        category=element.child_text("category"),
        iso_date=element.times[0][0] if element.times else "",
    )


def _report_view(response: Response) -> ReportView:
    assert response.status_code == 200, f"Reporting answered {response.status_code}"
    html = response.text
    query = response.url.query.decode()
    table = table_rows(html, "over-time-table")
    series = [cell.text for cell in table[0][1:]] if table else []
    see_all = elements_with_testid(html, "see-all-transactions")
    return ReportView(
        path=response.url.path + (f"?{query}" if query else ""),
        html=html,
        text=visible_text(html),
        label=_testid_text(html, "month-label"),
        total=_testid_text(html, "report-total"),
        change=_testid_text(html, "report-change"),
        no_comparison=_testid_text(html, "report-no-comparison"),
        empty=_testid_text(html, "report-empty"),
        bars=[
            ReportBar(
                label=row[0].text,
                values={name: cell.text for name, cell in zip(series, row[1:], strict=True)},
                url=row[0].href,
            )
            for row in table[1:]
        ],
        series=series,
        breakdown=[
            ReportLine(
                name=row.child_text("breakdown-name"),
                spend=row.child_text("breakdown-spend"),
                share=row.child_text("breakdown-share"),
                change=row.child_text("breakdown-change"),
            )
            for row in elements_with_testid(html, "breakdown-row")
        ],
        merchants=[
            ReportMerchant(
                name=row.child_text("report-merchant-name"),
                spend=row.child_text("report-merchant-spend"),
                count=row.child_text("report-merchant-count"),
            )
            for row in elements_with_testid(html, "report-merchant-row")
        ],
        risen=_movers(html, "mover-up-row"),
        fallen=_movers(html, "mover-down-row"),
        biggest=[_purchase(row) for row in elements_with_testid(html, "biggest-row")],
        see_all_url=see_all[0].attrs.get("href") if see_all else None,
        no_regular_changes=_testid_text(html, "mover-none"),
    )


def read_preview(html: str) -> Preview:
    """What the user sees after uploading: the preview page, or the upload page with its error."""
    date_columns = elements_with_testid(html, "date-column")
    tokens = _hidden_value(html, "preview_id")
    return Preview(
        text=visible_text(html),
        to_import=_tx_rows(html),
        duplicates=_duplicate_rows(html),
        unreadable=[e.text for e in elements_with_testid(html, "unreadable-line")],
        warnings=[e.text for e in elements_with_testid(html, "warning")],
        date_column=date_columns[0].text if date_columns else "",
        token=tokens,
    )


def _hidden_value(html: str, name: str) -> str:
    try:
        return form_value(html, name)
    except AssertionError:
        return ""


class Site:
    """One browser session against one running app."""

    def __init__(
        self, client: TestClient, app_factory: AppFactory, clock: FakeClock, data_dir: Path
    ) -> None:
        self.client = client
        self.app_factory = app_factory
        self.clock = clock
        self.data_dir = data_dir

    # -- plain requests (implemented) -------------------------------------------------------

    def get(self, path: str) -> Response:
        """GET without following redirects, so tests can assert on ``Location``."""
        response: Response = self.client.get(path, follow_redirects=False)
        return response

    def visible_text(self, path: str) -> str:
        """The text of a page after following redirects."""
        return visible_text(self.client.get(path, follow_redirects=True).text)

    @staticmethod
    def text(response: Response) -> str:
        return visible_text(response.text)

    # -- sessions (pending: authentication) -------------------------------------------------

    def create_account(
        self,
        *,
        username: str = USERNAME,
        password: str = PASSWORD,
        confirm: str | None = None,
        currency: str = "AUD",
        date_format: str | None = None,
    ) -> Response:
        """Submit the create-account form (``/setup``); ``confirm`` defaults to ``password``."""
        page = self.client.get("/setup", follow_redirects=False)
        token = form_value(page.text, "csrf_token")
        response: Response = self.client.post(
            "/setup",
            data={
                "csrf_token": token,
                "username": username,
                "password": password,
                "confirm_password": password if confirm is None else confirm,
                "currency": currency,
                "date_format": date_format or default_date_format(currency),
                "date_format_set_by_user": "",
            },
            follow_redirects=False,
        )
        return response

    def login(self, username: str = USERNAME, password: str = PASSWORD) -> Response:
        """Submit the login form; the response is not followed."""
        page = self.client.get("/login", follow_redirects=False)
        token = form_value(page.text, "csrf_token")
        response: Response = self.client.post(
            "/login",
            data={"csrf_token": token, "username": username, "password": password},
            follow_redirects=False,
        )
        return response

    def logout(self) -> Response:
        """Press Log out on the dashboard (the token comes from the page, as in a browser)."""
        page = self.client.get("/dashboard", follow_redirects=False)
        token = form_value(page.text, "csrf_token")
        response: Response = self.client.post(
            "/logout", data={"csrf_token": token}, follow_redirects=False
        )
        return response

    def start(self, *, currency: str = "AUD", date_format: str | None = None) -> None:
        """Create the account, then log in."""
        self.create_account(currency=currency, date_format=date_format)
        self.login()

    def change_password(self, current: str, new: str, confirm: str | None = None) -> Response:
        """Submit Settings' Change password form; ``confirm`` defaults to ``new``. Not followed."""
        page = self.client.get("/settings", follow_redirects=False)
        response: Response = self.client.post(
            "/settings/password",
            data={
                "csrf_token": form_value(page.text, "csrf_token"),
                "current_password": current,
                "new_password": new,
                "confirm_new_password": new if confirm is None else confirm,
            },
            follow_redirects=False,
        )
        return response

    def settings(self) -> dict[str, str]:
        """The Settings form's current values: ``currency`` and ``date_format``."""
        html = self.client.get("/settings", follow_redirects=False).text
        return {
            name: next(value for value, _, selected in select_options(html, name) if selected)
            for name in ("currency", "date_format")
        }

    def update_settings(
        self, *, currency: str | None = None, date_format: str | None = None
    ) -> Response:
        """Save Settings' Display form; a value left as None keeps what the form shows."""
        page = self.client.get("/settings", follow_redirects=False)
        current = self.settings()
        response: Response = self.client.post(
            "/settings",
            data={
                "csrf_token": form_value(page.text, "csrf_token"),
                "currency": currency or current["currency"],
                "date_format": date_format or current["date_format"],
                "date_format_set_by_user": form_value(page.text, "date_format_set_by_user"),
            },
            follow_redirects=False,
        )
        return response

    def second_session(self) -> "Site":
        """Another browser (its own cookies) on the same running app."""
        app = self.client.app
        other = TestClient(app)
        return Site(other, self.app_factory, self.clock, self.data_dir)

    def restart(self) -> "Site":
        """Stop and start the app on the same data directory; the browser keeps its cookies."""
        restarted = self.app_factory(clock=self.clock)
        restarted.cookies.update(self.client.cookies)
        return Site(restarted, self.app_factory, self.clock, self.data_dir)

    def run_as(self, version: str) -> "Site":
        """Run the app as ``version`` on the same data directory; the browser keeps its cookies
        (ADR-015; the ``app_factory`` fixture passes ``version`` through from T055)."""
        upgraded = self.app_factory(clock=self.clock, version=version)
        upgraded.cookies.update(self.client.cookies)
        return Site(upgraded, self.app_factory, self.clock, self.data_dir)

    def link_target(self, path: str, link_text: str) -> str | None:
        """The ``href`` of the link with this text on a page, or None."""
        return link_href(self.client.get(path, follow_redirects=False).text, link_text)

    # -- import (pending: Feature 2 and 3) ------------------------------------------------

    def upload(self, *files: Path) -> Preview:
        """Upload statement PDFs (one multipart request) and read the preview."""
        page = self.client.get("/import", follow_redirects=False)
        token = form_value(page.text, "csrf_token")
        response: Response = self.client.post(
            "/import",
            data={"csrf_token": token},
            files=[("files", (path.name, path.read_bytes(), "application/pdf")) for path in files],
            follow_redirects=True,
        )
        return read_preview(response.text)

    def confirm(self, preview: Preview) -> str:
        """Press the Import button; returns the text of the done page."""
        page = self.client.get(f"/import/preview/{preview.token}", follow_redirects=False)
        response: Response = self.client.post(
            "/import/confirm",
            data={
                "csrf_token": form_value(page.text, "csrf_token"),
                "preview_id": form_value(page.text, "preview_id"),
            },
            follow_redirects=True,
        )
        return visible_text(response.text)

    def swap_date_column(self, preview: Preview) -> Preview:
        """Column check: switch to the other date column and re-read the preview."""
        page = self.client.get(f"/import/preview/{preview.token}", follow_redirects=False)
        form = form_with_field(page.text, "correction", "swap_date")
        response: Response = self.client.post("/import/correct", data=form, follow_redirects=True)
        return read_preview(response.text)

    def import_history(self) -> list[ImportRecord]:
        """Every import as Import history lists it, newest first."""
        response = self.client.get("/import/history", follow_redirects=False)
        assert response.status_code == 200
        return [
            ImportRecord(
                id=row.attrs["data-import-id"],
                files=[file.text for file in row.nested if file.testid == "import-file"],
                imported=int(row.child_text("imported-count").replace(",", "")),
                duplicates=int(row.child_text("duplicate-count").replace(",", "")),
                text=row.text,
            )
            for row in elements_with_testid(response.text, "import-row")
        ]

    def delete_import(self, record: ImportRecord) -> str:
        """Confirm "Delete this import"; returns the page text afterwards."""
        path = f"/import/history/{record.id}/delete"
        page = self.client.get(path, follow_redirects=False)
        assert page.status_code == 200
        response: Response = self.client.post(
            path, data={"csrf_token": form_value(page.text, "csrf_token")}, follow_redirects=True
        )
        return visible_text(response.text)

    # -- transactions (pending: Feature 4, 6, 8) ------------------------------------------

    def transactions(
        self, month: str | None = None, *, search: str | None = None, category: str | None = None
    ) -> list[TxRow]:
        """The transactions list (``month`` is ``YYYY-MM``; None means every month)."""
        params = {"month": month or "all"}
        if search:
            params["q"] = search
        if category:
            page = self.client.get("/transactions?month=all", follow_redirects=False).text
            options = {label: value for value, label, _ in select_options(page, "category")}
            params["category"] = options[category]
        rows: list[TxRow] = []
        response = self.client.get("/transactions", params=params, follow_redirects=False)
        while True:
            rows.extend(_listed_rows(response.text))
            next_page = rel_href(response.text, "next")
            if next_page is None:
                return rows
            response = self.client.get(next_page, follow_redirects=False)

    def edit_transaction(
        self,
        row: TxRow,
        *,
        category: str | None = None,
        just_this_once: bool = False,
        date_: date | None = None,
        amount: str | None = None,
        kind: str | None = None,
        merchant: str | None = None,
        rename_all: bool | None = None,
        note: str | None = None,
    ) -> str:
        """Save the edit drawer; returns the page text. ``rename_all`` answers the merchant
        rename question (Yes / Just this transaction) and is required with ``merchant``.

        Every field starts as the drawer shows it; the arguments override what they name (``date_``
        as a date, ``amount`` as typed, ``kind`` as the type's label). The rule offer stays ticked
        (its keyword is the merchant, as the drawer pre-fills it) unless ``just_this_once``."""
        if merchant is not None and rename_all is None:
            raise AssertionError("Changing the merchant needs rename_all (the question's answer)")
        data = self.edit_form_data(
            row,
            category=category,
            date_=date_,
            amount=amount,
            kind=kind,
            merchant=merchant,
            note=note,
        )
        if not just_this_once:
            data["remember_rule"] = "on"
        if merchant is not None:
            data["rename"] = "all" if rename_all else "one"
        response: Response = self.client.post(
            f"/transactions/{row.id}/edit", data=data, follow_redirects=True
        )
        return visible_text(response.text)

    def edit_form_data(
        self,
        row: TxRow,
        *,
        category: str | None = None,
        date_: date | None = None,
        amount: str | None = None,
        kind: str | None = None,
        merchant: str | None = None,
        note: str | None = None,
    ) -> dict[str, str]:
        """The edit drawer's fields as a browser would post them, with the given overrides."""
        page = self.client.get(
            f"/transactions/{row.id}/edit", params={"next": EDIT_RETURN}, follow_redirects=False
        )
        assert page.status_code == 200, f"No edit drawer for transaction {row.id}"
        html = page.text
        options = select_options(html, "category_id")
        by_label = {label: value for value, label, _ in options}
        current = next(value for value, _, selected in options if selected)
        types = select_options(html, "type")
        kind_by_label = {label: value for value, label, _ in types}
        current_kind = next(value for value, _, selected in types if selected)
        data = {
            "csrf_token": form_value(html, "csrf_token"),
            "next": form_value(html, "next"),
            "details_included": "1",
            "date": date_.isoformat() if date_ else form_value(html, "date"),
            "amount": amount if amount is not None else form_value(html, "amount"),
            "type": kind_by_label[kind] if kind else current_kind,
            "merchant": merchant if merchant is not None else form_value(html, "merchant"),
            "category_id": by_label[category] if category else current,
            "rule_keyword": form_value(html, "rule_keyword"),
        }
        if note is not None:
            data["note"] = note
        return data

    def rename_merchant_prompt(self, row: TxRow, new_name: str) -> str:
        """The question asked when a merchant name is changed (nothing is saved yet)."""
        data = self.edit_form_data(row, merchant=new_name)
        response: Response = self.client.post(
            f"/transactions/{row.id}/edit", data=data, follow_redirects=True
        )
        assert response.status_code == 200, f"Rename answered {response.status_code}"
        return visible_text(response.text)

    def delete_transaction(self, row: TxRow) -> str:
        """Open the delete question and confirm it; returns the page text afterwards."""
        page = self.client.get(
            f"/transactions/{row.id}/delete", params={"next": EDIT_RETURN}, follow_redirects=False
        )
        assert page.status_code == 200, f"No delete question for transaction {row.id}"
        response: Response = self.client.post(
            f"/transactions/{row.id}/delete",
            data={
                "csrf_token": form_value(page.text, "csrf_token"),
                "next": form_value(page.text, "next"),
            },
            follow_redirects=True,
        )
        return visible_text(response.text)

    def dashboard(self, month: str | None = None) -> Dashboard:
        """The dashboard for ``month`` (``YYYY-MM``; None means the latest month with data).

        ``by_category`` maps each category-table row's name to its spend as displayed, and
        ``top_merchants`` lists the merchant names best first. Delivered by T010."""
        params = {"month": month} if month else None
        response = self.client.get("/dashboard", params=params, follow_redirects=False)
        assert response.status_code == 200, f"Dashboard answered {response.status_code}"
        html = response.text
        totals = elements_with_testid(html, "total")
        return Dashboard(
            text=visible_text(html),
            total=totals[0].text if totals else "",
            by_category={
                row.child_text("category-name"): row.child_text("category-spend")
                for row in elements_with_testid(html, "category-row")
            },
            top_merchants=[
                row.child_text("merchant-name")
                for row in elements_with_testid(html, "merchant-row")
            ],
        )

    # -- categories and rules (Feature 4; delivered by T009 and T011) ------------------------

    def categories(self) -> list[str]:
        """Category names in their order on the Categories & Rules page."""
        html = self.client.get("/categories", follow_redirects=False).text
        return [element.text for element in elements_with_testid(html, "category-name")]

    def category_options(self) -> list[str]:
        """The names offered by the category picker in the transaction edit drawer.

        The drawer belongs to a transaction, so this opens the newest one that can be edited.
        With nothing imported yet there is no drawer, so it reads the other picker that offers
        every category: the delete question's "move to" list, which leaves out only the category
        being deleted (put back here, in page order)."""
        rows = [row for row in self.transactions() if row.kind != "Repayment"]
        if rows:
            page = self.client.get(f"/transactions/{rows[0].id}/edit", follow_redirects=False)
            return [label for _, label, _ in select_options(page.text, "category_id")]
        order = self.categories()
        probe = order[0]
        question = self.client.get(
            f"/categories/{self._category_row(probe).attrs['data-category-id']}/delete",
            follow_redirects=False,
        )
        offered = {label for _, label, _ in select_options(question.text, "move_to")} | {probe}
        return [name for name in order if name in offered]

    def _categories_page(self) -> str:
        response = self.client.get("/categories", follow_redirects=False)
        assert response.status_code == 200, f"Categories page answered {response.status_code}"
        return str(response.text)

    def _category_row(self, name: str) -> PageElement:
        for row in elements_with_testid(self._categories_page(), "category-row"):
            if row.child_text("category-name") == name:
                return row
        raise AssertionError(f"No category called {name!r} on the page")

    def category_colours(self) -> dict[str, str]:
        """Each category's colour class (``cat-N``) as the Categories & Rules page shows it."""
        return {
            row.child_text("category-name"): row.attrs["data-colour"]
            for row in elements_with_testid(self._categories_page(), "category-row")
        }

    def add_category(self, name: str) -> str:
        """Type a name in the new-category field and press Add; returns the page text afterwards
        (on a refusal it carries the message). The colour is left to the pre-chosen one."""
        token = form_value(self._categories_page(), "csrf_token")
        response: Response = self.client.post(
            "/categories", data={"csrf_token": token, "name": name}, follow_redirects=True
        )
        return visible_text(response.text)

    def rename_category(self, old: str, new: str) -> str:
        """Open Edit for a category, type the new name (keeping its colour) and Save; returns
        the page text afterwards."""
        category_id = self._category_row(old).attrs["data-category-id"]
        page = self.client.get(f"/categories/{category_id}/edit", follow_redirects=False)
        assert page.status_code == 200, f"No edit page for {old!r}"
        colour = self.category_colours()[old].removeprefix("cat-")
        response: Response = self.client.post(
            f"/categories/{category_id}/edit",
            data={
                "csrf_token": form_value(page.text, "csrf_token"),
                "next": form_value(page.text, "next"),
                "name": new,
                "colour_index": colour,
            },
            follow_redirects=True,
        )
        return visible_text(response.text)

    def delete_category_prompt(self, name: str) -> str:
        """The question asked before deleting, e.g. ``Move 5 transactions and 1 rule ...``."""
        category_id = self._category_row(name).attrs["data-category-id"]
        return self.visible_text(f"/categories/{category_id}/delete")

    def delete_category(self, name: str, *, move_to: str = "Other") -> str:
        """Confirm the delete question, choosing where everything moves; returns the page text."""
        category_id = self._category_row(name).attrs["data-category-id"]
        page = self.client.get(f"/categories/{category_id}/delete", follow_redirects=False)
        assert page.status_code == 200, f"No delete question for {name!r}"
        targets = {label: value for value, label, _ in select_options(page.text, "move_to")}
        response: Response = self.client.post(
            f"/categories/{category_id}/delete",
            data={
                "csrf_token": form_value(page.text, "csrf_token"),
                "next": form_value(page.text, "next"),
                "move_to": targets[move_to],
            },
            follow_redirects=True,
        )
        return visible_text(response.text)

    def category_controls(self, name: str) -> CategoryControls:
        """Whether the category's Edit and Delete controls work, and the reason shown if not."""
        row = self._category_row(name)
        controls = {child.testid: child for child in row.nested}
        return CategoryControls(
            can_rename="disabled" not in controls["category-edit"].attrs,
            can_delete="disabled" not in controls["category-delete"].attrs,
            reason=row.child_text("category-reason"),
        )

    def rules(self) -> list[RuleRow]:
        """Starter and learned rules as listed on the Categories & Rules page."""
        rows: list[RuleRow] = []
        response = self.client.get("/categories?source=all", follow_redirects=False)
        while True:
            for element in elements_with_testid(response.text, "rule-row"):
                matches = element.child_text("rule-matches")
                rows.append(
                    RuleRow(
                        source=element.child_text("rule-source"),
                        keyword=element.child_text("rule-keyword"),
                        category=element.child_text("rule-category"),
                        matches=int(matches.replace(",", "")) if matches else 0,
                    )
                )
            next_page = rel_href(response.text, "next")
            if next_page is None:
                return rows
            response = self.client.get(next_page, follow_redirects=False)

    # -- review and insights (pending: Feature 5 and 7) -------------------------------------

    def review_items(self) -> list[TxRow]:
        """Flagged, unreviewed transactions with their reasons."""
        rows: list[TxRow] = []
        response = self.client.get("/review", follow_redirects=False)
        while True:
            assert response.status_code == 200, f"Review answered {response.status_code}"
            rows.extend(row for card in _review_cards(response.text) for row in card.rows)
            next_page = rel_href(response.text, "next")
            if next_page is None:
                return rows
            response = self.client.get(next_page, follow_redirects=False)

    def review_pages(self) -> list[list[ReviewCardView]]:
        """The Review list page by page, each page's cards in order. Delivered by T035."""
        pages: list[list[ReviewCardView]] = []
        response = self.client.get("/review", follow_redirects=False)
        while True:
            assert response.status_code == 200, f"Review answered {response.status_code}"
            pages.append(_review_cards(response.text))
            next_page = rel_href(response.text, "next")
            if next_page is None:
                return pages
            response = self.client.get(next_page, follow_redirects=False)

    def review_mark_reviewed_and_undo(self, row: TxRow, *, category: str | None = None) -> str:
        """On the group card holding ``row``, optionally choose a category, press Mark reviewed,
        then press Undo on the toast; returns the review page text afterwards.

        The save is sent as the page's script sends it (the toast only exists then).
        Delivered by T036."""
        response = self.client.get("/review", follow_redirects=False)
        while True:
            assert response.status_code == 200, f"Review answered {response.status_code}"
            fields = _group_form(response.text, row.id)
            if fields is not None:
                break
            next_page = rel_href(response.text, "next")
            assert next_page is not None, f"No group card holds transaction {row.id}"
            response = self.client.get(next_page, follow_redirects=False)
        if category:
            options = select_options(response.text, "category_id")
            fields["category_id"] = {label: value for value, label, _ in options}[category]
        saved: Response = self.client.post(
            "/review/group",
            data={**fields, "reviewed": "1"},
            headers={"HX-Request": "true"},
            follow_redirects=False,
        )
        assert saved.status_code == 200, f"Saving the group answered {saved.status_code}"
        undo = form_by_action(saved.text, "/review/group/undo")
        undone: Response = self.client.post("/review/group/undo", data=undo, follow_redirects=True)
        assert undone.status_code == 200, f"Undo answered {undone.status_code}"
        return visible_text(undone.text)

    def review_count(self) -> int:
        """The unreviewed count shown in the navigation (0 when no badge is shown)."""
        html = self.client.get("/dashboard", follow_redirects=False).text
        badges = elements_with_testid(html, "review-count")
        return int(badges[0].text) if badges else 0

    def review_update(
        self,
        row: TxRow,
        *,
        category: str | None = None,
        note: str | None = None,
        reviewed: bool = False,
        just_this_once: bool = False,
    ) -> str:
        """Fill in a review card and press its button; returns the review page text afterwards.

        Every field starts as the card's own form shows it (the CSRF token, the chosen category,
        the note and the rule offer's keyword, which is the merchant); the arguments override what
        they name. ``category`` is a name. The rule offer stays ticked unless ``just_this_once``.
        ``reviewed`` presses Mark reviewed; without it only the note is saved (and a changed
        category, which the page also marks reviewed). The page is that of the first listing that
        carries the card."""
        action = f"/review/{row.id}"
        response = self.client.get("/review", follow_redirects=False)
        while True:
            assert response.status_code == 200, f"Review answered {response.status_code}"
            if f'action="{action}"' in response.text:
                fields = form_by_action(response.text, action)
                break
            group = _group_form(response.text, row.id)
            if group is not None:
                action, fields = "/review/group", group
                break
            next_page = rel_href(response.text, "next")
            assert next_page is not None, f"No review card for transaction {row.id}"
            response = self.client.get(next_page, follow_redirects=False)
        html = response.text
        by_label = {label: value for value, label, _ in select_options(html, "category_id")}
        data = {
            "csrf_token": fields["csrf_token"],
            "note_included": fields["note_included"],
            "page": fields["page"],
            "category_id": by_label[category] if category else fields["category_id"],
            "note": note if note is not None else fields["note"],
            "rule_keyword": fields["rule_keyword"],
        }
        if "transaction_ids" in fields:
            data["transaction_ids"] = fields["transaction_ids"]
        if not just_this_once and "remember_rule" in fields:
            data["remember_rule"] = fields["remember_rule"]
        if reviewed:
            data["reviewed"] = "1"
        posted: Response = self.client.post(action, data=data, follow_redirects=True)
        return visible_text(posted.text)

    # -- hidden transactions (increment 4, ADR-011; pages delivered by T040 to T042) ---------

    def hide_from_drawer(self, row: TxRow) -> str:
        """Open the edit drawer and press Hide; returns the page text afterwards. Delivered by
        T040."""
        page = self.client.get(
            f"/transactions/{row.id}/edit", params={"next": EDIT_RETURN}, follow_redirects=False
        )
        assert page.status_code == 200, f"No edit drawer for transaction {row.id}"
        action = f"/transactions/{row.id}/hide"
        response: Response = self.client.post(
            action, data=form_by_action(page.text, action), follow_redirects=True
        )
        assert response.status_code == 200, f"Hiding answered {response.status_code}"
        return visible_text(response.text)

    def review_hide(self, row: TxRow) -> HideToast:
        """Press Hide for this one transaction on Review (a single card, or a group card's row),
        as the page's script sends it. Delivered by T041."""
        return self._press_review_hide(row, whole_group=False)

    def review_hide_all(self, row: TxRow) -> HideToast:
        """Press Hide all on the group card holding ``row``. Delivered by T041."""
        return self._press_review_hide(row, whole_group=True)

    def _press_review_hide(self, row: TxRow, *, whole_group: bool) -> HideToast:
        response = self.client.get("/review", follow_redirects=False)
        while True:
            assert response.status_code == 200, f"Review answered {response.status_code}"
            for fields in forms_by_action(response.text, "/review/hide"):
                ids = fields.get("transaction_ids", "").split(".")
                wanted = len(ids) > 1 and row.id in ids if whole_group else ids == [row.id]
                if wanted:
                    posted: Response = self.client.post(
                        "/review/hide",
                        data=fields,
                        headers={"HX-Request": "true"},
                        follow_redirects=False,
                    )
                    assert posted.status_code == 200, f"Hiding answered {posted.status_code}"
                    return HideToast(
                        visible_text(posted.text),
                        form_by_action(posted.text, "/review/hide/undo"),
                    )
            next_page = rel_href(response.text, "next")
            assert next_page is not None, f"No Hide button for transaction {row.id}"
            response = self.client.get(next_page, follow_redirects=False)

    def review_hide_undo(self, toast: HideToast) -> str:
        """Press Undo on a Hide toast; returns the review page text afterwards. Delivered by
        T041."""
        response: Response = self.client.post(
            "/review/hide/undo", data=toast.undo, follow_redirects=True
        )
        assert response.status_code == 200, f"Undo answered {response.status_code}"
        return visible_text(response.text)

    def hidden_transactions(self) -> list[TxRow]:
        """The "Show hidden" view, every page, in order (``hidden-row`` elements). Delivered by
        T042."""
        rows: list[TxRow] = []
        response = self.client.get("/transactions/hidden", follow_redirects=False)
        while True:
            assert response.status_code == 200, f"Hidden view answered {response.status_code}"
            for element in elements_with_testid(response.text, "hidden-row"):
                iso_date, shown_date = element.times[0] if element.times else ("", "")
                rows.append(
                    TxRow(
                        description=element.child_text("description"),
                        amount=element.child_text("amount"),
                        category=element.child_text("category"),
                        iso_date=iso_date,
                        date=shown_date,
                        id=element.attrs.get("data-id", ""),
                    )
                )
            next_page = rel_href(response.text, "next")
            if next_page is None:
                return rows
            response = self.client.get(next_page, follow_redirects=False)

    def unhide(self, row: TxRow) -> str:
        """Press Unhide on a row of the "Show hidden" view; returns the page text afterwards.
        Delivered by T042."""
        action = f"/transactions/{row.id}/unhide"
        response = self.client.get("/transactions/hidden", follow_redirects=False)
        while f'action="{action}"' not in response.text:
            next_page = rel_href(response.text, "next")
            assert next_page is not None, f"No Unhide button for transaction {row.id}"
            response = self.client.get(next_page, follow_redirects=False)
        posted: Response = self.client.post(
            action, data=form_by_action(response.text, action), follow_redirects=True
        )
        assert posted.status_code == 200, f"Unhiding answered {posted.status_code}"
        return visible_text(posted.text)

    def list_summary(self, month: str) -> str:
        """The transactions list's "N transactions · spend $X" line for ``month``."""
        response = self.client.get("/transactions", params={"month": month}, follow_redirects=False)
        [summary] = elements_with_testid(response.text, "summary")
        return summary.text

    def export_csv(self) -> str:
        """The file Settings' export button downloads."""
        response = self.client.get("/settings/export.csv", follow_redirects=False)
        assert response.status_code == 200, f"Export answered {response.status_code}"
        return str(response.text)

    def import_done_spend(self, record: ImportRecord) -> str:
        """The "added to your spending" figure when an import's done page is opened again."""
        response = self.client.get(f"/import/done/{record.id}", follow_redirects=False)
        assert response.status_code == 200, f"Import done answered {response.status_code}"
        [spend] = elements_with_testid(response.text, "spend-added")
        return spend.text

    # -- continuous Review and delete (increment 5, ADR-012; delivered by T043 and T044) -----

    def review_load(self, path: str = "/review") -> ReviewLoad:
        """One load of the Review list, as opened or as its "next" link gives it."""
        response = self.client.get(path, follow_redirects=False)
        assert response.status_code == 200, f"Review answered {response.status_code}"
        counts = elements_with_testid(response.text, "to-review-count")
        return ReviewLoad(
            cards=_review_cards(response.text),
            next_url=rel_href(response.text, "next"),
            html=response.text,
            text=visible_text(response.text),
            to_review=counts[0].text if counts else "",
        )

    def review_ask_delete(self, row: TxRow) -> DeleteQuestion:
        """Press Delete for this one transaction (a single card, or a group card's row). Nothing
        is deleted until ``review_confirm_delete``."""
        return self._ask_review_delete(row, whole_group=False)

    def review_ask_delete_all(self, row: TxRow) -> DeleteQuestion:
        """Press Delete all on the group card holding ``row``."""
        return self._ask_review_delete(row, whole_group=True)

    def _ask_review_delete(self, row: TxRow, *, whole_group: bool) -> DeleteQuestion:
        response = self.client.get("/review", follow_redirects=False)
        while True:
            assert response.status_code == 200, f"Review answered {response.status_code}"
            for fields in forms_by_action(response.text, "/review/delete/ask"):
                ids = fields.get("transaction_ids", "").split(".")
                wanted = len(ids) > 1 and row.id in ids if whole_group else ids == [row.id]
                if wanted:
                    asked: Response = self.client.post(
                        "/review/delete/ask", data=fields, follow_redirects=False
                    )
                    assert asked.status_code == 200, f"Asking answered {asked.status_code}"
                    return DeleteQuestion(
                        text=visible_text(asked.text),
                        action="/review/delete",
                        fields=hidden_fields(asked.text, action="/review/delete"),
                        cancel_url=link_href(asked.text, "Cancel"),
                    )
            next_page = rel_href(response.text, "next")
            assert next_page is not None, f"No Delete button for transaction {row.id}"
            response = self.client.get(next_page, follow_redirects=False)

    def review_confirm_delete(self, question: DeleteQuestion) -> str:
        """Press Delete in the question, as the page's script sends it; returns the text of the
        answer (the toast and the cards that changed)."""
        response: Response = self.client.post(
            question.action,
            data=question.fields,
            headers={"HX-Request": "true"},
            follow_redirects=False,
        )
        assert response.status_code == 200, f"Deleting answered {response.status_code}"
        return visible_text(response.text)

    # -- timeframes, row delete and bulk changes (increment 5, ADR-013; T045 to T047) --------

    def list_view(self, path: str = "/transactions") -> ListView:
        """The Transactions page at ``path`` (``/transactions`` is what the menu opens)."""
        response = self.client.get(path, follow_redirects=True)
        assert response.status_code == 200, f"Transactions answered {response.status_code}"
        return self._list_view(response)

    def _list_view(self, response: Response) -> ListView:
        html = response.text
        query = response.url.query.decode()
        labels = elements_with_testid(html, "month-label")
        summaries = elements_with_testid(html, "summary")
        return ListView(
            path=response.url.path + (f"?{query}" if query else ""),
            html=html,
            text=visible_text(html),
            label=labels[0].text if labels else "",
            summary=summaries[0].text if summaries else "",
            rows=_listed_rows(html),
        )

    def choose_timeframe(self, view: ListView, name: str) -> ListView:
        """Press Week, Month, Year, All time or Custom range in the timeframe picker."""
        [picker] = elements_with_testid(view.html, "timeframe-picker")
        href = link_href(view.html, name)
        assert href is not None, f"No {name!r} choice in the picker: {picker.text}"
        return self.list_view(href)

    def timeframe_arrow(self, view: ListView, direction: str) -> str | None:
        """Where the ``prev`` or ``next`` arrow leads, or None when it is disabled or absent."""
        arrows = elements_with_testid(view.html, f"month-{direction}")
        return arrows[0].attrs.get("href") if arrows else None

    def custom_range(self, view: ListView, start: str, end: str) -> ListView:
        """Type From and To (ISO dates, as a date input sends them) and submit the form."""
        [fields] = [f for f in forms_by_action(view.html, "/transactions") if "from" in f]
        response: Response = self.client.get(
            "/transactions", params={**fields, "from": start, "to": end}, follow_redirects=True
        )
        assert response.status_code == 200, f"Transactions answered {response.status_code}"
        return self._list_view(response)

    def ask_row_delete(self, view: ListView, row: TxRow) -> DeleteQuestion:
        """Press the delete button on a row of the list."""
        [element] = [
            e for e in elements_with_testid(view.html, "tx-row") if e.attrs.get("data-id") == row.id
        ]
        [button] = [child for child in element.nested if child.testid == "row-delete"]
        page = self.client.get(button.attrs["href"], follow_redirects=False)
        assert page.status_code == 200, f"No delete question for transaction {row.id}"
        action = f"/transactions/{row.id}/delete"
        return DeleteQuestion(
            text=visible_text(page.text),
            action=action,
            fields=hidden_fields(page.text, action=action),
            cancel_url=link_href(page.text, "Cancel"),
        )

    def confirm_delete(self, question: DeleteQuestion) -> ListView:
        """Press Delete in a row's or a selection's question; returns the list it lands on."""
        response: Response = self.client.post(
            question.action, data=question.fields, follow_redirects=True
        )
        assert response.status_code == 200, f"Deleting answered {response.status_code}"
        return self._list_view(response)

    def _selection(self, view: ListView, rows: list[TxRow]) -> dict[str, list[str]]:
        """What the list's bulk form posts with these rows ticked."""
        fields = hidden_fields(view.html, form_id="bulk-form")
        return {**fields, "ids": [row.id for row in rows]}

    def bulk_apply(self, view: ListView, rows: list[TxRow], category: str) -> ListView:
        """Tick ``rows``, choose ``category`` in the bulk bar and press Apply."""
        options = {label: value for value, label, _ in select_options(view.html, "bulk_category")}
        response: Response = self.client.post(
            "/transactions/bulk-category",
            data={**self._selection(view, rows), "bulk_category": options[category]},
            follow_redirects=True,
        )
        assert response.status_code == 200, f"Apply answered {response.status_code}"
        return self._list_view(response)

    def bulk_ask_delete(self, view: ListView, rows: list[TxRow]) -> DeleteQuestion:
        """Tick ``rows`` and press Delete in the bulk bar."""
        asked: Response = self.client.post(
            "/transactions/bulk-delete/ask",
            data=self._selection(view, rows),
            follow_redirects=False,
        )
        assert asked.status_code == 200, f"Asking answered {asked.status_code}"
        action = "/transactions/bulk-delete"
        return DeleteQuestion(
            text=visible_text(asked.text),
            action=action,
            fields=hidden_fields(asked.text, action=action),
            cancel_url=link_href(asked.text, "Cancel"),
        )

    # -- reporting (increment 6, ADR-014; delivered by T050 to T053) --------------------------

    def report(self, path: str = "/reporting") -> ReportView:
        """The Reporting page at ``path`` (``/reporting`` is what the menu opens)."""
        return _report_view(self.client.get(path, follow_redirects=True))

    def report_timeframe(self, view: ReportView, name: str) -> ReportView:
        """Press Week, Month, Year, All time or Custom range in the timeframe picker."""
        href = link_href(view.html, name)
        assert href is not None, f"No {name!r} choice on the report"
        return self.report(href)

    def report_step(self, view: ReportView, direction: str) -> ReportView:
        """Press the ``prev`` or ``next`` arrow."""
        arrows = elements_with_testid(view.html, f"month-{direction}")
        href = arrows[0].attrs.get("href") if arrows else None
        assert href is not None, f"The {direction} arrow is disabled at {view.label}"
        return self.report(href)

    def report_range(self, view: ReportView, start: str, end: str) -> ReportView:
        """Type From and To (ISO dates, as a date input sends them) and submit the range form."""
        [fields] = [f for f in forms_by_action(view.html, "/reporting") if "shown_from" in f]
        response: Response = self.client.get(
            "/reporting", params={**fields, "from": start, "to": end}, follow_redirects=True
        )
        return _report_view(response)

    def report_category(self, view: ReportView, name: str) -> ReportView:
        """Choose ``name`` in the category picker (the form ``category-form``)."""
        options = {label: value for value, label, _ in select_options(view.html, "category")}
        hidden = hidden_fields(view.html, form_id="category-form")
        params = {key: values[0] for key, values in hidden.items()}
        response: Response = self.client.get(
            "/reporting", params={**params, "category": options[name]}, follow_redirects=True
        )
        return _report_view(response)

    def report_choose_from_breakdown(self, view: ReportView, name: str) -> ReportView:
        """Press a category's name in the Breakdown."""
        hrefs = [href for text, href in links(view.html) if text == name and "category=" in href]
        assert hrefs, f"{name!r} is not a link to its category"
        return self.report(hrefs[0])

    def report_open_merchant(self, view: ReportView, name: str) -> list[ReportPurchase]:
        """Open a top merchant without JavaScript: follow its ``open=<rank>`` link."""
        rank = [merchant.name for merchant in view.merchants].index(name) + 1
        hrefs = [
            href
            for _, href in links(view.html)
            if f"open={rank}" in href.partition("?")[2].split("&")
        ]
        assert hrefs, f"No link opens {name!r}"
        opened = self.report(hrefs[0])
        row = elements_with_testid(opened.html, "report-merchant-row")[rank - 1]
        return [_purchase(each) for each in row.nested if each.testid == "report-transaction-row"]

    # -- insights ---------------------------------------------------------------------------

    def insights(self, month: str | None = None) -> Insights:
        """The Insights page for ``month`` (``YYYY-MM``; None means the latest month with data).

        ``recommendations`` are listed top first; each one's ``text`` is the whole recommendation
        element, which includes the list of transactions behind it. Delivered by T020."""
        params = {"month": month} if month else None
        response = self.client.get("/insights", params=params, follow_redirects=False)
        assert response.status_code == 200, f"Insights answered {response.status_code}"
        html = response.text
        totals = elements_with_testid(html, "insights-total")
        return Insights(
            text=visible_text(html),
            total_saving=totals[0].text if totals else "",
            recommendations=[
                Recommendation(
                    title=element.child_text("recommendation-title"),
                    text=element.text,
                    saving=element.child_text("recommendation-saving"),
                    months=[c.text for c in element.nested if c.testid == "insight-month"],
                    merchants=[
                        IncreaseMerchant(
                            name=row.child_text("insight-merchant-name"),
                            spend=row.child_text("insight-merchant-spend"),
                            increase=row.child_text("insight-merchant-increase"),
                            new=row.child_text("insight-merchant-new"),
                        )
                        for row in element.nested
                        if row.testid == "insight-merchant-row"
                    ],
                    reporting_url=next(
                        (
                            c.attrs.get("href")
                            for c in element.nested
                            if c.testid == "see-in-reporting"
                        ),
                        None,
                    ),
                )
                for element in elements_with_testid(html, "recommendation")
            ],
        )

    def dismiss_subscription(self, merchant: str, month: str | None = None) -> str:
        """Press "Not relevant" on a subscription's row of the Recurring payments card; returns
        the Insights page text afterwards. ``merchant`` matches the start of the row's merchant,
        ignoring case. Delivered by T024."""
        params = {"month": month} if month else None
        page = self.client.get("/insights", params=params, follow_redirects=False)
        assert page.status_code == 200, f"Insights answered {page.status_code}"
        wanted = merchant.upper()
        rows = [
            row
            for row in elements_with_testid(page.text, "subscription-row")
            if row.child_text("subscription-merchant").upper().startswith(wanted)
        ]
        assert rows, f"No recurring payment starting with {merchant!r}"
        row = rows[0]
        assert any(child.testid == "dismiss-recommendation" for child in row.nested), (
            f"No Not relevant button on the {merchant!r} row"
        )
        shown = row.child_text("subscription-merchant")
        forms = [
            fields
            for fields in forms_by_action(page.text, "/insights/dismiss")
            if fields.get("kind") == "subscriptions" and fields.get("key") == shown
        ]
        assert forms, f"No Not relevant form for {shown!r}"
        response: Response = self.client.post(
            "/insights/dismiss", data=forms[0], follow_redirects=True
        )
        assert response.status_code == 200, f"Dismissing answered {response.status_code}"
        return visible_text(response.text)

    def set_budget(self, category: str, amount: str) -> str:
        """Type an amount in a category's budget field on Categories & Rules and leave it (a plain
        form post, as without JavaScript); returns the page text afterwards. A blank amount clears
        the budget. Delivered by T023."""
        page = self._categories_page()
        category_id = self._category_row(category).attrs["data-category-id"]
        response: Response = self.client.post(
            f"/budgets/{category_id}",
            data={"csrf_token": form_value(page, "csrf_token"), "amount": amount},
            follow_redirects=True,
        )
        return visible_text(response.text)

    def suggest_budgets(self, month: str | None = None) -> dict[str, str]:
        """Press "Suggest budgets": the proposed monthly budget per category, e.g. ``$630``.
        Delivered by T023."""
        params = {"suggest": "1"}
        if month:
            params["month"] = month
        response = self.client.get("/insights", params=params, follow_redirects=False)
        assert response.status_code == 200, f"Insights answered {response.status_code}"
        return {
            row.child_text("budget-suggestion-category"): row.child_text("budget-suggestion-amount")
            for row in elements_with_testid(response.text, "budget-suggestion")
        }
