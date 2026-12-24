# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

from __future__ import annotations

import pytest

from cartomancer.cli.theme import (
    ASCII_GLYPHS,
    PALETTES,
    PLAIN_PALETTE,
    UNICODE_GLYPHS,
    ColorDepth,
    ColorMode,
    glyphs_for_locale,
    resolve_depth,
    resolve_width,
    truncate_text,
)

XTERM = {"TERM": "xterm-256color"}
TRUECOLOR = {"TERM": "xterm-256color", "COLORTERM": "truecolor"}


@pytest.mark.parametrize(
    ("when", "tty", "environment", "depth"),
    [
        # With no flag, the terminal decides
        (None, True, {}, ColorDepth.ansi16),
        (None, False, {}, ColorDepth.none),
        (None, True, {"NO_COLOR": "1"}, ColorDepth.none),
        (None, True, {"NO_COLOR": ""}, ColorDepth.ansi16),
        # A flag beats NO_COLOR
        ("always", False, {"NO_COLOR": "1"}, ColorDepth.ansi16),
        ("auto", True, {"NO_COLOR": "1"}, ColorDepth.ansi16),
        ("auto", False, {}, ColorDepth.none),
        ("never", True, TRUECOLOR, ColorDepth.none),
        # A named depth ignores what the terminal advertises
        ("256", False, TRUECOLOR, ColorDepth.indexed_256),
        ("truecolor", False, {}, ColorDepth.truecolor),
        # The others follow it
        ("always", False, XTERM, ColorDepth.indexed_256),
        ("always", False, TRUECOLOR, ColorDepth.truecolor),
        ("always", False, {"COLORTERM": "24bit"}, ColorDepth.truecolor),
        (None, True, XTERM, ColorDepth.indexed_256),
    ],
)
def test_depth(
    when: ColorMode | None, tty: bool, environment: dict[str, str], depth: ColorDepth
) -> None:
    assert resolve_depth(when, tty=tty, environment=environment) is depth


def test_every_depth_but_none_styles_every_role() -> None:
    assert PALETTES[ColorDepth.none] == PLAIN_PALETTE
    for depth in ColorDepth:
        assert all(vars(PALETTES[depth]).values()) == (depth is not ColorDepth.none)


@pytest.mark.parametrize(
    ("environment", "unicode"),
    [
        ({"LANG": "en_US.UTF-8"}, True),
        ({"LANG": "en_US.utf8"}, True),
        ({"LANG": "de_DE.UTF-8@euro"}, True),
        ({"LANG": "C"}, False),
        ({"LANG": "UTF-8"}, False),
        ({"LANG": "de_DE.ISO-8859-1"}, False),
        ({}, False),
        # The first one that is set and not empty decides
        ({"LC_ALL": "C", "LANG": "en_US.UTF-8"}, False),
        ({"LC_ALL": "", "LC_CTYPE": "C.UTF-8", "LANG": "C"}, True),
    ],
)
def test_glyphs(environment: dict[str, str], unicode: bool) -> None:
    assert glyphs_for_locale(environment) == (UNICODE_GLYPHS if unicode else ASCII_GLYPHS)


@pytest.mark.parametrize(
    ("columns", "window", "tty", "width"),
    [
        ("40", 100, True, 40),
        ("40", None, False, 40),
        ("0", 100, True, 100),
        ("wide", 100, True, 100),
        ("", None, True, 80),
        ("", None, False, None),
    ],
)
def test_width(columns: str, window: int | None, tty: bool, width: int | None) -> None:
    assert resolve_width({"COLUMNS": columns}, window, tty=tty) == width


@pytest.mark.parametrize(
    ("text", "limit", "ellipsis", "shown"),
    [
        ("deck", 4, "…", "deck"),
        ("decks", 4, "…", "dec…"),
        ("naïveté", 7, "…", "naïveté"),
        ("naïveté", 4, "...", "n..."),
        ("decks", 3, "...", "dec"),
        ("decks", 0, "…", ""),
    ],
)
def test_fit(text: str, limit: int, ellipsis: str, shown: str) -> None:
    assert truncate_text(text, limit, ellipsis) == shown
