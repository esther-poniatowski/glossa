"""Splitting of the type texts found in docstrings and annotations."""

from __future__ import annotations


def split_top_level_commas(text: str, maxsplit: int = -1) -> list[str]:
    """Split a type text at the commas that no bracket encloses.

    Parameters
    ----------
    text : str
        Text to split, such as ``Dict[str, int], optional``.
    maxsplit : int
        Maximum number of splits, from the left; a negative number sets no maximum.

    Returns
    -------
    list[str]
        Parts without surrounding blanks, or the whole text when it holds no such comma.
    """
    parts: list[str] = []
    depth = 0
    start = 0
    for i, ch in enumerate(text):
        if len(parts) == maxsplit:
            break
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(depth - 1, 0)
        elif ch == "," and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    parts.append(text[start:].strip())
    return parts
