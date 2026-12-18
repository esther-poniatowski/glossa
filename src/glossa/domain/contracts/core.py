"""Foundational identification, classification, and severity types."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class SourceRef:
    """Identity of a documentable symbol.

    `symbol_path` holds the names from the module to the symbol, and is empty for the module itself.
    """

    source_id: str
    symbol_path: tuple[str, ...]


@dataclass(frozen=True)
class TextPosition:
    """Position in a source file: a line counted from 1, and a column counted from 0."""

    line: int
    column: int


@dataclass(frozen=True)
class TextSpan:
    """Region of a source file between two positions."""

    start: TextPosition
    end: TextPosition


class TargetKind(Enum):
    """Kind of a documentable symbol."""

    MODULE = "module"
    CLASS = "class"
    FUNCTION = "function"
    METHOD = "method"
    PROPERTY = "property"


class Visibility(Enum):
    """Visibility of a symbol, read from the underscores of its name.

    ``INTERNAL`` names start with an underscore, and ``PRIVATE`` names with two underscores that no
    final pair closes.
    """

    PUBLIC = "public"
    INTERNAL = "internal"
    PRIVATE = "private"


ALL_TARGET_KINDS: frozenset[TargetKind] = frozenset(TargetKind)
CALLABLE_TARGET_KINDS: frozenset[TargetKind] = frozenset(
    {TargetKind.FUNCTION, TargetKind.METHOD, TargetKind.PROPERTY}
)
NON_PROPERTY_KINDS: frozenset[TargetKind] = ALL_TARGET_KINDS - {TargetKind.PROPERTY}
CALLABLE_AND_CLASS_KINDS: frozenset[TargetKind] = frozenset(
    {TargetKind.FUNCTION, TargetKind.METHOD, TargetKind.CLASS}
)


class Severity(Enum):
    """Importance of a diagnostic."""

    ERROR = "error"
    WARNING = "warning"
    CONVENTION = "convention"
