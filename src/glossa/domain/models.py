"""Immutable semantic and syntax-preserving docstring models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal, Protocol, runtime_checkable

# ---------------------------------------------------------------------------
# Lossless Docstring Model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DocstringSpan:
    """Region of the body of a docstring, between two offsets counted from its start."""

    start_offset: int
    end_offset: int


@dataclass(frozen=True)
class DocstringSyntax:
    """Form of a docstring in its source, from which its text can be rebuilt without loss."""

    raw_body: str
    quote: Literal['"""', "'''"]
    string_prefix: str
    indentation: str
    leading_blank_lines: int
    trailing_blank_lines: int


# ---------------------------------------------------------------------------
# Semantic Docstring Model
# ---------------------------------------------------------------------------


class TypedSectionKind(Enum):
    """Section whose entries carry a type."""

    PARAMETERS = "Parameters"
    RETURNS = "Returns"
    YIELDS = "Yields"
    ATTRIBUTES = "Attributes"
    RAISES = "Raises"
    WARNS = "Warns"


class ProseSectionKind(Enum):
    """Section whose body is free text."""

    NOTES = "Notes"
    WARNINGS = "Warnings"
    EXAMPLES = "Examples"
    USAGE = "Usage"


class InventorySectionKind(Enum):
    """Section that lists the symbols of a module."""

    CLASSES = "Classes"
    FUNCTIONS = "Functions"


@dataclass(frozen=True)
class Summary:
    """First line of text of a docstring."""

    text: str
    span: DocstringSpan


@dataclass(frozen=True)
class TypedEntry:
    """Entry of a typed section: a name, a type and a description.

    `name` is None for a returned or yielded value without a name, and `type_text` for an entry
    without a type.
    """

    name: str | None
    type_text: str | None
    default_text: str | None
    description_lines: tuple[str, ...]
    span: DocstringSpan


@runtime_checkable
class SectionProtocol(Protocol):
    """Shared interface for all docstring section types."""

    @property
    def section_title(self) -> str: ...

    @property
    def body_text_lines(self) -> tuple[str, ...]: ...

    @property
    def span(self) -> DocstringSpan: ...


@runtime_checkable
class UnderlinedSectionProtocol(SectionProtocol, Protocol):
    """Section type that has a title underline."""

    @property
    def title_span(self) -> DocstringSpan: ...

    @property
    def underline_span(self) -> DocstringSpan: ...


@dataclass(frozen=True)
class TypedSection:
    """Section whose entries carry a type, such as Parameters or Returns.

    `source_title` holds the title written in the docstring when it is an alias of the kind.
    """

    kind: TypedSectionKind
    title_span: DocstringSpan
    underline_span: DocstringSpan
    entries: tuple[TypedEntry, ...]
    span: DocstringSpan
    source_title: str = ""

    @property
    def section_title(self) -> str:
        """Title written in the docstring, or the title of the kind when it is unknown."""
        return self.source_title or self.kind.value

    @property
    def body_text_lines(self) -> tuple[str, ...]:
        """Lines of the descriptions of all the entries."""
        lines: list[str] = []
        for entry in self.entries:
            lines.extend(entry.description_lines)
        return tuple(lines)


@dataclass(frozen=True)
class ProseSection:
    """Section whose body is free text, such as Notes or Examples."""

    kind: ProseSectionKind
    title_span: DocstringSpan
    underline_span: DocstringSpan
    body_lines: tuple[str, ...]
    span: DocstringSpan

    @property
    def section_title(self) -> str:
        """Title of the kind of the section."""
        return self.kind.value

    @property
    def body_text_lines(self) -> tuple[str, ...]:
        """Lines of the body."""
        return self.body_lines


@dataclass(frozen=True)
class InventoryItem:
    """Symbol listed in an inventory section, with its description."""

    name: str
    description_lines: tuple[str, ...]
    span: DocstringSpan


@dataclass(frozen=True)
class InventorySection:
    """Section that lists the classes or the functions of a module."""

    kind: InventorySectionKind
    title_span: DocstringSpan
    underline_span: DocstringSpan
    items: tuple[InventoryItem, ...]
    span: DocstringSpan

    @property
    def section_title(self) -> str:
        """Title of the kind of the section."""
        return self.kind.value

    @property
    def body_text_lines(self) -> tuple[str, ...]:
        """Lines of the descriptions of all the items."""
        lines: list[str] = []
        for item in self.items:
            lines.extend(item.description_lines)
        return tuple(lines)


@dataclass(frozen=True)
class SeeAlsoItem:
    """Symbol listed in a See Also section, with its description."""

    name: str
    description_lines: tuple[str, ...]
    span: DocstringSpan


@dataclass(frozen=True)
class SeeAlsoSection:
    """Section that refers to related symbols."""

    title_span: DocstringSpan
    underline_span: DocstringSpan
    items: tuple[SeeAlsoItem, ...]
    span: DocstringSpan

    @property
    def section_title(self) -> str:
        """Title of the section, which has no alias."""
        return "See Also"

    @property
    def body_text_lines(self) -> tuple[str, ...]:
        """Lines of the descriptions of all the items."""
        lines: list[str] = []
        for item in self.items:
            lines.extend(item.description_lines)
        return tuple(lines)


@dataclass(frozen=True)
class DeprecationDirective:
    """Directive ``.. deprecated::`` with its version and its body.

    `version` is None when the directive does not state it.
    """

    version: str | None
    body_lines: tuple[str, ...]
    span: DocstringSpan


@dataclass(frozen=True)
class UnknownSection:
    """Underlined section whose title is neither built-in nor an alias."""

    title: str
    title_span: DocstringSpan
    underline_span: DocstringSpan
    body_lines: tuple[str, ...]
    span: DocstringSpan

    @property
    def section_title(self) -> str:
        """Title written in the docstring."""
        return self.title

    @property
    def body_text_lines(self) -> tuple[str, ...]:
        """Lines of the body."""
        return self.body_lines


@dataclass(frozen=True)
class ParseIssue:
    """Anomaly met while parsing a docstring.

    `span` is None when the anomaly has no location.
    """

    kind: str
    message: str
    span: DocstringSpan | None


SectionNode = TypedSection | ProseSection | InventorySection | SeeAlsoSection | UnknownSection


@dataclass(frozen=True)
class ParsedDocstring:
    """Docstring split into its summary, its deprecation, its description and its sections."""

    syntax: DocstringSyntax
    summary: Summary | None
    deprecation: DeprecationDirective | None
    extended_description_lines: tuple[str, ...]
    sections: tuple[SectionNode, ...]
    parse_issues: tuple[ParseIssue, ...]

    def typed_section(self, kind: TypedSectionKind) -> TypedSection | None:
        """Return the first typed section of a kind.

        Parameters
        ----------
        kind : TypedSectionKind
            Kind to search.

        Returns
        -------
        TypedSection | None
            The section, or None when the docstring holds none of this kind.
        """
        for section in self.sections:
            if isinstance(section, TypedSection) and section.kind is kind:
                return section
        return None

    def has_typed_section(self, kind: TypedSectionKind) -> bool:
        return self.typed_section(kind) is not None

    def inventory_section(self, kind: InventorySectionKind) -> InventorySection | None:
        """Return the first inventory section of a kind.

        Parameters
        ----------
        kind : InventorySectionKind
            Kind to search.

        Returns
        -------
        InventorySection | None
            The section, or None when the docstring holds none of this kind.
        """
        for section in self.sections:
            if isinstance(section, InventorySection) and section.kind is kind:
                return section
        return None

    def has_inventory_section(self, kind: InventorySectionKind) -> bool:
        return self.inventory_section(kind) is not None

    def see_also_section(self) -> SeeAlsoSection | None:
        """Return the first See Also section.

        Returns
        -------
        SeeAlsoSection | None
            The section, or None when the docstring holds none.
        """
        for section in self.sections:
            if isinstance(section, SeeAlsoSection):
                return section
        return None

    def section_by_title(self, title: str) -> SectionNode | None:
        """Return the first section whose ``section_title`` equals *title*."""
        for section in self.sections:
            if section.section_title == title:
                return section
        return None

    def all_text_lines(self) -> tuple[str, ...]:
        """Return the summary, the extended description and the text of every section.

        Returns
        -------
        tuple[str, ...]
            Lines in the order of the docstring, without the titles and the headers of the entries.
        """
        parts: list[str] = []
        if self.summary is not None:
            parts.append(self.summary.text)
        parts.extend(self.extended_description_lines)
        for section in self.sections:
            parts.extend(section.body_text_lines)
        return tuple(parts)

    def prose_text_lines(self) -> tuple[str, ...]:
        """Return the summary, the extended description and the text of the prose sections.

        Returns
        -------
        tuple[str, ...]
            Lines in the order of the docstring.
        """
        parts: list[str] = []
        if self.summary is not None:
            parts.append(self.summary.text)
        parts.extend(self.extended_description_lines)
        for section in self.sections:
            if isinstance(section, ProseSection):
                parts.extend(section.body_lines)
        return tuple(parts)
