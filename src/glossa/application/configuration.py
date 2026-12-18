"""Typed configuration models and validation."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from types import MappingProxyType
from typing import Mapping, Sequence

from glossa.domain.contracts import Severity
from glossa.errors import ConfigurationError

DEFAULT_PATHS: tuple[str, ...] = ("src",)

DEFAULT_RULE_SELECT = ("presence", "prose", "structure", "typed-entries", "anti-patterns")

DEFAULT_RULE_IGNORE: tuple[str, ...] = ("examples-in-non-entry-module",)

DEFAULT_SECTION_ORDER: tuple[str, ...] = (
    "Parameters",
    "Returns",
    "Yields",
    "Raises",
    "Warns",
    "Attributes",
    "Usage",
    "Notes",
    "Warnings",
    "See Also",
    "Examples",
    "Classes",
    "Functions",
)


class OutputFormat(Enum):
    """Form in which the diagnostics are printed."""

    TEXT = "text"
    JSON = "json"


class FixApplyMode(Enum):
    """Policy deciding whether the computed fixes are written to the files.

    ``NEVER`` computes the fixes without writing them. ``SAFE`` and ``UNSAFE`` write the same
    fixes, because no rule marks a fix as unsafe.
    """

    NEVER = "never"
    SAFE = "safe"
    UNSAFE = "unsafe"


@dataclass(frozen=True)
class RuleSelection:
    """Selection of the rules and settings that each of them receives.

    A name in `select`, `ignore` or `per_file_ignores` designates a rule or a group of rules, and
    the keys of `per_file_ignores` are glob patterns of source files.
    """

    select: tuple[str, ...]
    ignore: tuple[str, ...]
    severity_overrides: Mapping[str, Severity]
    per_file_ignores: Mapping[str, tuple[str, ...]]
    rule_options: Mapping[str, Mapping[str, object]]
    section_order: tuple[str, ...]


@dataclass(frozen=True)
class SuppressionPolicy:
    """Recognition of the comments that suppress rules in the source.

    `directive_prefix` is the text that precedes the names of the rules in such a comment.
    """

    inline_enabled: bool
    directive_prefix: str


@dataclass(frozen=True)
class FixPolicy:
    """Conditions under which the fixes are computed, written and checked.

    With `validate_after_apply`, the fixes of a file are rejected when one of the rules that they
    address still reports an issue in the edited source.
    """

    enabled: bool
    # Public field, named like the key of the configuration file.
    apply: FixApplyMode  # pylint: disable=disallowed-name
    validate_after_apply: bool


@dataclass(frozen=True)
class OutputOptions:
    """Presentation of the diagnostics in the terminal.

    `show_source` adds the name of the documented symbol to each line.
    """

    format: OutputFormat
    color: bool
    show_source: bool


@dataclass(frozen=True)
class ParsingOptions:
    """Settings of the docstring parser.

    `section_aliases` maps a custom section title to the built-in title that it stands for.
    """

    section_aliases: Mapping[str, str]


@dataclass(frozen=True)
class GlossaConfig:
    """Complete and validated configuration of a run."""

    rules: RuleSelection
    suppressions: SuppressionPolicy
    fix: FixPolicy
    output: OutputOptions
    parsing: ParsingOptions


def resolve_config(raw: Mapping[str, object]) -> GlossaConfig:
    """Validate a raw config mapping and return typed configuration."""
    rules_raw = _mapping(raw.get("rules", {}), "rules")
    suppressions_raw = _mapping(raw.get("suppressions", {}), "suppressions")
    fix_raw = _mapping(raw.get("fix", {}), "fix")
    output_raw = _mapping(raw.get("output", {}), "output")
    parsing_raw = _mapping(raw.get("parsing", {}), "parsing")

    severity_overrides_raw = _mapping(
        rules_raw.get("severity_overrides", {}), "rules.severity_overrides"
    )
    per_file_ignores_raw = _mapping(rules_raw.get("per_file_ignores", {}), "rules.per_file_ignores")
    rule_options_raw = _mapping(rules_raw.get("rule_options", {}), "rules.rule_options")

    rules = RuleSelection(
        select=_string_tuple(
            rules_raw.get("select", DEFAULT_RULE_SELECT),
            "rules.select",
        ),
        ignore=_string_tuple(rules_raw.get("ignore", DEFAULT_RULE_IGNORE), "rules.ignore"),
        severity_overrides=_freeze_mapping(
            {
                code: _enum_member(Severity, value, f"rules.severity_overrides.{code}")
                for code, value in severity_overrides_raw.items()
            }
        ),
        per_file_ignores=_freeze_mapping(
            {
                pattern: _string_tuple(codes, f"rules.per_file_ignores.{pattern}")
                for pattern, codes in per_file_ignores_raw.items()
            }
        ),
        rule_options=_freeze_mapping(
            {
                code: _freeze_mapping(_mapping(value, f"rules.rule_options.{code}"))
                for code, value in rule_options_raw.items()
            }
        ),
        section_order=_string_tuple(
            rules_raw.get("section_order", DEFAULT_SECTION_ORDER),
            "rules.section_order",
        ),
    )

    suppressions = SuppressionPolicy(
        inline_enabled=_bool(
            suppressions_raw.get("inline_enabled", True),
            "suppressions.inline_enabled",
        ),
        directive_prefix=_string(
            suppressions_raw.get("directive_prefix", "glossa: ignore="),
            "suppressions.directive_prefix",
        ),
    )

    fix = FixPolicy(
        enabled=_bool(fix_raw.get("enabled", True), "fix.enabled"),
        apply=_enum_member(
            FixApplyMode, fix_raw.get("apply", FixApplyMode.SAFE.value), "fix.apply"
        ),
        validate_after_apply=_bool(
            fix_raw.get("validate_after_apply", True),
            "fix.validate_after_apply",
        ),
    )

    output = OutputOptions(
        format=_enum_member(
            OutputFormat,
            output_raw.get("format", OutputFormat.TEXT.value),
            "output.format",
        ),
        color=_bool(output_raw.get("color", True), "output.color"),
        show_source=_bool(output_raw.get("show_source", True), "output.show_source"),
    )

    section_aliases_raw = _mapping(
        parsing_raw.get("section_aliases", {}), "parsing.section_aliases"
    )
    section_aliases: dict[str, str] = {}
    for alias, target in section_aliases_raw.items():
        section_aliases[_string(alias, "parsing.section_aliases key")] = _string(
            target, f"parsing.section_aliases.{alias}"
        )

    parsing = ParsingOptions(
        section_aliases=_freeze_mapping(section_aliases),
    )

    return GlossaConfig(
        rules=rules,
        suppressions=suppressions,
        fix=fix,
        output=output,
        parsing=parsing,
    )


def config_with_overrides(
    config: GlossaConfig,
    *,
    select: Sequence[str] | None = None,
    ignore: Sequence[str] | None = None,
    output_format: OutputFormat | None = None,
    color: bool | None = None,
) -> GlossaConfig:
    """Return a copy of *config* with CLI-style overrides applied."""
    rules = config.rules
    output = config.output

    if select is not None or ignore is not None:
        rules = replace(
            rules,
            select=tuple(select) if select is not None else rules.select,
            ignore=tuple(ignore) if ignore is not None else rules.ignore,
        )

    if output_format is not None or color is not None:
        output = replace(
            output,
            format=output_format or output.format,
            color=color if color is not None else output.color,
        )

    if rules is config.rules and output is config.output:
        return config

    return replace(config, rules=rules, output=output)


def _mapping(value: object, path: str) -> Mapping[str, object]:
    """Return a configuration value that must be a mapping, where None stands for an empty one.

    Parameters
    ----------
    value : object
        Value read from the configuration.
    path : str
        Dotted path of the value, for the error message.

    Returns
    -------
    Mapping[str, object]
        The mapping itself, or an empty mapping.

    Raises
    ------
    ConfigurationError
        If the value is of another type.
    """
    if value is None:
        return {}
    if isinstance(value, Mapping):
        return value
    raise ConfigurationError(f"{path} must be a mapping.")


def _string(value: object, path: str) -> str:
    """Return a configuration value that must be a string.

    Parameters
    ----------
    value : object
        Value read from the configuration.
    path : str
        Dotted path of the value, for the error message.

    Returns
    -------
    str
        The value.

    Raises
    ------
    ConfigurationError
        If the value is of another type.
    """
    if isinstance(value, str):
        return value
    raise ConfigurationError(f"{path} must be a string.")


def _bool(value: object, path: str) -> bool:
    """Return a configuration value that must be a boolean.

    Parameters
    ----------
    value : object
        Value read from the configuration.
    path : str
        Dotted path of the value, for the error message.

    Returns
    -------
    bool
        The value.

    Raises
    ------
    ConfigurationError
        If the value is of another type.
    """
    if isinstance(value, bool):
        return value
    raise ConfigurationError(f"{path} must be a boolean.")


def _string_tuple(value: object, path: str) -> tuple[str, ...]:
    """Return a configuration value that must be a sequence of strings.

    A bare string is rejected, because it would be read as a sequence of characters.

    Parameters
    ----------
    value : object
        Value read from the configuration.
    path : str
        Dotted path of the value, for the error message.

    Returns
    -------
    tuple[str, ...]
        The strings, in the order of the configuration.

    Raises
    ------
    ConfigurationError
        If the value is not a sequence, or holds an item that is not a string.
    """
    if isinstance(value, str):
        raise ConfigurationError(f"{path} must be a sequence of strings, not a string.")
    if not isinstance(value, Sequence):
        raise ConfigurationError(f"{path} must be a sequence of strings.")
    strings: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ConfigurationError(f"{path} must contain only strings.")
        strings.append(item)
    return tuple(strings)


def _enum_member[E: Enum](enum_cls: type[E], value: object, path: str) -> E:
    """Return the member of an enumeration that a configuration value names.

    Parameters
    ----------
    enum_cls : type[E]
        Enumeration of the admitted values.
    value : object
        Value read from the configuration.
    path : str
        Dotted path of the value, for the error message.

    Returns
    -------
    E
        Member whose value is `value`.

    Raises
    ------
    ConfigurationError
        If the value is not a string, or is not one of the admitted values.
    """
    if not isinstance(value, str):
        raise ConfigurationError(f"{path} must be a string.")
    try:
        return enum_cls(value)
    except ValueError as exc:
        choices = ", ".join(member.value for member in enum_cls)
        raise ConfigurationError(f"{path} must be one of: {choices}.") from exc


def _freeze_mapping[V](values: Mapping[str, V]) -> Mapping[str, V]:
    """Return a read-only copy of a mapping.

    Parameters
    ----------
    values : Mapping[str, V]
        Mapping to copy.

    Returns
    -------
    Mapping[str, V]
        View that rejects any assignment, on a copy that later changes of `values` do not affect.
    """
    return MappingProxyType(dict(values))
