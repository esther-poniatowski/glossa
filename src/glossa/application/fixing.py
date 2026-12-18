"""Source-level fix orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from glossa.application.configuration import GlossaConfig
from glossa.application.linting import AnalyzedFile, AnalyzedTarget
from glossa.domain.contracts import EditKind, ExtractedDocstring, FixPlan, SourceRef
from glossa.domain.fixes import intervals_overlap


class FixRejectionReason(Enum):
    """Cause for which a fix is not applied.

    ``CONFLICT`` designates an overlap with a fix already accepted, ``UNSUPPORTED`` a fix whose
    target or whose span is missing, and ``VALIDATION_FAILED`` an edited source that still has the
    issue.
    """

    CONFLICT = "conflict"
    UNSUPPORTED = "unsupported"
    VALIDATION_FAILED = "validation_failed"


@dataclass(frozen=True)
class FixRejection:
    """Fix that was not applied, with the cause and its explanation."""

    plan: FixPlan
    reason: FixRejectionReason
    details: str


@dataclass(frozen=True)
class FixTransformation:
    """Pure fix computation result: edited source and plan bookkeeping, no I/O."""

    source_id: str
    accepted: tuple[FixPlan, ...]
    rejected: tuple[FixRejection, ...]
    edited_source: str


@dataclass(frozen=True)
class FixResult:
    """Outcome of the fixes of one file, after the validation of the edited source."""

    source_id: str
    applied: tuple[FixPlan, ...]
    rejected: tuple[FixRejection, ...]
    validation_passed: bool


@dataclass(frozen=True)
class _SourceEdit:
    """Edit located by its offsets in the whole source text."""

    kind: EditKind
    start_offset: int
    end_offset: int
    text: str


@dataclass(frozen=True)
class _ResolvedFixPlan:
    """Fix whose edits are located in the whole source text."""

    plan: FixPlan
    target: SourceRef
    edits: tuple[_SourceEdit, ...]


def apply_fixes(
    analyzed_files: tuple[AnalyzedFile, ...],
    # Public parameter: the service applies the policy of the configuration to the result.
    config: GlossaConfig,  # pylint: disable=unused-argument
) -> tuple[FixTransformation, ...]:
    """Compute source-level fixes for analyzed files without applying or validating them."""
    results: list[FixTransformation] = []

    for analyzed_file in analyzed_files:
        fix_plans = [
            diagnostic.fix
            for target in analyzed_file.targets
            for diagnostic in target.diagnostics
            if diagnostic.fix is not None
        ]
        if not fix_plans:
            continue

        resolved: list[_ResolvedFixPlan] = []
        rejected: list[FixRejection] = []
        for plan in fix_plans:
            analyzed_target = _find_target(analyzed_file, plan.target)
            if analyzed_target is None or analyzed_target.lint_target.raw_docstring is None:
                rejected.append(
                    FixRejection(
                        plan=plan,
                        reason=FixRejectionReason.UNSUPPORTED,
                        details="Fix target is missing an extracted docstring body.",
                    )
                )
                continue
            try:
                resolved.append(
                    _resolve_fix_plan(
                        analyzed_file.source_text,
                        analyzed_target.lint_target.raw_docstring,
                        plan,
                    )
                )
            except ValueError as exc:
                rejected.append(
                    FixRejection(
                        plan=plan,
                        reason=FixRejectionReason.UNSUPPORTED,
                        details=str(exc),
                    )
                )

        accepted, conflict_rejections = _partition_conflicts(tuple(resolved))
        rejected.extend(conflict_rejections)

        if not accepted:
            results.append(
                FixTransformation(
                    source_id=analyzed_file.source_id,
                    accepted=(),
                    rejected=tuple(rejected),
                    edited_source=analyzed_file.source_text,
                )
            )
            continue

        edited_source = _apply_source_edits(
            analyzed_file.source_text,
            tuple(source_edit for rplan in accepted for source_edit in rplan.edits),
        )

        results.append(
            FixTransformation(
                source_id=analyzed_file.source_id,
                accepted=tuple(rplan.plan for rplan in accepted),
                rejected=tuple(rejected),
                edited_source=edited_source,
            )
        )

    return tuple(results)


def _find_target(analyzed_file: AnalyzedFile, target_ref: SourceRef) -> AnalyzedTarget | None:
    """Return the analyzed target that a reference designates.

    Parameters
    ----------
    analyzed_file : AnalyzedFile
        File to search.
    target_ref : SourceRef
        Reference of the target.

    Returns
    -------
    AnalyzedTarget | None
        The target, or None when the file holds no target with this reference.
    """
    for target in analyzed_file.targets:
        if target.lint_target.ref == target_ref:
            return target
    return None


def _resolve_fix_plan(
    source_text: str,
    docstring: ExtractedDocstring,
    plan: FixPlan,
) -> _ResolvedFixPlan:
    """Convert the edits of a fix from offsets in the docstring to offsets in the source text.

    Parameters
    ----------
    source_text : str
        Text of the file.
    docstring : ExtractedDocstring
        Docstring to which the edits apply.
    plan : FixPlan
        Fix to convert.

    Returns
    -------
    _ResolvedFixPlan
        The fix with its edits located in the source text.

    Raises
    ------
    ValueError
        If an edit has no span.
    """
    line_offsets = _line_offsets(source_text)
    body_start = _offset_for_position(
        line_offsets,
        docstring.body_span.start.line,
        docstring.body_span.start.column,
    )

    source_edits: list[_SourceEdit] = []
    for edit in plan.edits:
        if edit.span is None:
            raise ValueError("Edit is missing an explicit docstring span.")
        start = body_start + edit.span.start_offset
        end = body_start + edit.span.end_offset
        source_edits.append(
            _SourceEdit(
                kind=edit.kind,
                start_offset=start,
                end_offset=end,
                text=edit.text,
            )
        )

    return _ResolvedFixPlan(
        plan=plan,
        target=plan.target,
        edits=tuple(source_edits),
    )


def _partition_conflicts(
    plans: tuple[_ResolvedFixPlan, ...],
) -> tuple[tuple[_ResolvedFixPlan, ...], tuple[FixRejection, ...]]:
    """Separate the fixes that can be applied together from those that overlap them.

    The first fix of an overlapping group is accepted, and each later one is rejected.

    Parameters
    ----------
    plans : tuple[_ResolvedFixPlan, ...]
        Fixes of one file, in the order of their diagnostics.

    Returns
    -------
    tuple[tuple[_ResolvedFixPlan, ...], tuple[FixRejection, ...]]
        The accepted fixes, and the rejections of the others.
    """
    accepted: list[_ResolvedFixPlan] = []
    rejected: list[FixRejection] = []

    for candidate in plans:
        if any(_plans_overlap(candidate, existing) for existing in accepted):
            rejected.append(
                FixRejection(
                    plan=candidate.plan,
                    reason=FixRejectionReason.CONFLICT,
                    details="Fix overlaps with an earlier accepted source edit.",
                )
            )
            continue
        accepted.append(candidate)

    return tuple(accepted), tuple(rejected)


def _plans_overlap(a: _ResolvedFixPlan, b: _ResolvedFixPlan) -> bool:
    return any(_edits_overlap(left, right) for left in a.edits for right in b.edits)


def _edits_overlap(a: _SourceEdit, b: _SourceEdit) -> bool:
    return intervals_overlap(a.start_offset, a.end_offset, b.start_offset, b.end_offset)


def _apply_source_edits(source_text: str, edits: tuple[_SourceEdit, ...]) -> str:
    """Apply edits to a source text, from the last one to the first one.

    This order keeps the offsets of the remaining edits valid.

    Parameters
    ----------
    source_text : str
        Text to edit.
    edits : tuple[_SourceEdit, ...]
        Edits without overlap.

    Returns
    -------
    str
        The edited text.
    """
    ordered = sorted(edits, key=lambda edit: edit.start_offset, reverse=True)
    result = source_text
    for edit in ordered:
        if edit.kind is EditKind.REPLACE:
            result = result[: edit.start_offset] + edit.text + result[edit.end_offset :]
        elif edit.kind is EditKind.DELETE:
            result = result[: edit.start_offset] + result[edit.end_offset :]
        elif edit.kind is EditKind.INSERT:
            result = result[: edit.start_offset] + edit.text + result[edit.start_offset :]
    return result


def _line_offsets(source_text: str) -> list[int]:
    """Return the offset at which each line of a source text starts.

    Parameters
    ----------
    source_text : str
        Text to scan.

    Returns
    -------
    list[int]
        One offset per line, the first one being 0.
    """
    offsets = [0]
    for idx, char in enumerate(source_text):
        if char == "\n":
            offsets.append(idx + 1)
    return offsets


def _offset_for_position(line_offsets: list[int], line: int, column: int) -> int:
    return line_offsets[line - 1] + column
