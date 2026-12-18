"""Parse raw docstring text into lossless and semantic structures.

Receives only raw docstring text and docstring-local metadata from an
``ExtractedDocstring`` DTO. No ``ast.AST``, ``Path``, or file handles cross
into the domain.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Literal, Mapping

from glossa.domain.models import (
    DeprecationDirective,
    DocstringSpan,
    DocstringSyntax,
    InventoryItem,
    InventorySection,
    InventorySectionKind,
    ParsedDocstring,
    ParseIssue,
    ProseSection,
    ProseSectionKind,
    SectionNode,
    SeeAlsoItem,
    SeeAlsoSection,
    Summary,
    TypedEntry,
    TypedSection,
    TypedSectionKind,
    UnknownSection,
)

# ---------------------------------------------------------------------------
# Section title constants
# ---------------------------------------------------------------------------

_TYPED_SECTION_TITLES: dict[str, TypedSectionKind] = {
    "Parameters": TypedSectionKind.PARAMETERS,
    "Params": TypedSectionKind.PARAMETERS,
    "Arguments": TypedSectionKind.PARAMETERS,
    "Args": TypedSectionKind.PARAMETERS,
    "Returns": TypedSectionKind.RETURNS,
    "Yields": TypedSectionKind.YIELDS,
    "Attributes": TypedSectionKind.ATTRIBUTES,
    "Raises": TypedSectionKind.RAISES,
    "Warns": TypedSectionKind.WARNS,
}

_PROSE_SECTION_TITLES: dict[str, ProseSectionKind] = {
    "Notes": ProseSectionKind.NOTES,
    "Warnings": ProseSectionKind.WARNINGS,
    "Examples": ProseSectionKind.EXAMPLES,
    "Usage": ProseSectionKind.USAGE,
}

_INVENTORY_SECTION_TITLES: dict[str, InventorySectionKind] = {
    "Classes": InventorySectionKind.CLASSES,
    "Functions": InventorySectionKind.FUNCTIONS,
}

_SEE_ALSO_TITLE = "See Also"

_ALL_KNOWN_TITLES = (
    set(_TYPED_SECTION_TITLES)
    | set(_PROSE_SECTION_TITLES)
    | set(_INVENTORY_SECTION_TITLES)
    | {_SEE_ALSO_TITLE}
)

# Pattern for section underlines: dashes only, at least 3.
_UNDERLINE_RE = re.compile(r"^\s*-{3,}\s*$")

# Pattern for ``.. deprecated:: <version>``
_DEPRECATED_RE = re.compile(r"^\.\.\s+deprecated::\s*(?P<version>\S+)?\s*$", re.IGNORECASE)

# Pattern for typed entry header name: ``name`` or ``*name`` or ``**name``
_ENTRY_NAME_RE = re.compile(r"^(?P<name>\*{0,2}\w+)\s*$")

# Pattern for entry name followed by colon and type: ``name : type[, default]``
_NAMED_HEADER_RE = re.compile(r"^(?P<name>\*{0,2}\w+)\s*:\s*(?P<rest>.+)$")

# Pattern for comma-separated parameter names: ``*args, **kwargs``
_MULTI_NAME_RE = re.compile(r"^(\*{0,2}\w+)(\s*,\s*\*{0,2}\w+)+\s*$")

# Pattern for comma-separated names with a type: ``axis1, axis2 : int``
_MULTI_NAME_TYPED_RE = re.compile(
    r"^(?P<names>(?:\*{0,2}\w+)(?:\s*,\s*\*{0,2}\w+)+)\s*:\s*(?P<rest>.+)$"
)


def _split_type_default(text: str) -> tuple[str, str | None]:
    """Split a type string into type and optional default, respecting brackets.

    Commas inside balanced brackets (``[]``, ``()``, ``{}``) are not treated
    as separators.  Only the first top-level comma is used as the split point.
    """
    depth = 0
    for i, ch in enumerate(text):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(depth - 1, 0)
        elif ch == "," and depth == 0:
            return text[:i].strip(), text[i + 1 :].strip()
    return text.strip(), None


# ---------------------------------------------------------------------------
# Section parse function type
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SectionParseContext:
    """Bundled context passed to section parse functions."""

    title: str
    body_lines: list[str]
    title_span: DocstringSpan
    underline_span: DocstringSpan
    section_span: DocstringSpan
    all_lines: list[str]
    body_start: int


_SectionParseFunc = Callable[[SectionParseContext], SectionNode]


@dataclass(frozen=True)
class _SectionParser:
    """Associates a set of section titles with a parse function."""

    titles: frozenset[str]
    parse: _SectionParseFunc


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _count_leading_blank(lines: list[str]) -> int:
    """Count the blank lines that precede the first line of text.

    Parameters
    ----------
    lines : list[str]
        Lines of the docstring.

    Returns
    -------
    int
        Number of blank lines.
    """
    count = 0
    for line in lines:
        if line.strip():
            break
        count += 1
    return count


def _count_trailing_blank(lines: list[str]) -> int:
    """Count the blank lines that follow the last line of text.

    Parameters
    ----------
    lines : list[str]
        Lines of the docstring.

    Returns
    -------
    int
        Number of blank lines, without the empty string that follows a final line break.
    """
    count = 0
    for line in reversed(lines):
        if line.strip():
            break
        count += 1
    if count > 0 and lines and not lines[-1]:
        count = max(0, count - 1)
    return count


def _offset_of_line(lines: list[str], idx: int) -> int:
    """Return the offset at which a line starts in the body of the docstring.

    Parameters
    ----------
    lines : list[str]
        Lines of the docstring, without their line breaks.
    idx : int
        Index of the line.

    Returns
    -------
    int
        Number of characters before the line, one line break counted per line.
    """
    offset = 0
    for i in range(idx):
        offset += len(lines[i]) + 1
    return offset


def _span_of_lines(lines: list[str], start_idx: int, end_idx: int) -> DocstringSpan:
    """Return the region that consecutive lines occupy in the body of the docstring.

    Parameters
    ----------
    lines : list[str]
        Lines of the docstring.
    start_idx : int
        Index of the first line.
    end_idx : int
        Index after the last line.

    Returns
    -------
    DocstringSpan
        Region without the last line break, empty when `end_idx` does not exceed `start_idx`.
    """
    start = _offset_of_line(lines, start_idx)
    if end_idx <= start_idx:
        return DocstringSpan(start, start)
    end = _offset_of_line(lines, end_idx - 1) + len(lines[end_idx - 1])
    return DocstringSpan(start, end)


def _is_section_header(lines: list[str], idx: int) -> str | None:
    """Return the title of the section that starts at a line.

    Parameters
    ----------
    lines : list[str]
        Lines of the docstring.
    idx : int
        Index of the line.

    Returns
    -------
    str | None
        The title, or None when the line is blank or no underline of dashes follows it.
    """
    if idx + 1 >= len(lines):
        return None
    title_line = lines[idx].strip()
    underline = lines[idx + 1]
    if _UNDERLINE_RE.match(underline) and title_line:
        return title_line
    return None


def _dedent_body(lines: list[str], indent: int) -> tuple[str, ...]:
    """Remove an indentation from the lines of a body.

    Parameters
    ----------
    lines : list[str]
        Lines to dedent.
    indent : int
        Number of leading blanks to remove.

    Returns
    -------
    tuple[str, ...]
        Dedented lines. A line with a smaller indentation keeps it, and loses its trailing blanks.
    """
    result = []
    for line in lines:
        if not line.strip():
            result.append("")
        elif len(line) > indent and not line[:indent].strip():
            result.append(line[indent:])
        else:
            result.append(line.rstrip())
    return tuple(result)


# ---------------------------------------------------------------------------
# Indent-based block grouping
# ---------------------------------------------------------------------------


def _group_indented_blocks(
    body_lines: list[str],
) -> list[tuple[int, list[str]]]:
    """Group the lines of a section into blocks, one per entry.

    A block starts at each line that has the indentation of the first line of text, and holds the
    lines with another indentation that follow it.

    Parameters
    ----------
    body_lines : list[str]
        Lines of the section, after its underline.

    Returns
    -------
    list[tuple[int, list[str]]]
        Index of the first line of each block in `body_lines`, with the lines of the block.
    """
    if not body_lines:
        return []

    base_indent = 0
    for line in body_lines:
        if line.strip():
            base_indent = len(line) - len(line.lstrip())
            break

    blocks: list[tuple[int, list[str]]] = []
    current_start: int | None = None
    current_lines: list[str] = []

    for i, line in enumerate(body_lines):
        stripped = line.rstrip()
        if not stripped:
            if current_lines:
                current_lines.append(stripped)
            continue

        line_indent = len(line) - len(line.lstrip())
        if line_indent == base_indent:
            if current_lines:
                blocks.append((current_start, current_lines))  # type: ignore[arg-type]
            current_start = i
            current_lines = [stripped]
        elif current_lines:
            current_lines.append(stripped)
        else:
            current_start = i
            current_lines = [stripped]

    if current_lines:
        blocks.append((current_start, current_lines))  # type: ignore[arg-type]

    return blocks


def _trim_trailing_blanks(lines: tuple[str, ...]) -> tuple[str, ...]:
    """Remove the blank lines that end a description.

    Parameters
    ----------
    lines : tuple[str, ...]
        Lines of the description.

    Returns
    -------
    tuple[str, ...]
        Lines up to the last line of text.
    """
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


# ---------------------------------------------------------------------------
# Section body parsers
# ---------------------------------------------------------------------------


def _parse_typed_entries(
    body_lines: list[str],
    kind: TypedSectionKind,
    all_lines: list[str],
    body_start_idx: int,
) -> tuple[TypedEntry, ...]:
    """Parse the entries of a typed section.

    A header reads ``name : type, default``, where the type and the default may be absent. In the
    Returns and Yields sections, a header without a colon is a type. A header that lists several
    names gives one entry per name, with the same type and the same description.

    Parameters
    ----------
    body_lines : list[str]
        Lines of the section, after its underline.
    kind : TypedSectionKind
        Kind of the section.
    all_lines : list[str]
        Lines of the whole docstring, for the spans.
    body_start_idx : int
        Index of the first body line in `all_lines`.

    Returns
    -------
    tuple[TypedEntry, ...]
        Entries in the order of the section.
    """
    blocks = _group_indented_blocks(body_lines)
    if not blocks:
        return ()

    uses_names = kind not in (TypedSectionKind.RETURNS, TypedSectionKind.YIELDS)
    entries: list[TypedEntry] = []

    for block_start, block_lines in blocks:
        header = block_lines[0].strip()
        desc_lines = _trim_trailing_blanks(tuple(block_lines[1:]))

        name: str | None = None
        type_text: str | None = None
        default_text: str | None = None

        if uses_names:
            m = _NAMED_HEADER_RE.match(header)
            if m:
                name = m.group("name")
                type_text, default_text = _split_type_default(m.group("rest"))
            elif _ENTRY_NAME_RE.match(header):
                name = header.strip()
            elif m_typed := _MULTI_NAME_TYPED_RE.match(header):
                # Comma-separated names with shared type: ``axis1, axis2 : int``.
                abs_start = body_start_idx + block_start
                abs_end = abs_start + len(block_lines)
                span = _span_of_lines(all_lines, abs_start, abs_end)
                shared_type, shared_default = _split_type_default(m_typed.group("rest"))
                for part in m_typed.group("names").split(","):
                    part_name = part.strip()
                    if part_name:
                        entries.append(
                            TypedEntry(
                                name=part_name,
                                type_text=shared_type,
                                default_text=shared_default,
                                description_lines=desc_lines,
                                span=span,
                            )
                        )
                continue
            elif _MULTI_NAME_RE.match(header):
                # Comma-separated names like ``*args, **kwargs``.
                # Emit one entry per name, sharing the description.
                abs_start = body_start_idx + block_start
                abs_end = abs_start + len(block_lines)
                span = _span_of_lines(all_lines, abs_start, abs_end)
                for part in header.split(","):
                    part_name = part.strip()
                    if part_name:
                        entries.append(
                            TypedEntry(
                                name=part_name,
                                type_text=None,
                                default_text=None,
                                description_lines=desc_lines,
                                span=span,
                            )
                        )
                continue
            else:
                name = header.split(":")[0].strip() if ":" in header else header.strip()
        else:
            # Returns/Yields: NumPy convention allows ``name : type`` or
            # just ``type`` as the header line.
            m = _NAMED_HEADER_RE.match(header)
            if m:
                name = m.group("name")
                type_text, default_text = _split_type_default(m.group("rest"))
            else:
                type_text, default_text = _split_type_default(header)

        abs_start = body_start_idx + block_start
        abs_end = abs_start + len(block_lines)
        span = _span_of_lines(all_lines, abs_start, abs_end)

        entries.append(
            TypedEntry(
                name=name,
                type_text=type_text,
                default_text=default_text,
                description_lines=desc_lines,
                span=span,
            )
        )

    return tuple(entries)


def _parse_inventory_items(
    body_lines: list[str],
    all_lines: list[str],
    body_start_idx: int,
) -> tuple[InventoryItem, ...]:
    """Parse the items of an inventory section.

    Parameters
    ----------
    body_lines : list[str]
        Lines of the section, after its underline.
    all_lines : list[str]
        Lines of the whole docstring, for the spans.
    body_start_idx : int
        Index of the first body line in `all_lines`.

    Returns
    -------
    tuple[InventoryItem, ...]
        One item per block, whose first line is the name of the symbol.
    """
    blocks = _group_indented_blocks(body_lines)
    if not blocks:
        return ()

    items: list[InventoryItem] = []
    for block_start, block_lines in blocks:
        name = block_lines[0].strip()
        desc_lines = _trim_trailing_blanks(tuple(block_lines[1:]))

        abs_start = body_start_idx + block_start
        abs_end = abs_start + len(block_lines)
        span = _span_of_lines(all_lines, abs_start, abs_end)

        items.append(InventoryItem(name=name, description_lines=desc_lines, span=span))

    return tuple(items)


def _parse_see_also_items(
    body_lines: list[str],
    all_lines: list[str],
    body_start_idx: int,
) -> tuple[SeeAlsoItem, ...]:
    """Parse the items of a See Also section.

    The description starts after `` : `` on the line of the name, or on the next line.

    Parameters
    ----------
    body_lines : list[str]
        Lines of the section, after its underline.
    all_lines : list[str]
        Lines of the whole docstring, for the spans.
    body_start_idx : int
        Index of the first body line in `all_lines`.

    Returns
    -------
    tuple[SeeAlsoItem, ...]
        Items in the order of the section.
    """
    blocks = _group_indented_blocks(body_lines)
    if not blocks:
        return ()

    items: list[SeeAlsoItem] = []
    for block_start, block_lines in blocks:
        header = block_lines[0].strip()
        if " : " in header:
            name, _, desc = header.partition(" : ")
            desc_lines: tuple[str, ...] = (desc.strip(),) + tuple(block_lines[1:])
        else:
            name = header
            desc_lines = tuple(block_lines[1:]) if len(block_lines) > 1 else ()
        desc_lines = _trim_trailing_blanks(desc_lines)

        abs_start = body_start_idx + block_start
        abs_end = abs_start + len(block_lines)
        span = _span_of_lines(all_lines, abs_start, abs_end)

        items.append(SeeAlsoItem(name=name.strip(), description_lines=desc_lines, span=span))

    return tuple(items)


# ---------------------------------------------------------------------------
# Concrete section parse functions
# ---------------------------------------------------------------------------


def _parse_typed_section(ctx: SectionParseContext) -> TypedSection:
    """Build a typed section from its title and its body.

    Parameters
    ----------
    ctx : SectionParseContext
        Title, lines and spans of the section.

    Returns
    -------
    TypedSection
        Section of the kind that the title names, with its title as written.
    """
    kind = _TYPED_SECTION_TITLES[ctx.title]
    entries = _parse_typed_entries(ctx.body_lines, kind, ctx.all_lines, ctx.body_start)
    return TypedSection(
        kind=kind,
        title_span=ctx.title_span,
        underline_span=ctx.underline_span,
        entries=entries,
        span=ctx.section_span,
        source_title=ctx.title,
    )


def _parse_prose_section(ctx: SectionParseContext) -> ProseSection:
    """Build a prose section from its title and its body.

    Parameters
    ----------
    ctx : SectionParseContext
        Title, lines and spans of the section.

    Returns
    -------
    ProseSection
        Section of the kind that the title names, whose lines lose their trailing blanks.
    """
    kind = _PROSE_SECTION_TITLES[ctx.title]
    return ProseSection(
        kind=kind,
        title_span=ctx.title_span,
        underline_span=ctx.underline_span,
        body_lines=tuple(line.rstrip() for line in ctx.body_lines),
        span=ctx.section_span,
    )


def _parse_inventory_section(ctx: SectionParseContext) -> InventorySection:
    """Build an inventory section from its title and its body.

    Parameters
    ----------
    ctx : SectionParseContext
        Title, lines and spans of the section.

    Returns
    -------
    InventorySection
        Section of the kind that the title names.
    """
    kind = _INVENTORY_SECTION_TITLES[ctx.title]
    items = _parse_inventory_items(ctx.body_lines, ctx.all_lines, ctx.body_start)
    return InventorySection(
        kind=kind,
        title_span=ctx.title_span,
        underline_span=ctx.underline_span,
        items=items,
        span=ctx.section_span,
    )


def _parse_see_also_section(ctx: SectionParseContext) -> SeeAlsoSection:
    """Build a See Also section from its body.

    Parameters
    ----------
    ctx : SectionParseContext
        Lines and spans of the section.

    Returns
    -------
    SeeAlsoSection
        Section with its items.
    """
    items = _parse_see_also_items(ctx.body_lines, ctx.all_lines, ctx.body_start)
    return SeeAlsoSection(
        title_span=ctx.title_span,
        underline_span=ctx.underline_span,
        items=items,
        span=ctx.section_span,
    )


# ---------------------------------------------------------------------------
# Built-in section parser registry
# ---------------------------------------------------------------------------

_BUILTIN_SECTION_PARSERS: list[_SectionParser] = [
    _SectionParser(
        titles=frozenset(_TYPED_SECTION_TITLES.keys()),
        parse=_parse_typed_section,
    ),
    _SectionParser(
        titles=frozenset(_PROSE_SECTION_TITLES.keys()),
        parse=_parse_prose_section,
    ),
    _SectionParser(
        titles=frozenset(_INVENTORY_SECTION_TITLES.keys()),
        parse=_parse_inventory_section,
    ),
    _SectionParser(
        titles=frozenset({_SEE_ALSO_TITLE}),
        parse=_parse_see_also_section,
    ),
]


def _build_dispatch(
    section_aliases: Mapping[str, str] | None = None,
) -> dict[str, _SectionParseFunc]:
    """Return a title → parse-function dict from built-ins plus aliases."""
    dispatch: dict[str, _SectionParseFunc] = {}
    for entry in _BUILTIN_SECTION_PARSERS:
        for title in entry.titles:
            dispatch[title] = entry.parse
    if section_aliases:
        for alias, target in section_aliases.items():
            if target in dispatch:
                dispatch[alias] = dispatch[target]
    return dispatch


def _register_aliases(section_aliases: Mapping[str, str]) -> None:
    """Register user-defined section aliases into the title lookup dicts.

    Must be called before parsing so that section parse functions can
    resolve the kind of aliased titles.
    """
    for alias, target in section_aliases.items():
        if target in _TYPED_SECTION_TITLES:
            _TYPED_SECTION_TITLES[alias] = _TYPED_SECTION_TITLES[target]
        elif target in _PROSE_SECTION_TITLES:
            _PROSE_SECTION_TITLES[alias] = _PROSE_SECTION_TITLES[target]
        elif target in _INVENTORY_SECTION_TITLES:
            _INVENTORY_SECTION_TITLES[alias] = _INVENTORY_SECTION_TITLES[target]
        _ALL_KNOWN_TITLES.add(alias)


# ---------------------------------------------------------------------------
# Deprecation directive parser
# ---------------------------------------------------------------------------


def _try_parse_deprecation(
    lines: list[str], start_idx: int
) -> tuple[DeprecationDirective, int] | None:
    """Parse the deprecation directive that may start at a line.

    The body of the directive ends before the first line less indented than its first line of text.

    Parameters
    ----------
    lines : list[str]
        Lines of the docstring.
    start_idx : int
        Index of the line.

    Returns
    -------
    tuple[DeprecationDirective, int] | None
        The directive and the index of the line that follows it, or None when the line is not a
        deprecation directive.
    """
    if start_idx >= len(lines):
        return None
    m = _DEPRECATED_RE.match(lines[start_idx].strip())
    if not m:
        return None

    version = m.group("version")
    body_start = start_idx + 1
    body_lines: list[str] = []
    idx = body_start

    if idx < len(lines):
        base_indent: int | None = None
        while idx < len(lines):
            line = lines[idx]
            if line.strip():
                ind = len(line) - len(line.lstrip())
                if base_indent is None:
                    base_indent = ind
                if ind < (base_indent or 0) and line.strip():
                    break
                body_lines.append(line.rstrip())
            else:
                body_lines.append("")
            idx += 1

    while body_lines and not body_lines[-1].strip():
        body_lines.pop()

    span = _span_of_lines(lines, start_idx, idx)
    return (
        DeprecationDirective(version=version, body_lines=tuple(body_lines), span=span),
        idx,
    )


# ---------------------------------------------------------------------------
# Section boundary detection
# ---------------------------------------------------------------------------


def _find_section_boundaries(lines: list[str]) -> list[tuple[int, str]]:
    """Locate the headers of the sections.

    Parameters
    ----------
    lines : list[str]
        Lines to scan.

    Returns
    -------
    list[tuple[int, str]]
        Index of the line of each title, with the title.
    """
    sections: list[tuple[int, str]] = []
    idx = 0
    while idx < len(lines):
        title = _is_section_header(lines, idx)
        if title is not None:
            sections.append((idx, title))
            idx += 2
        else:
            idx += 1
    return sections


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------


def parse_docstring(
    body: str,
    quote: Literal['"""', "'''"],
    string_prefix: str,
    indentation: str,
    section_aliases: Mapping[str, str] | None = None,
) -> ParsedDocstring:
    """Parse a raw docstring body into a ``ParsedDocstring``.

    Parameters
    ----------
    body : str
        The raw text between the opening and closing quotes.
    quote : Literal['\"\"\"', "'''"]
        The quote style used.
    string_prefix : str
        Any string prefix (e.g. ``"r"``).
    indentation : str
        The indentation of the docstring within its source file.
    Returns
    -------
    ParsedDocstring
        The parsed docstring with syntax, summary, sections, and issues.
    """
    if section_aliases:
        _register_aliases(section_aliases)
    dispatch = _build_dispatch(section_aliases)

    if not body.strip():
        syntax = DocstringSyntax(
            raw_body=body,
            quote=quote,
            string_prefix=string_prefix,
            indentation=indentation,
            leading_blank_lines=0,
            trailing_blank_lines=0,
        )
        return ParsedDocstring(
            syntax=syntax,
            summary=None,
            deprecation=None,
            extended_description_lines=(),
            sections=(),
            parse_issues=(),
        )

    lines = body.split("\n")
    leading_blank = _count_leading_blank(lines)
    trailing_blank = _count_trailing_blank(lines)

    syntax = DocstringSyntax(
        raw_body=body,
        quote=quote,
        string_prefix=string_prefix,
        indentation=indentation,
        leading_blank_lines=leading_blank,
        trailing_blank_lines=trailing_blank,
    )

    issues: list[ParseIssue] = []

    summary: Summary | None = None
    content_start = leading_blank

    # Skip leading reST title + underline (e.g. "module.name\n==========")
    if (
        content_start + 1 < len(lines)
        and lines[content_start].strip()
        and re.match(r"^\s*[=]{3,}\s*$", lines[content_start + 1])
    ):
        content_start += 2
        while content_start < len(lines) and not lines[content_start].strip():
            content_start += 1

    if content_start < len(lines) and lines[content_start].strip():
        summary_text = lines[content_start].strip()
        summary_span = _span_of_lines(lines, content_start, content_start + 1)
        summary = Summary(text=summary_text, span=summary_span)
        content_start += 1
    elif content_start < len(lines):
        issues.append(ParseIssue(kind="no-summary", message="No summary line found", span=None))

    while content_start < len(lines) and not lines[content_start].strip():
        content_start += 1

    deprecation: DeprecationDirective | None = None
    if content_start < len(lines):
        dep_result = _try_parse_deprecation(lines, content_start)
        if dep_result is not None:
            deprecation, content_start = dep_result
            while content_start < len(lines) and not lines[content_start].strip():
                content_start += 1

    effective_end = len(lines) - trailing_blank if trailing_blank > 0 else len(lines)
    section_boundaries = _find_section_boundaries(lines[content_start:effective_end])
    section_boundaries = [(idx + content_start, title) for idx, title in section_boundaries]

    ext_desc_end = section_boundaries[0][0] if section_boundaries else effective_end
    ext_desc_lines_raw = lines[content_start:ext_desc_end]
    while ext_desc_lines_raw and not ext_desc_lines_raw[-1].strip():
        ext_desc_lines_raw.pop()
    extended_description_lines = tuple(line.rstrip() for line in ext_desc_lines_raw)

    sections: list[SectionNode] = []
    for i, (sec_start, title) in enumerate(section_boundaries):
        if i + 1 < len(section_boundaries):
            sec_end = section_boundaries[i + 1][0]
        else:
            sec_end = effective_end

        title_span = _span_of_lines(lines, sec_start, sec_start + 1)
        underline_span = _span_of_lines(lines, sec_start + 1, sec_start + 2)
        body_start = sec_start + 2
        body_lines = lines[body_start:sec_end]
        while body_lines and not body_lines[-1].strip():
            body_lines.pop()
        section_span = _span_of_lines(lines, sec_start, sec_end)

        parse_fn = dispatch.get(title)
        if parse_fn is not None:
            ctx = SectionParseContext(
                title=title,
                body_lines=body_lines,
                title_span=title_span,
                underline_span=underline_span,
                section_span=section_span,
                all_lines=lines,
                body_start=body_start,
            )
            sections.append(parse_fn(ctx))
        else:
            sections.append(
                UnknownSection(
                    title=title,
                    title_span=title_span,
                    underline_span=underline_span,
                    body_lines=tuple(line.rstrip() for line in body_lines),
                    span=section_span,
                )
            )

    return ParsedDocstring(
        syntax=syntax,
        summary=summary,
        deprecation=deprecation,
        extended_description_lines=extended_description_lines,
        sections=tuple(sections),
        parse_issues=tuple(issues),
    )
