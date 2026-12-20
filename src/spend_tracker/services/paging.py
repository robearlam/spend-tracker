"""Paging shared by the lists: the page numbers to show and the range of rows on a page."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Pagination:
    page: int
    page_count: int
    first: int  # position of the first row shown (0 when there are none)
    last: int
    total: int
    pages: tuple[int | None, ...]  # the numbered window; None is an ellipsis


def window(page: int, page_count: int) -> tuple[int | None, ...]:
    shown = {1, page_count, page - 1, page, page + 1}
    if page < 3:
        shown |= {1, 2, 3}
    numbers = sorted(number for number in shown if 1 <= number <= page_count)
    result: list[int | None] = []
    previous = 0
    for number in numbers:
        if previous:
            if number - previous == 2:
                result.append(number - 1)  # a single missing page is shown, not elided
            elif number - previous > 2:
                result.append(None)
        result.append(number)
        previous = number
    return tuple(result)


def empty_pagination() -> Pagination:
    return Pagination(page=1, page_count=1, first=0, last=0, total=0, pages=(1,))


def build_pagination(page: int, page_count: int, total: int, page_size: int) -> Pagination:
    """The pagination of ``total`` rows in pages of ``page_size``; ``page`` is clamped."""
    current = min(max(page, 1), page_count)
    offset = (current - 1) * page_size
    shown = max(0, min(page_size, total - offset))
    return Pagination(
        page=current,
        page_count=page_count,
        first=offset + 1 if shown else 0,
        last=offset + shown,
        total=total,
        pages=window(current, page_count),
    )
