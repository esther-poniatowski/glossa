"""Tests for the splitting of type texts."""

import pytest

from glossa.domain._type_text import split_top_level_commas


@pytest.mark.parametrize(
    ("text", "maxsplit", "expected"),
    [
        ("int", -1, ["int"]),
        ("int, str", -1, ["int", "str"]),
        (
            "Dict[str, int], Tuple[A, (B, {C, D})], E",
            -1,
            ["Dict[str, int]", "Tuple[A, (B, {C, D})]", "E"],
        ),
        ("Dict[str, int], optional, default 1", 1, ["Dict[str, int]", "optional, default 1"]),
        ("a], b", -1, ["a]", "b"]),
        ("int,", -1, ["int", ""]),
    ],
)
def test_split_top_level_commas(text: str, maxsplit: int, expected: list[str]) -> None:
    assert split_top_level_commas(text, maxsplit) == expected
