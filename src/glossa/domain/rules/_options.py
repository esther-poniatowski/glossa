"""Shared option validators for rule option_schema declarations."""

from __future__ import annotations

from glossa.errors import ConfigurationError


def validate_bool(value: object, key: str) -> bool:
    """Return an option value that must be a boolean.

    Parameters
    ----------
    value : object
        Value read from the configuration.
    key : str
        Name of the option, for the error message.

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
    raise ConfigurationError(f"Option '{key}' must be a boolean.")


def validate_positive_int(value: object, key: str) -> int:
    """Return an option value that must be an integer of at least 1.

    Parameters
    ----------
    value : object
        Value read from the configuration.
    key : str
        Name of the option, for the error message.

    Returns
    -------
    int
        The value.

    Raises
    ------
    ConfigurationError
        If the value is a boolean, is of another type, or is smaller than 1.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigurationError(f"Option '{key}' must be an integer.")
    if value < 1:
        raise ConfigurationError(f"Option '{key}' must be >= 1.")
    return value


def validate_string_tuple(value: object, key: str) -> tuple[str, ...]:
    """Return an option value that must be a list or a tuple of strings.

    Parameters
    ----------
    value : object
        Value read from the configuration.
    key : str
        Name of the option, for the error message.

    Returns
    -------
    tuple[str, ...]
        The strings, in the order of the configuration.

    Raises
    ------
    ConfigurationError
        If the value is a bare string, is of another type, or holds an item that is not a string.
    """
    if isinstance(value, str):
        raise ConfigurationError(
            f"Option '{key}' must be a sequence of strings, not a bare string."
        )
    if not isinstance(value, (list, tuple)):
        raise ConfigurationError(f"Option '{key}' must be a sequence of strings.")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ConfigurationError(f"Option '{key}' items must all be strings.")
        result.append(item)
    return tuple(result)
