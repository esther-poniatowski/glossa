<a id="adapters"></a>

# Adapters

User-facing adapters: CLI entry point, bootstrap wiring, and output formatters.

<a id="module-glossa.adapters.bootstrap"></a>

<a id="bootstrap"></a>

## Bootstrap

Assembly of the service from its configuration, its ports and its rules.

<a id="glossa.adapters.bootstrap.bootstrap"></a>

### glossa.adapters.bootstrap.bootstrap(base_path=None, config_path=None)

Build the fully-wired application service.

<a id="module-glossa.adapters.cli"></a>

<a id="cli"></a>

## CLI

Command-line interface of glossa.

<a id="commands"></a>

### Commands

lint : Report the docstring issues of Python source files.
fix : Apply the automatic fixes, or list them with `--dry-run` or `--check`.
info : Display version and platform diagnostics.

The exit status is 0 on success, 1 when a check finds a problem, and 2 on a
usage or configuration error, or when a file cannot be analyzed.

<a id="glossa.adapters.cli.EXIT_SUCCESS"></a>

### glossa.adapters.cli.EXIT_SUCCESS *= 0*

Exit status of a run that found nothing to report or to change.

<a id="glossa.adapters.cli.EXIT_PROBLEM"></a>

### glossa.adapters.cli.EXIT_PROBLEM *= 1*

Exit status of a run whose check found a problem.

<a id="glossa.adapters.cli.EXIT_ERROR"></a>

### glossa.adapters.cli.EXIT_ERROR *= 2*

Exit status of a usage or configuration error, or of a file that cannot be analyzed.

<a id="glossa.adapters.cli.main_callback"></a>

### glossa.adapters.cli.main_callback(ctx, version=<typer.models.OptionInfo object>)

Glossa - Python docstring linter for NumPy-style docstrings.

<a id="glossa.adapters.cli.lint"></a>

### glossa.adapters.cli.lint(paths=<typer.models.ArgumentInfo object>, root=<typer.models.OptionInfo object>, config=<typer.models.OptionInfo object>, select=<typer.models.OptionInfo object>, ignore=<typer.models.OptionInfo object>, output_format=<typer.models.OptionInfo object>, no_color=<typer.models.OptionInfo object>)

Lint Python source files for docstring issues.

The exit status is 0 without diagnostics, 1 with diagnostics, and 2 when a
path or a file cannot be analyzed.

<a id="glossa.adapters.cli.fix"></a>

### glossa.adapters.cli.fix(paths=<typer.models.ArgumentInfo object>, root=<typer.models.OptionInfo object>, config=<typer.models.OptionInfo object>, dry_run=<typer.models.OptionInfo object>, check=<typer.models.OptionInfo object>, yes=<typer.models.OptionInfo object>)

Apply automatic fixes to docstring issues.

The fixes rewrite source files, so the command asks for a confirmation on a
terminal; –yes answers it, and without a terminal and without –yes
the command stops with status 2. With –dry-run it changes nothing and
exits 0; with –check it changes nothing and exits 1 when a fix is
available. With fix.apply: never in the configuration it changes nothing
and lists the fixable issues. Applying exits 1 when a fix was skipped, and
2 when a path or a file cannot be analyzed.

<a id="glossa.adapters.cli.info"></a>

### glossa.adapters.cli.info()

Display version and platform diagnostics.

<a id="module-glossa.adapters.formatters"></a>

<a id="formatters"></a>

## Formatters

Rendering of diagnostics as text or as JSON.

<a id="glossa.adapters.formatters.format_text"></a>

### glossa.adapters.formatters.format_text(diagnostics, show_source=True, color=False)

Format diagnostics as human-readable text.

* **Parameters:**
  * **diagnostics** (*Sequence* *[*[*Diagnostic*](domain-contracts.md#glossa.domain.contracts.evaluation.Diagnostic) *]*) – Diagnostics to print, one per line.
  * **show_source** ([*bool*](https://docs.python.org/3/builtins/functions.html#bool)) – Add the name of the documented symbol to each line.
  * **color** ([*bool*](https://docs.python.org/3/builtins/functions.html#bool)) – Style each severity with the escape sequences of a terminal.
* **Returns:**
  Text of the report, which ends with the number of issues.
* **Return type:**
  [str](https://docs.python.org/3/builtins/stdtypes.html#str)

<a id="glossa.adapters.formatters.format_json"></a>

### glossa.adapters.formatters.format_json(diagnostics)

Format diagnostics as JSON.
