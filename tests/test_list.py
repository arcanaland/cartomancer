# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import Cli

from cartomancer.cli.listing import Columns, fit_columns


def test_no_decks_says_where_it_looked(
    cli: Cli, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "empty"))
    result = cli("list")
    assert result.code == 0
    assert result.out.startswith("no decks found in:\n")
    assert str(home / "empty") in result.out


def test_home_is_contracted(cli: Cli, home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(home))
    assert "in ~/tarot/decks\n" in cli("list").out

    # Only as a whole directory name
    monkeypatch.setenv("HOME", str(home)[:-1])
    assert f"in {home}/tarot/decks\n" in cli("list").out


@pytest.mark.parametrize("width", [1, 5, 9, 14, 20, 30, 40])
def test_no_line_exceeds_the_width(
    width: int, cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("COLUMNS", str(width))
    lines = cli("list").out.splitlines()
    assert all(len(line) <= width for line in lines)
    assert any("…" in line for line in lines) or width == 1


def test_a_pipe_truncates_nothing(cli: Cli, home: Path) -> None:
    long = "x" * 200
    (home / "tarot/decks/clean-deck").rename(home / "tarot/decks" / long)
    assert long in cli("list").out


def test_no_line_ends_in_spaces(cli: Cli) -> None:
    lines = cli("list").out.splitlines()
    assert lines == [line.rstrip() for line in lines]


def test_color_does_not_move_the_columns(cli: Cli) -> None:
    import re

    styled = cli("list", "--color=truecolor").out
    assert re.sub(r"\x1b\[[\d;]*m", "", styled) == cli("list").out


def test_empty_optionals_are_null(cli: Cli) -> None:
    decks = json.loads(cli("list", "--format", "json").out)["decks"]
    assert all(deck["artist"] is None and deck["icon"] is None for deck in decks)


def test_columns_drop_from_the_right_then_narrow() -> None:
    columns = Columns(deck=20, name=20, cards=5, version=7)
    assert fit_columns(columns, None) == columns
    assert fit_columns(columns, 58) == columns
    assert fit_columns(columns, 57) == Columns(deck=20, name=19, cards=5, version=7)
    assert fit_columns(columns, 29).version is None
    assert fit_columns(columns, 13) == Columns(deck=13, name=None, cards=None, version=None)
