"""Rule system for docstring linting."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from glossa.domain.contracts import (
    Diagnostic,
    ExtractedDocstring,
    FixPlan,
    LintTarget,
    RuleOptionDescriptor,
    RulePolicy,
    Severity,
    TargetKind,
    TextPosition,
    TextSpan,
)
from glossa.domain.models import DocstringSpan

if TYPE_CHECKING:
    pass


@dataclass(frozen=True)
class RuleMetadata:
    """Description of a rule, from which the application decides where to evaluate it.

    The rule is evaluated on the kinds of symbols of `applies_to` only. With `requires_docstring` or
    `requires_signature`, it is not evaluated on a symbol that lacks one.
    """

    name: str
    group: str
    description: str
    default_severity: Severity
    applies_to: frozenset[TargetKind]
    fixable: bool
    requires_docstring: bool = True
    requires_signature: bool = False
    option_schema: tuple[RuleOptionDescriptor, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class RuleContext:
    """Settings that a rule receives at each evaluation.

    `section_order` lists the section titles in the order that the configuration imposes.
    """

    policy: RulePolicy
    section_order: tuple[str, ...] = field(default_factory=tuple)


class Rule(Protocol):
    """Interface of a lint rule."""

    metadata: RuleMetadata

    def evaluate(
        self,
        target: LintTarget,
        context: RuleContext,
    ) -> tuple[Diagnostic, ...]:
        """Report the issues of one symbol.

        Parameters
        ----------
        target : LintTarget
            Symbol with its docstring and its signature.
        context : RuleContext
            Severity and options that the configuration gives to the rule.

        Returns
        -------
        tuple[Diagnostic, ...]
            Issues found, empty when the symbol conforms to the rule.
        """
        ...


# ---------------------------------------------------------------------------
# DocstringSpan → TextSpan conversion
# ---------------------------------------------------------------------------


def _docstring_offset_to_text_position(
    body: str,
    offset: int,
    body_start: TextPosition,
) -> TextPosition:
    """Convert an offset in the body of a docstring into a position in the file.

    Parameters
    ----------
    body : str
        Body of the docstring.
    offset : int
        Number of characters from the start of the body.
    body_start : TextPosition
        Position of the body in the file.

    Returns
    -------
    TextPosition
        Line and column in the file.
    """
    text_before = body[:offset]
    newlines = text_before.count("\n")
    if newlines == 0:
        return TextPosition(
            line=body_start.line,
            column=body_start.column + offset,
        )
    last_newline = text_before.rfind("\n")
    col = offset - last_newline - 1
    return TextPosition(line=body_start.line + newlines, column=col)


def _docstring_span_to_text_span(
    span: DocstringSpan,
    raw_doc: ExtractedDocstring,
) -> TextSpan:
    """Convert a region of the body of a docstring into a region of the file.

    Parameters
    ----------
    span : DocstringSpan
        Region of the body.
    raw_doc : ExtractedDocstring
        Docstring with the location of its body.

    Returns
    -------
    TextSpan
        Region in the file.
    """
    body = raw_doc.body
    start = _docstring_offset_to_text_position(body, span.start_offset, raw_doc.body_span.start)
    end = _docstring_offset_to_text_position(body, span.end_offset, raw_doc.body_span.start)
    return TextSpan(start=start, end=end)


# ---------------------------------------------------------------------------
# Diagnostic factory
# ---------------------------------------------------------------------------


def make_diagnostic(
    rule: Rule,
    target: LintTarget,
    context: RuleContext,
    message: str,
    span: DocstringSpan | TextSpan | None = None,
    fix: FixPlan | None = None,
) -> Diagnostic:
    """Build a Diagnostic with invariants enforced.

    Converts any ``DocstringSpan`` to a file-level ``TextSpan`` using the
    target's raw docstring body span.  ``Diagnostic.span`` is always
    ``TextSpan | None``.
    """
    normalized: TextSpan | None
    if isinstance(span, DocstringSpan):
        raw_doc = target.extracted.docstring
        if raw_doc is not None:
            normalized = _docstring_span_to_text_span(span, raw_doc)
        else:
            normalized = None
    else:
        normalized = span

    return Diagnostic(
        rule=rule.metadata.name,
        message=message,
        severity=context.policy.severity,
        target=target.ref,
        span=normalized,
        fix=fix,
    )
