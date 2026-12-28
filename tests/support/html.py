"""Small helpers for reading what a page shows the user."""

from dataclasses import dataclass, field
from html.parser import HTMLParser

MINUS = "\u2212"
_SKIPPED_TAGS = {"script", "style", "head", "template"}


def money_text(amount: str) -> str:
    """Spell a PRD amount the way the UI renders it: ``-$15.00`` becomes ``\u2212$15.00``."""
    return amount.replace("-", MINUS, 1) if amount.startswith("-") else amount


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIPPED_TAGS:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIPPED_TAGS and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self.parts.append(data)


class _FieldFinder(HTMLParser):
    def __init__(self, name: str) -> None:
        super().__init__(convert_charrefs=True)
        self._name = name
        self.value: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "input" or self.value is not None:
            return
        attributes = dict(attrs)
        if attributes.get("name") == self._name:
            self.value = attributes.get("value") or ""


def form_value(html: str, name: str) -> str:
    """The value of the ``<input name=...>`` on a page (e.g. the hidden ``csrf_token``)."""
    finder = _FieldFinder(name)
    finder.feed(html)
    if finder.value is None:
        raise AssertionError(f"No input named {name!r} on the page")
    return finder.value


class _LabelledInputs(HTMLParser):
    def __init__(self, name: str) -> None:
        super().__init__(convert_charrefs=True)
        self._name = name
        self.values: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: value or "" for key, value in attrs}
        if tag == "input" and attributes.get("name") == self._name and "aria-label" in attributes:
            self.values[attributes["aria-label"]] = attributes.get("value", "")


def labelled_inputs(html: str, name: str) -> dict[str, str]:
    """Every ``<input name=...>`` that has an ``aria-label``, as ``{label: value}`` (the budget
    fields: ``Monthly budget for Groceries`` -> ``600``)."""
    finder = _LabelledInputs(name)
    finder.feed(html)
    return finder.values


class _FormFinder(HTMLParser):
    """Collects the named inputs of every form, in page order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.forms: list[dict[str, str]] = []
        self._open = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "form":
            self.forms.append({})
            self._open = True
        elif tag == "input" and self._open:
            attributes = dict(attrs)
            if attributes.get("name"):
                self.forms[-1][attributes["name"] or ""] = attributes.get("value") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self._open = False


def form_with_field(html: str, name: str, value: str) -> dict[str, str]:
    """The named inputs of the form that has ``<input name=... value=...>``, e.g. the
    ``correction`` button's hidden fields (``csrf_token``, ``preview_id``, ``file_index``)."""
    finder = _FormFinder()
    finder.feed(html)
    for form in finder.forms:
        if form.get(name) == value:
            return form
    raise AssertionError(f"No form with {name}={value!r} on the page")


class _ActionFormFinder(HTMLParser):
    """The fields of the form with one ``action``, as a browser would send them: every named
    input (a checkbox only when ticked) and the selected option of every select."""

    def __init__(self, action: str) -> None:
        super().__init__(convert_charrefs=True)
        self._action = action
        self._inside = False
        self._select: str | None = None
        self.found = False
        self.fields: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        if tag == "form":
            self._inside = not self.found and attributes.get("action") == self._action
            self.found = self.found or self._inside
        elif not self._inside:
            return
        elif tag == "input" and attributes.get("name"):
            if attributes.get("type") in ("checkbox", "radio") and "checked" not in attributes:
                return
            self.fields[attributes["name"]] = attributes.get("value", "on")
        elif tag == "select":
            self._select = attributes.get("name")
        elif tag == "option" and self._select:
            # The selected option wins; with none selected a browser sends the first one.
            selected = "selected" in attributes or self._select not in self.fields
            if selected:
                self.fields[self._select] = attributes.get("value", "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self._inside = False
        elif tag == "select":
            self._select = None


def form_by_action(html: str, action: str) -> dict[str, str]:
    """The fields of the form posting to ``action`` (a review card's own form, say)."""
    finder = _ActionFormFinder(action)
    finder.feed(html)
    if not finder.found:
        raise AssertionError(f"No form posting to {action!r} on the page")
    return finder.fields


def whole_forms_by_action(html: str, action: str) -> list[dict[str, str]]:
    """Like ``form_by_action``, for every form posting to ``action`` (one per review group card),
    in page order."""
    forms: list[dict[str, str]] = []
    rest = html
    while True:
        finder = _ActionFormFinder(action)
        finder.feed(rest)
        if not finder.found:
            return forms
        forms.append(finder.fields)
        start = rest.index(f'action="{action}"')
        rest = rest[rest.index("</form>", start) :]


class _ActionFormsFinder(HTMLParser):
    """The named inputs of every form with one ``action``, in page order."""

    def __init__(self, action: str) -> None:
        super().__init__(convert_charrefs=True)
        self._action = action
        self._inside = False
        self.forms: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        if tag == "form":
            self._inside = attributes.get("action") == self._action
            if self._inside:
                self.forms.append({})
        elif tag == "input" and self._inside and attributes.get("name"):
            self.forms[-1][attributes["name"]] = attributes.get("value", "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self._inside = False


def forms_by_action(html: str, action: str) -> list[dict[str, str]]:
    """The fields of every form posting to ``action`` (one "Not relevant" form per entry)."""
    finder = _ActionFormsFinder(action)
    finder.feed(html)
    return finder.forms


class _HiddenFieldsFinder(HTMLParser):
    """Every value of every hidden input of one form, found by its ``action`` or its ``id``."""

    def __init__(self, attribute: str, value: str) -> None:
        super().__init__(convert_charrefs=True)
        self._attribute = attribute
        self._value = value
        self._inside = False
        self.found = False
        self.fields: dict[str, list[str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        if tag == "form":
            self._inside = not self.found and attributes.get(self._attribute) == self._value
            self.found = self.found or self._inside
        elif self._inside and tag == "input" and attributes.get("type") == "hidden":
            self.fields.setdefault(attributes.get("name", ""), []).append(
                attributes.get("value", "")
            )

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self._inside = False


def hidden_fields(html: str, *, action: str = "", form_id: str = "") -> dict[str, list[str]]:
    """The hidden inputs of the form with this ``action`` or ``id``, keeping repeated names (a
    bulk selection posts one ``ids`` per transaction)."""
    attribute, value = ("id", form_id) if form_id else ("action", action)
    finder = _HiddenFieldsFinder(attribute, value)
    finder.feed(html)
    if not finder.found:
        raise AssertionError(f"No form {form_id or action!r} on the page")
    return finder.fields


class _LinkTagFinder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "link":
            self.tags.append({name: value or "" for name, value in attrs})


def link_tags(html: str) -> list[dict[str, str]]:
    """The attributes of every ``<link>`` on a page (stylesheets, icons)."""
    finder = _LinkTagFinder()
    finder.feed(html)
    return finder.tags


class _StaticAddressFinder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.addresses: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.addresses.extend(value for _, value in attrs if value and "/static/" in value)


def static_addresses(html: str) -> list[str]:
    """Every attribute value on a page that names a static file (stylesheets, scripts, icons),
    in page order."""
    finder = _StaticAddressFinder()
    finder.feed(html)
    return finder.addresses


class _TextareaFinder(HTMLParser):
    def __init__(self, name: str) -> None:
        super().__init__(convert_charrefs=True)
        self._name = name
        self._inside = False
        self._parts: list[str] = []
        self.found = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "textarea" and not self.found and dict(attrs).get("name") == self._name:
            self._inside = True
            self.found = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "textarea":
            self._inside = False

    def handle_data(self, data: str) -> None:
        if self._inside:
            self._parts.append(data)

    @property
    def value(self) -> str:
        return "".join(self._parts)


def textarea_value(html: str, name: str) -> str:
    """The text inside the ``<textarea name=...>`` on a page (e.g. the edit drawer's note)."""
    finder = _TextareaFinder(name)
    finder.feed(html)
    if not finder.found:
        raise AssertionError(f"No textarea named {name!r} on the page")
    return finder.value


class _AttributeFinder(HTMLParser):
    def __init__(self, tag: str, attribute: str) -> None:
        super().__init__(convert_charrefs=True)
        self._tag = tag
        self._attribute = attribute
        self.value: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == self._tag and self.value is None:
            self.value = dict(attrs).get(self._attribute)


def tag_attribute(html: str, tag: str, attribute: str) -> str | None:
    """The attribute of the first ``<tag>`` on a page, or None."""
    finder = _AttributeFinder(tag, attribute)
    finder.feed(html)
    return finder.value


class _LinkFinder(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self._wanted = text
        self._href: str | None = None
        self._parts: list[str] = []
        self.href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            if self.href is None and " ".join("".join(self._parts).split()) == self._wanted:
                self.href = self._href
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._parts.append(data)


def link_href(html: str, text: str) -> str | None:
    """The ``href`` of the first ``<a>`` on a page whose text is ``text``, or None."""
    finder = _LinkFinder(text)
    finder.feed(html)
    return finder.href


class _AllLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._href: str | None = None
        self._parts: list[str] = []
        self.links: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((" ".join("".join(self._parts).split()), self._href))
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._parts.append(data)


def links(html: str) -> list[tuple[str, str]]:
    """The ``(text, href)`` of every ``<a href>`` on a page, in page order."""
    finder = _AllLinks()
    finder.feed(html)
    return finder.links


class _CurrentLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "a" and attributes.get("aria-current") == "page":
            self.hrefs.append(attributes.get("href") or "")


def current_links(html: str) -> list[str]:
    """The ``href`` of every ``<a aria-current="page">`` on a page, in page order."""
    finder = _CurrentLinks()
    finder.feed(html)
    return finder.hrefs


@dataclass
class TableCell:
    """One ``th`` or ``td``: its text and the first link inside it."""

    parts: list[str] = field(default_factory=list)
    href: str | None = None

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.parts).split())


class _TableReader(HTMLParser):
    def __init__(self, testid: str) -> None:
        super().__init__(convert_charrefs=True)
        self._testid = testid
        self._inside = False
        self._cell: TableCell | None = None
        self.rows: list[list[TableCell]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "table":
            self._inside = attributes.get("data-testid") == self._testid
        elif not self._inside:
            return
        elif tag == "tr":
            self.rows.append([])
        elif tag in ("th", "td") and self.rows:
            self._cell = TableCell()
            self.rows[-1].append(self._cell)
        elif tag == "a" and self._cell is not None and self._cell.href is None:
            self._cell.href = attributes.get("href")

    def handle_endtag(self, tag: str) -> None:
        if tag == "table":
            self._inside = False
        elif tag in ("th", "td"):
            self._cell = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.parts.append(data)


def table_rows(html: str, testid: str) -> list[list[TableCell]]:
    """The rows (header row first) of the ``<table data-testid=...>``; empty when there is none."""
    reader = _TableReader(testid)
    reader.feed(html)
    return reader.rows


class _RelFinder(HTMLParser):
    def __init__(self, rel: str) -> None:
        super().__init__(convert_charrefs=True)
        self._rel = rel
        self.href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "a" and self.href is None and attributes.get("rel") == self._rel:
            self.href = attributes.get("href")


def rel_href(html: str, rel: str) -> str | None:
    """The ``href`` of the first ``<a rel="...">`` on a page (``next``, for paging), or None."""
    finder = _RelFinder(rel)
    finder.feed(html)
    return finder.href


def select_options(html: str, name: str) -> list[tuple[str, str, bool]]:
    """The ``(value, label, selected)`` options of the ``<select name=...>`` on a page."""
    finder = _SelectFinder(name)
    finder.feed(html)
    return finder.options


class _SelectFinder(HTMLParser):
    def __init__(self, name: str) -> None:
        super().__init__(convert_charrefs=True)
        self._name = name
        self._inside = False
        self._current: list[str] | None = None
        self._value = ""
        self._selected = False
        self.options: list[tuple[str, str, bool]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "select":
            self._inside = attributes.get("name") == self._name
        elif tag == "option" and self._inside:
            self._current = []
            self._value = attributes.get("value") or ""
            self._selected = "selected" in attributes

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self._inside = False
        elif tag == "option" and self._current is not None:
            label = " ".join("".join(self._current).split())
            self.options.append((self._value, label, self._selected))
            self._current = None

    def handle_data(self, data: str) -> None:
        if self._current is not None:
            self._current.append(data)


class _LabelFinder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._for: str | None = None
        self._text: list[str] = []
        self.labels: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "label":
            self._for = dict(attrs).get("for") or ""
            self._text = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "label" and self._for is not None:
            self.labels[" ".join("".join(self._text).split())] = self._for
            self._for = None

    def handle_data(self, data: str) -> None:
        if self._for is not None:
            self._text.append(data)


def labels(html: str) -> dict[str, str]:
    """Label text -> the ``for`` id it points at, for every ``<label>`` on a page."""
    finder = _LabelFinder()
    finder.feed(html)
    return finder.labels


def element_ids(html: str) -> set[str]:
    """Every ``id`` attribute on a page."""
    collector = _IdCollector()
    collector.feed(html)
    return collector.ids


class _IdCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element_id = dict(attrs).get("id")
        if element_id:
            self.ids.add(element_id)


_VOID_TAGS = frozenset({"input", "br", "hr", "img", "meta", "link", "source", "wbr", "col"})


@dataclass
class PageElement:
    """An element carrying ``data-testid``: its text, the ``<time>`` elements inside it and the
    test-id'd elements nested in it (in page order). Pages are read through these, not regexes."""

    testid: str
    attrs: dict[str, str]
    parts: list[str] = field(default_factory=list)
    times: list[tuple[str, str]] = field(default_factory=list)  # (datetime attribute, shown text)
    nested: list["PageElement"] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.parts).split())

    def child_text(self, testid: str) -> str:
        """The text of the first nested element with this test id, or an empty string."""
        for element in self.nested:
            if element.testid == testid:
                return element.text
        return ""


class _TestIdParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[PageElement] = []
        self._stack: list[tuple[str, PageElement | None]] = []
        self._time: tuple[str, list[str]] | None = None

    def _open(self) -> list[PageElement]:
        return [element for _, element in self._stack if element is not None]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        if tag == "time" and "datetime" in attributes:
            self._time = (attributes["datetime"], [])
        if tag in _VOID_TAGS:
            return
        testid = attributes.get("data-testid")
        element: PageElement | None = None
        if testid is not None:
            element = PageElement(testid, attributes)
            for parent in self._open():
                parent.nested.append(element)
            self.elements.append(element)
        self._stack.append((tag, element))

    def handle_endtag(self, tag: str) -> None:
        if tag == "time" and self._time is not None:
            iso, parts = self._time
            shown = " ".join(" ".join(parts).split())
            for element in self._open():
                element.times.append((iso, shown))
            self._time = None
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                del self._stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if self._time is not None:
            self._time[1].append(data)
        for element in self._open():
            element.parts.append(data)


def elements_with_testid(html: str, testid: str) -> list[PageElement]:
    """Every element on a page whose ``data-testid`` is ``testid``, in page order."""
    parser = _TestIdParser()
    parser.feed(html)
    return [element for element in parser.elements if element.testid == testid]


def elements_with_testids(html: str, *testids: str) -> list[PageElement]:
    """Every element whose ``data-testid`` is one of ``testids``, together, in page order."""
    parser = _TestIdParser()
    parser.feed(html)
    return [element for element in parser.elements if element.testid in testids]


def visible_text(html: str) -> str:
    """The text of a page with scripts and styles dropped and whitespace collapsed."""
    extractor = _TextExtractor()
    extractor.feed(html)
    return " ".join(" ".join(extractor.parts).split())
