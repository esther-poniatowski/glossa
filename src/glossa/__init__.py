"""Initialization logic and public interface for the `glossa` package."""

from importlib.metadata import version, PackageNotFoundError
import platform

try:
    if __package__ is None:  # erroneous script execution
        raise PackageNotFoundError
    __version__ = version(__package__)
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"

__all__ = ["info", "__version__"]


def info() -> str:
    """Format diagnostic information on package and platform."""
    return (
        f"{__package__} {__version__} | "
        f"Platform: {platform.system()} Python {platform.python_version()}"
    )
