# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import Cli

from cartomancer.cli.list import Columns, fit_columns

DECK_KEYS = [
    "directory_name",
    "path",
    "identifier",
    "name",
    "version",
    "artist",
    "icon",
    "card_count",
]


def test_text(cli: Cli, home: Path) -> None:
    result = cli("list")
    (broken,) = json.loads(cli("list", "--format", "json").out)["malformed"]
    assert result.code == 0
    assert result.out == (
        f"Showing 3 decks in {home}/tarot/decks\n"
        "\n"
        "DECK          NAME          CARDS  VERSION\n"
        "clean-deck    Clean Deck       78  1.0\n"
        "error-deck    Error Deck       78  1.0\n"
        "warning-deck  Warning Deck     78  1.0\n"
        "\n"
        "1 malformed\n"
        f"  ✗ malformed-deck: {broken['problem']}\n"
    )


def test_json(cli: Cli, home: Path) -> None:
    listing = json.loads(cli("list", "--format", "json").out)
    root = home / "tarot/decks"

    assert list(listing) == ["roots", "decks", "malformed"]
    assert listing["roots"] == [str(root)]
    assert all(list(deck) == DECK_KEYS for deck in listing["decks"])
    assert listing["decks"][0] == {
        "directory_name": "clean-deck",
        "path": str(root / "clean-deck"),
        "identifier": "org.example/deck/clean-deck",
        "name": "Clean Deck",
        "version": "1.0",
        "artist": None,
        "icon": None,
        "card_count": 78,
    }

    (broken,) = listing["malformed"]
    assert list(broken) == ["directory_name", "path", "problem"]
    assert broken["directory_name"] == "malformed-deck"
    assert broken["path"] == str(root / "malformed-deck")
    assert "deck.toml" in broken["problem"]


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
