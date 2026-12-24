# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from conftest import Cli

from cartomancer.arcana import Diagnostic, Severity
from cartomancer.cli.exit_code import ExitCode
from cartomancer.cli.validate import exit_code_for
from cartomancer.validation import count_by_severity, filter_by_severity

KEYS = ["target", "deck_identifier", "schema_version", "diagnostics", "summary", "error"]


def diagnostics(*levels: Severity) -> list[Diagnostic]:
    return [Diagnostic(level, "some-code", "message") for level in levels]


@pytest.mark.parametrize(
    ("levels", "code"),
    [
        ((), ExitCode.ok),
        ((Severity.pedantic, Severity.info), ExitCode.ok),
        ((Severity.info, Severity.warning), ExitCode.warnings),
        ((Severity.error, Severity.warning), ExitCode.errors),
    ],
)
def test_the_exit_code_is_the_worst_reported(
    levels: tuple[Severity, ...], code: ExitCode
) -> None:
    assert exit_code_for(diagnostics(*levels)) == code


@pytest.mark.parametrize("floor", Severity)
def test_the_floor_removes_what_is_milder(floor: Severity) -> None:
    kept = filter_by_severity(diagnostics(*Severity), floor)
    assert [one.level for one in kept] == [level for level in Severity if level >= floor]


def test_the_tally_is_worst_first_and_keeps_zeros() -> None:
    counts = count_by_severity(diagnostics(Severity.info, Severity.info))
    assert [(level.name, count) for level, count in counts.items()] == [
        ("error", 0),
        ("warning", 0),
        ("info", 2),
        ("pedantic", 0),
    ]


def test_no_target_reads_the_working_directory(
    cli: Cli, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(home / "tarot/decks/error-deck")
    result = cli("validate", "--format", "json")
    assert result.code == 2
    assert json.loads(result.out)["target"] == str(home / "tarot/decks/error-deck")

    monkeypatch.chdir(home / "not-a-deck")
    assert cli("validate").code == 3


def test_an_empty_target_is_not_the_working_directory(cli: Cli) -> None:
    result = cli("validate", "")
    assert result.code == 3
    assert "no deck named ''" in result.err


def test_an_info_only_deck_exits_0(cli: Cli, home: Path) -> None:
    (home / "tarot/decks/clean-deck/stray.png").touch()
    result = cli("validate", "clean-deck", "--format", "json")
    summary = json.loads(result.out)["summary"]
    assert (summary["error"], summary["warning"]) == (0, 0)
    assert summary["info"] > 0
    assert result.code == 0


@pytest.mark.parametrize("target", ["clean-deck", "error-deck", "malformed-deck", "nope"])
def test_the_envelope_has_every_key_on_every_path(target: str, cli: Cli) -> None:
    result = cli("validate", target, "--format", "json")
    envelope = json.loads(result.out)
    assert list(envelope) == KEYS
    assert result.err == ""
    assert (envelope["error"] is not None) == (result.code == 3)


def test_the_footer_agrees_with_the_exit_code(cli: Cli) -> None:
    for deck, mark in (("clean-deck", "✓"), ("warning-deck", "⚠"), ("error-deck", "✗")):
        assert cli("validate", deck).out.splitlines()[-1].startswith(mark)


def test_ascii_glyphs_in_an_ascii_locale(cli: Cli, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LC_ALL", "C")
    result = cli("validate", "error-deck")
    assert result.out.isascii()
    assert "[x] 1 error in" in result.out


def test_deck_text_is_never_markup(cli: Cli, home: Path) -> None:
    manifest = home / "tarot/decks/error-deck/deck.toml"
    manifest.write_text(manifest.read_text().replace("Error Deck", "[bold]Error[/] :star:"))
    result = cli("validate", "error-deck", "--color=always")
    assert "[bad-deck-identifier]" in result.out
    assert "[bold]Error[/] :star:" in result.out


@pytest.fixture
def undecodable(home: Path) -> Path:
    """The library, with a sound deck, a malformed one and a file whose names are not UTF-8"""
    decks = home / "tarot/decks"
    try:
        (decks / "clean-deck").rename(decks / os.fsdecode(b"caf\xe9"))
    except OSError:
        pytest.skip("this filesystem takes only UTF-8 names")
    (decks / "malformed-deck").rename(decks / os.fsdecode(b"mal\xff"))
    (decks / "warning-deck/major_arcana").mkdir()
    (decks / "warning-deck/major_arcana" / os.fsdecode(b"b\xe9.png")).touch()
    return decks


def test_undecodable_names_are_replaced(cli: Cli, undecodable: Path) -> None:
    listing = json.loads(cli("list", "--format", "json").out)
    assert listing["decks"][0]["directory_name"] == "caf\ufffd"
    assert listing["malformed"][0]["directory_name"] == "mal\ufffd"
    assert "mal\ufffd/deck.toml" in listing["malformed"][0]["problem"]

    found = json.loads(cli("validate", "warning-deck", "--format", "json").out)["diagnostics"]
    assert "major_arcana/b\ufffd.png" in [one["path"] for one in found]


def test_undecodable_targets_are_loaded(cli: Cli, undecodable: Path) -> None:
    sound, malformed = os.fsdecode(b"caf\xe9"), os.fsdecode(b"mal\xff")
    assert cli("validate", sound).code == 0
    assert cli("validate", str(undecodable / sound)).code == 0
    assert cli("validate", malformed).code == 3
    # The binding segfaults on this one unguarded
    assert cli("validate", str(undecodable / malformed)).code == 3
