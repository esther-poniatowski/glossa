# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Descriptive rule names replace numeric codes as the sole rule identifier. Rules are
  identified by readable kebab-case names (e.g. `missing-period`,
  `undocumented-parameter`) and organized into groups (`presence`, `prose`, `structure`,
  `typed-entries`, `anti-patterns`).
- Group-based rule selection: `--select presence,prose` or in config
  `select = ["presence", "prose"]`.
- `Usage` recognized as a built-in prose section, placed between Attributes and Notes in
  the default section order.
- `Arguments` and `Args` recognized as aliases for the `Parameters` section header.
- Configurable section aliases via `parsing.section_aliases` in the configuration file to map
  custom section titles to known kinds.
- Support for linting external projects via absolute paths.
- `RuleMetadata` now has `name` (descriptive identifier) and `group` (category) fields.
- Option `--root`, `-r` of `lint` and `fix`, and environment variable `GLOSSA_ROOT`: the
  root is resolved from the option, then the variable, then the nearest ancestor of the
  current folder holding a configuration file, then the current folder.
- Option `--check` of `fix`: it changes no file and exits with status 1 when a fix is
  available.
- Option `--yes` of `fix`: `fix` rewrites source files, so it asks for a confirmation on
  a terminal; `--yes` answers it, and without a terminal and without `--yes` the command
  stops with status 2.

### Changed

- `Diagnostic.rule` replaces `Diagnostic.code` as the diagnostic identifier field.
- `ParseIssue.kind` replaces `ParseIssue.code`.
- Rule classes renamed from numeric convention (D100) to descriptive PascalCase
  (MissingModuleDocstring).
- `non-imperative-summary` rule now applies only to callables (function, method,
  property), not classes or modules. NumPy style permits noun phrases for class
  docstrings.
- `first-person-voice` and `second-person-voice` rules now skip code blocks (interactive
  prompts, RST code-block directives) to avoid false positives on identifiers.
- `missing-blank-after-summary` rule now checks relative to the parsed summary span,
  preventing false positives on docstrings with leading reST title headers.
- Summary extraction skips leading reST title+underline headers (e.g.
  `module.name\n==========`).
- Default `rules.ignore` now includes `examples-in-non-entry-module`.
- CLI `--select` and `--ignore` accept rule names and group names instead of numeric
  codes.
- Default path fallback extracted to `DEFAULT_PATHS` constant.
- The configuration file is `glossa.yml` (YAML) or `glossa.toml` (TOML), read from
  `config/tools/` below the root or from the root itself; two existing configuration files
  are an error that names both. A TOML configuration file holds its tables at the top level.
- A path given on the command line is read from the current folder; a path or glob
  written in the configuration file is read from the root. Without a path argument, `src`
  below the root is analyzed.
- `fix --dry-run` exits with status 0.
- A missing path or a file that cannot be analyzed exits with status 2 instead of 4.

### Removed

- Numeric rule codes (D100, D201, etc.) — no longer recognized in any context.
- `create_linter()` backward-compatible alias — use `bootstrap()` directly.
- `SectionParser` class and `extra_parsers` parameter from the public parsing API.
- Short option `-f` of `lint`: use `--format`.
- Command `check`: use `fix --check`.
- Configuration file `.glossa.yaml`: rename it `glossa.yml`, at the root or in `config/tools/`.
- Table `[tool.glossa]` of `pyproject.toml`: move its content to `glossa.toml`, with the
  prefix `tool.glossa.` removed from each table name.
- Exit status 4.

### Fixed

- CLI crash from Typer/Click incompatibility with variadic argument defaults.
- `FileDiscovery` and `LocalFilePort` failing on absolute paths outside the project
  tree.
- Rich markup collision in `fix --dry-run` output when source paths contain brackets.
- CLI crash, with status 1, when a path or a file could not be analyzed: the warnings
  are now written to the standard error.
- **Breaking:** The option `include_private_helpers` of `missing-callable-docstring` has an
  effect: a project that sets it to `true` receives a diagnostic for each undocumented
  callable whose name starts with an underscore.
- `output.color` and `--no-color` have an effect: `lint` colors the severities on a
  terminal, unless one of them or the environment variable `NO_COLOR` disables the colors.
  They also cover the messages of `lint` on the standard error, and `output.color` those of
  `fix`.
- **Breaking:** With `fix.apply: never`, `fix` lists the fixable issues, states that no fix is
  applied and asks for no confirmation, instead of reporting the fixes as applied.
  `FixRunResult.applied_count` is then 0.
- A section alias that replaces a built-in title no longer holds for the later parses of
  the same process.
