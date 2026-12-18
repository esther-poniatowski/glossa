"""Tests for the command-line interface of glossa."""

from __future__ import annotations

from pathlib import Path

import pytest
from rich.console import Console
from typer.testing import CliRunner

from glossa import __version__
from glossa.adapters import cli
from glossa.adapters.bootstrap import bootstrap
from glossa.adapters.cli import EXIT_ERROR, EXIT_PROBLEM, EXIT_SUCCESS, app

SOURCE = '"""Module summary."""\n\n\ndef f():\n    """Return one"""\n    return 1\n'
FIXED = '"""Module summary."""\n\n\ndef f():\n    """Return one."""\n    return 1\n'


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    """A project whose configuration file selects one fixable rule, entered from `src`."""
    (tmp_path / "glossa.yml").write_text("rules:\n  select: [missing-period]\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "m.py").write_text(SOURCE, encoding="utf-8")
    monkeypatch.chdir(tmp_path / "src")
    monkeypatch.delenv("GLOSSA_ROOT", raising=False)
    return tmp_path


runner = CliRunner()


def test_version_short_form() -> None:
    result = runner.invoke(app, ["-v"])
    assert result.exit_code == EXIT_SUCCESS
    assert result.output.strip() == __version__


def test_lint_reads_paths_from_current_folder(project) -> None:
    result = runner.invoke(app, ["lint", "m.py", "--format", "json"])
    assert result.exit_code == EXIT_PROBLEM
    assert "src/m.py" in result.output


def test_lint_retires_short_format_option(project) -> None:
    assert runner.invoke(app, ["lint", "m.py", "-f", "json"]).exit_code == EXIT_ERROR


def test_lint_missing_path_is_an_error(project) -> None:
    assert runner.invoke(app, ["lint", "missing.py"]).exit_code == EXIT_ERROR


def test_absent_explicit_settings_file_is_an_error(project) -> None:
    result = runner.invoke(app, ["lint", "m.py", "--config", "absent.yml"])
    assert result.exit_code == EXIT_ERROR


def test_fix_dry_run_changes_nothing_and_exits_zero(project) -> None:
    result = runner.invoke(app, ["fix", "--dry-run"])
    assert result.exit_code == EXIT_SUCCESS
    assert "missing-period" in result.output
    assert (project / "src" / "m.py").read_text(encoding="utf-8") == SOURCE


def test_fix_check_changes_nothing_and_exits_one(project) -> None:
    assert runner.invoke(app, ["fix", "--check"]).exit_code == EXIT_PROBLEM
    assert (project / "src" / "m.py").read_text(encoding="utf-8") == SOURCE


def test_fix_without_terminal_and_without_yes_stops(project) -> None:
    result = runner.invoke(app, ["fix"])
    assert result.exit_code == EXIT_ERROR
    assert (project / "src" / "m.py").read_text(encoding="utf-8") == SOURCE


def test_fix_with_yes_applies(project) -> None:
    assert runner.invoke(app, ["fix", "--yes"]).exit_code == EXIT_SUCCESS
    assert (project / "src" / "m.py").read_text(encoding="utf-8") == FIXED


def test_fix_on_terminal_asks_for_confirmation(project, monkeypatch) -> None:
    monkeypatch.setattr(cli, "_interactive", lambda: True)
    declined = runner.invoke(app, ["fix"], input="n\n")
    assert declined.exit_code != EXIT_SUCCESS
    assert (project / "src" / "m.py").read_text(encoding="utf-8") == SOURCE
    assert runner.invoke(app, ["fix"], input="y\n").exit_code == EXIT_SUCCESS
    assert (project / "src" / "m.py").read_text(encoding="utf-8") == FIXED


def test_check_command_is_retired(project) -> None:
    assert runner.invoke(app, ["check"]).exit_code == EXIT_ERROR


def test_root_option_reads_settings_of_that_root(project, tmp_path_factory, monkeypatch) -> None:
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    monkeypatch.chdir(elsewhere)
    result = runner.invoke(app, ["fix", "--check", "--root", str(project)])
    assert result.exit_code == EXIT_PROBLEM


def _configure(project: Path, text: str) -> None:
    (project / "glossa.yml").write_text(
        "rules:\n  select: [missing-period]\n" + text, encoding="utf-8"
    )


def test_lint_colors_the_severity_on_a_terminal(project, monkeypatch) -> None:
    monkeypatch.delenv("NO_COLOR", raising=False)
    result = runner.invoke(app, ["lint", "m.py"], color=True)
    assert "\x1b[" in result.output


def test_lint_no_color_option_disables_colors(project, monkeypatch) -> None:
    monkeypatch.delenv("NO_COLOR", raising=False)
    result = runner.invoke(app, ["lint", "m.py", "--no-color"], color=True)
    assert result.exit_code == EXIT_PROBLEM
    assert "\x1b[" not in result.output


def test_lint_reads_the_color_of_the_configuration(project, monkeypatch) -> None:
    monkeypatch.delenv("NO_COLOR", raising=False)
    _configure(project, "output:\n  color: false\n")
    assert "\x1b[" not in runner.invoke(app, ["lint", "m.py"], color=True).output


def test_lint_respects_the_no_color_variable(project, monkeypatch) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    assert "\x1b[" not in runner.invoke(app, ["lint", "m.py"], color=True).output


@pytest.mark.parametrize(
    "args",
    [["missing.py"], ["m.py", "--config", "absent.yml"]],
    ids=["issue", "startup-error"],
)
def test_no_color_option_covers_the_messages(project, monkeypatch, args) -> None:
    terminal = Console(stderr=True, force_terminal=True, color_system="standard", no_color=False)
    monkeypatch.setattr(cli, "error_console", terminal)
    assert "\x1b[3" in runner.invoke(app, ["lint", *args], color=True).output
    assert "\x1b[3" not in runner.invoke(app, ["lint", *args, "--no-color"], color=True).output


def test_fix_reads_the_color_of_the_configuration(project, monkeypatch) -> None:
    terminal = Console(force_terminal=True, color_system="standard", no_color=False)
    monkeypatch.setattr(cli, "console", terminal)
    _configure(project, "fix:\n  enabled: false\n")
    assert "\x1b[33m" in runner.invoke(app, ["fix", "--yes"], color=True).output
    _configure(project, "fix:\n  enabled: false\noutput:\n  color: false\n")
    assert "\x1b[33m" not in runner.invoke(app, ["fix", "--yes"], color=True).output


@pytest.mark.parametrize("args", [["--yes"], []], ids=["yes", "no-terminal"])
def test_fix_never_applies_and_reports_no_fix(project, args) -> None:
    _configure(project, "fix:\n  apply: never\n")
    result = runner.invoke(app, ["fix", *args])
    assert result.exit_code == EXIT_SUCCESS
    assert "Applied" not in result.output
    assert "missing-period" in result.output
    assert "never" in result.output
    assert (project / "src" / "m.py").read_text(encoding="utf-8") == SOURCE


def test_fix_never_keeps_the_status_of_check(project) -> None:
    _configure(project, "fix:\n  apply: never\n")
    assert runner.invoke(app, ["fix", "--check"]).exit_code == EXIT_PROBLEM


@pytest.mark.parametrize(("mode", "applied"), [("never", 0), ("safe", 1), ("unsafe", 1)])
def test_service_counts_the_fixes_written(project, mode, applied) -> None:
    _configure(project, f"fix:\n  apply: {mode}\n")
    result = bootstrap(project).fix_paths(["src"])
    assert len(result.fixable_diagnostics) == 1
    assert result.applied_count == applied
    assert result.rejected_count == 0
    written = (project / "src" / "m.py").read_text(encoding="utf-8")
    assert written == (FIXED if applied else SOURCE)
