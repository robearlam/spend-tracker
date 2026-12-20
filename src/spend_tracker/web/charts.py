"""The data the dashboard's two charts are drawn from: presentation only.

Each function returns plain JSON-ready data that the template puts in a ``data-chart`` attribute
and ``static/js/charts.js`` reads. Tooltip text is formatted here, with the same money filter as
the rest of the page, so the browser never formats money itself.
"""

from spend_tracker.domain.currencies import get_currency
from spend_tracker.domain.months import short_month_name
from spend_tracker.services.reports import MonthlyDashboard
from spend_tracker.web import formatting


def doughnut_data(report: MonthlyDashboard, currency: str) -> dict[str, object]:
    """The doughnut: one slice per category with a positive spend."""
    slices = report.chart_categories
    return {
        "kind": "doughnut",
        "values": [each.spend_minor for each in slices],
        "colours": [each.colour_index for each in slices],
        "labels": [each.name for each in slices],
        "formatted": [formatting.money(each.spend_minor, currency) for each in slices],
    }


def bars_data(report: MonthlyDashboard, currency: str) -> dict[str, object]:
    """The stacked bars: one series per legend entry, one value per month."""
    over_time = report.over_time
    return {
        "kind": "bar",
        "months": [short_month_name(month) for month in over_time.months],
        "selected": over_time.selected_index,
        "symbol": get_currency(currency).symbol,
        "series": [
            {
                "label": series.label,
                "colour": series.colour_index,
                "values": series.values_minor,
                "formatted": [formatting.money(value, currency) for value in series.values_minor],
            }
            for series in over_time.series
        ],
    }
