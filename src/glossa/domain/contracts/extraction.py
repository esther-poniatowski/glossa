"""DTOs produced by infrastructure extraction and consumed by the application layer."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal

from glossa.domain.contracts.core import (
    SourceRef,
    TargetKind,
    TextSpan,
    Visibility,
)


class Confidence(Enum):
    """Certainty that a fact read from the syntax tree belongs to the behavior of the symbol.

    A ``raise`` at the first level of a body gives ``HIGH``, and one in a conditional block
    ``MEDIUM``.
    """

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ExceptionEvidence(Enum):
    """Observation from which an exception is deduced."""

    RAISE = "raise"
    RERAISE = "reraise"
    DOCUMENTED_CONTRACT = "documented_contract"


@dataclass(frozen=True)
class ExtractedDocstring:
    """Docstring of a symbol, with the form of its literal in the source.

    `body_span` excludes the prefix and the quotes, and `literal_span` includes them.
    """

    body: str
    quote: Literal['"""', "'''"]
    string_prefix: str
    indentation: str
    body_span: TextSpan
    literal_span: TextSpan


@dataclass(frozen=True)
class ParameterFact:
    """Parameter of a signature, with its annotation and its default as source text."""

    name: str
    annotation: str | None
    default: str | None
    kind: Literal[
        "positional_only",
        "positional_or_keyword",
        "var_positional",
        "keyword_only",
        "var_keyword",
    ]


@dataclass(frozen=True)
class SignatureFacts:
    """Signature of a callable, with what its body returns and yields."""

    parameters: tuple[ParameterFact, ...]
    return_annotation: str | None
    returns_value: bool
    yields_value: bool


@dataclass(frozen=True)
class ExceptionFact:
    """Exception that the body of a callable raises.

    `type_name` is empty for a ``raise`` without an exception.
    """

    type_name: str
    evidence: ExceptionEvidence
    confidence: Confidence


@dataclass(frozen=True)
class WarningFact:
    """Warning that the body of a callable emits."""

    type_name: str
    confidence: Confidence


@dataclass(frozen=True)
class AttributeFact:
    """Attribute of a class, annotated in its body or assigned in its constructor."""

    name: str
    annotation: str | None
    defined_in_init: bool
    is_public: bool


@dataclass(frozen=True)
class ModuleSymbolFact:
    """Class or function defined at the first level of a module."""

    name: str
    kind: Literal["class", "function"]
    is_public: bool


@dataclass(frozen=True)
class RelatedTargets:
    """References of the symbols related to a target, None for each absent relation."""

    parent: SourceRef | None = None
    constructor: SourceRef | None = None
    property_getter: SourceRef | None = None


@dataclass(frozen=True)
class ExtractedTarget:
    """Documentable symbol with all the facts read from the source.

    `suppression_lines` holds the source lines whose comments may suppress rules for the symbol.
    """

    ref: SourceRef
    kind: TargetKind
    visibility: Visibility
    is_test_target: bool
    docstring: ExtractedDocstring | None
    signature: SignatureFacts | None
    exceptions: tuple[ExceptionFact, ...]
    warnings: tuple[WarningFact, ...]
    attributes: tuple[AttributeFact, ...]
    module_symbols: tuple[ModuleSymbolFact, ...]
    decorators: tuple[str, ...]
    related: RelatedTargets
    suppression_lines: tuple[str, ...] = ()
