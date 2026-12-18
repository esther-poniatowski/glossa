"""Rendering of diagnostics as text or as JSON."""

from __future__ import annotations

import json
from typing import Sequence

import typer

from glossa.domain.contracts import Diagnostic, Severity

_SEVERITY_COLORS: dict[Severity, str] = {
    Severity.ERROR: typer.colors.RED,
    Severity.WARNING: typer.colors.YELLOW,
    Severity.CONVENTION: typer.colors.CYAN,
}


def format_text(
    diagnostics: Sequence[Diagnostic],
    show_source: bool = True,
    color: bool = False,
) -> str:
    """Format diagnostics as human-readable text.

    Parameters
    ----------
    diagnostics : Sequence[Diagnostic]
        Diagnostics to print, one per line.
    show_source : bool
        Add the name of the documented symbol to each line.
    color : bool
        Style each severity with the escape sequences of a terminal.

    Returns
    -------
    str
        Text of the report, which ends with the number of issues.
    """
    if not diagnostics:
        return "All checks passed."

    lines: list[str] = []
    for diag in diagnostics:
        source_id = diag.target.source_id
        symbol = ".".join(diag.target.symbol_path) if diag.target.symbol_path else ""

        location = source_id
        if diag.span is not None:
            location += f":{diag.span.start.line}:{diag.span.start.column}"

        sev = diag.severity.value.upper()
        if color:
            sev = typer.style(sev, fg=_SEVERITY_COLORS[diag.severity])

        line = f"{location}: {sev} {diag.rule} {diag.message}"
        if show_source and symbol:
            line += f" [{symbol}]"
        if diag.fix is not None:
            line += " (fixable)"
        lines.append(line)

    lines.append("")
    lines.append(f"Found {len(diagnostics)} issue(s).")
    return "\n".join(lines)


def format_json(diagnostics: Sequence[Diagnostic]) -> str:
    """Format diagnostics as JSON."""
    items = []
    for diag in diagnostics:
        item: dict[str, object] = {
            "rule": diag.rule,
            "message": diag.message,
            "severity": diag.severity.value,
            "source_id": diag.target.source_id,
            "symbol_path": list(diag.target.symbol_path),
        }
        if diag.span is not None:
            item["location"] = {
                "start_line": diag.span.start.line,
                "start_column": diag.span.start.column,
                "end_line": diag.span.end.line,
                "end_column": diag.span.end.column,
            }
        item["fixable"] = diag.fix is not None
        items.append(item)

    return json.dumps({"diagnostics": items, "count": len(items)}, indent=2)
