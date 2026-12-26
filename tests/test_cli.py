# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The command line's surface"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from conftest import Cli

from cartomancer import arcana

USAGE_ERRORS = {
    "unknown command": ("bogus",),
    "unknown command with --help": ("bogus", "--help"),
    "unknown flag": ("validate", "--bogus"),
    "unknown flag before a target": ("validate", "--bogus", "clean-deck"),
    "bad --level": ("validate", "--level", "loud"),
    "bad --format": ("validate", "--format", "yaml"),
    "bad --format case": ("validate", "--format", "JSON"),
    "bad --color": ("list", "--color", "sometimes"),
    "--level without a value": ("validate", "--level"),
    "--deck without a value": ("validate", "--deck"),
    "--deck and TARGET": ("validate", "--deck", "clean-deck", "clean-deck"),
    "second TARGET": ("validate", "clean-deck", "error-deck"),
    "--level on list": ("list", "--level", "info"),
    "TARGET on list": ("list", "clean-deck"),
    "--list-codes without a command": ("--list-codes",),
    "--explain without a command": ("--explain", "bad-deck-identifier"),
    "--explain with an unknown code": ("validate", "--explain", "nope"),
    "negated flag": ("list", "--no-no-color"),
}


@pytest.mark.parametrize("arguments", USAGE_ERRORS.values(), ids=USAGE_ERRORS.keys())
def test_usage_errors_exit_4(arguments: tuple[str, ...], cli: Cli) -> None:
    result = cli(*arguments)
    assert result.code == 4
    assert result.out == ""
    assert result.err.startswith("✗ ")


def test_a_usage_error_is_one_line_and_a_hint(cli: Cli) -> None:
    result = cli("validate", "--deck", "clean-deck", "clean-deck")
    assert result.err == (
        "✗ cartomancer: pass either --deck NAME or a positional TARGET, not both\n"
        "Usage: cartomancer --help\n"
    )
    assert cli("validate", "--format", "yaml").err.count("\n") == 2


@pytest.mark.parametrize("arguments", [(), ("--help",), ("validate", "--help")])
def test_help_exits_0_and_documents_the_surface(arguments: tuple[str, ...], cli: Cli) -> None:
    result = cli(*arguments)
    assert result.code == 0
    assert result.err == ""
    for flag in ("--deck", "--color", "--no-color", "--version", "--help"):
        assert flag in result.out
    for code in range(6):
        assert f"{code}: " in result.out


def test_help_says_what_target_is(cli: Cli) -> None:
    out = cli("--help", "validate").out
    assert "TARGET" in out
    assert "deck directory" in out


def test_help_is_styled_only_in_color(cli: Cli) -> None:
    assert "\033" not in cli("--help").out
    assert "\033" in cli("--help", "--color=always").out


def test_version(cli: Cli) -> None:
    lines = cli("--version").out.splitlines()
    assert [line.rsplit(" ", 1)[0] for line in lines[:2]] == ["cartomancer", "libarcana"]
    assert lines[2] == f"deck spec: {', '.join(arcana.spec_labels())}"
    assert len(lines) == 3


def test_a_spec_without_a_label_is_named_by_its_revision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deck = arcana.arcana.specification.deck
    pins = [
        SimpleNamespace(spec=deck, schema_major=1, label="v1.0", revision="0123456789abcdef"),
        SimpleNamespace(spec=deck, schema_major=2, label="", revision="fedcba9876543210"),
    ]
    monkeypatch.setattr(arcana.arcana, "spec_pins", lambda: pins)
    assert arcana.spec_labels() == ["1.0", "v2@fedcba9"]


def test_only_deck_specs_are_named(monkeypatch: pytest.MonkeyPatch) -> None:
    kinds = arcana.arcana.specification
    pins = [
        SimpleNamespace(spec=kinds.deck, schema_major=2, label="v2.0", revision="012345"),
        SimpleNamespace(spec=kinds.esoterica, schema_major=1, label="v1.0", revision="fedcba"),
    ]
    monkeypatch.setattr(arcana.arcana, "spec_pins", lambda: pins)
    assert arcana.spec_labels() == ["2.0"]


@pytest.mark.parametrize(
    "arguments",
    [
        ("--deck", "error-deck", "validate"),
        ("validate", "--deck", "error-deck"),
        ("validate", "--deck=error-deck"),
        ("validate", "error-deck"),
        ("validate", "--level=info", "error-deck"),
    ],
)
def test_flags_may_be_attached_and_global_flags_go_anywhere(
    arguments: tuple[str, ...], cli: Cli
) -> None:
    assert cli(*arguments).out == cli("validate", "error-deck", "--level", "info").out


def test_the_last_of_a_repeated_flag_wins(cli: Cli) -> None:
    assert cli("validate", "warning-deck", "--level", "info", "--level", "error").code == 0


def test_color_flags(cli: Cli, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    plain = cli("list")
    colored = cli("list", "--color=always")
    assert "\033" not in plain.out
    assert "\033" in colored.out

    never = cli("list", "--color=never")
    assert never == plain
    assert cli("list", "--no-color") == never
    assert cli("--no-color", "list", "--color=always") == never
