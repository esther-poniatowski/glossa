"""Types for rule evaluation, diagnostics, and fix planning."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import TYPE_CHECKING, Callable, Mapping

from glossa.domain.contracts.core import (
    Severity,
    SourceRef,
    TargetKind,
    TextSpan,
    Visibility,
)
from glossa.domain.contracts.extraction import (
    AttributeFact,
    ExceptionFact,
    ExtractedDocstring,
    ExtractedTarget,
    ModuleSymbolFact,
    SignatureFacts,
    WarningFact,
)

if TYPE_CHECKING:
    from glossa.domain.models import DocstringSpan, ParsedDocstring


@dataclass(frozen=True)
class RuleOptionDescriptor:
    """Declares one option that a rule accepts."""

    key: str
    default: object
    validator: Callable[[object, str], object]


@dataclass(frozen=True)
class RelatedTargetSnapshot:
    """Description of a symbol related to the evaluated one, with its parsed docstring."""

    ref: SourceRef
    kind: TargetKind
    docstring: ParsedDocstring | None
    raw_docstring: ExtractedDocstring | None
    signature: SignatureFacts | None


@dataclass(frozen=True)
class ResolvedRelatedTargets:
    """Symbols related to the evaluated one, None for each absent relation."""

    parent: RelatedTargetSnapshot | None = None
    constructor: RelatedTargetSnapshot | None = None
    property_getter: RelatedTargetSnapshot | None = None


@dataclass(frozen=True)
class LintTarget:
    """Enriched target for rule evaluation.

    Wraps an ``ExtractedTarget`` with a parsed docstring and resolved
    related-target snapshots.  Explicitly typed properties forward known
    fields for static type safety.  ``__getattr__`` provides a safety net
    so that new ``ExtractedTarget`` fields are automatically available
    without requiring manual forwarding.
    """

    extracted: ExtractedTarget
    docstring: ParsedDocstring | None
    related: ResolvedRelatedTargets

    def __getattr__(self, name: str) -> object:
        """Delegate unknown attribute access to the underlying ExtractedTarget."""
        return getattr(self.extracted, name)

    @property
    def ref(self) -> SourceRef:
        """Identity of the symbol."""
        return self.extracted.ref

    @property
    def kind(self) -> TargetKind:
        """Kind of the symbol, on which the choice of the evaluated rules depends."""
        return self.extracted.kind

    @property
    def visibility(self) -> Visibility:
        """Visibility deduced from the name of the symbol."""
        return self.extracted.visibility

    @property
    def is_test_target(self) -> bool:
        """Whether the symbol belongs to the tests, from its name or its path."""
        return self.extracted.is_test_target

    @property
    def raw_docstring(self) -> ExtractedDocstring | None:
        """Docstring as extracted from the source, before its parsing."""
        return self.extracted.docstring

    @property
    def signature(self) -> SignatureFacts | None:
        """Signature of a callable, or None for a module or a class."""
        return self.extracted.signature

    @property
    def exceptions(self) -> tuple[ExceptionFact, ...]:
        """Exceptions that the body raises."""
        return self.extracted.exceptions

    @property
    def warnings(self) -> tuple[WarningFact, ...]:
        """Warnings that the body emits."""
        return self.extracted.warnings

    @property
    def attributes(self) -> tuple[AttributeFact, ...]:
        """Attributes of a class, empty for any other symbol."""
        return self.extracted.attributes

    @property
    def module_symbols(self) -> tuple[ModuleSymbolFact, ...]:
        """Classes and functions of a module, empty for any other symbol."""
        return self.extracted.module_symbols

    @property
    def decorators(self) -> tuple[str, ...]:
        """Source text of the decorators."""
        return self.extracted.decorators


@dataclass(frozen=True)
class RulePolicy:
    """Decision of the configuration about one rule on one file.

    `options` holds the values of all the options that the rule declares.
    """

    enabled: bool
    severity: Severity
    options: Mapping[str, object] = MappingProxyType({})


class EditKind(Enum):
    """Operation that an edit performs on its span."""

    INSERT = "insert"
    REPLACE = "replace"
    DELETE = "delete"


@dataclass(frozen=True)
class DocstringEdit:
    """Replacement, insertion or deletion of text in the body of a docstring.

    The offsets of `span` count from the start of the body.
    """

    kind: EditKind
    span: DocstringSpan | None
    text: str


@dataclass(frozen=True)
class FixPlan:
    """Edits that correct one issue of a docstring.

    `affected_rules` names the rules that must no longer report an issue after the edits.
    """

    description: str
    target: SourceRef
    edits: tuple[DocstringEdit, ...]
    affected_rules: tuple[str, ...]


@dataclass(frozen=True)
class Diagnostic:
    """Issue that a rule reports on a symbol.

    `span` is None when the issue has no location in the docstring, and `fix` when no correction is
    computed.
    """

    rule: str
    message: str
    severity: Severity
    target: SourceRef
    span: TextSpan | None
    fix: FixPlan | None = None
