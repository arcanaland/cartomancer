# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The installed command: its exit codes and how it ends"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

COMMAND = Path(sys.executable).parent / "cartomancer"


def installed(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([COMMAND, *arguments], capture_output=True, text=True, check=False)


def break_the_library(home: Path, monkeypatch: pytest.MonkeyPatch, exception: str) -> None:
    (home / "broken").mkdir()
    (home / "broken/arcana_tarot.py").write_text(f"raise {exception}\n")
    monkeypatch.setenv("PYTHONPATH", str(home / "broken"))


@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        (("validate", "clean-deck"), 0),
        (("validate", "warning-deck"), 1),
        (("validate", "error-deck"), 2),
        (("validate", "malformed-deck"), 3),
        (("validate", "--bogus"), 4),
    ],
)
def test_exit_codes(arguments: tuple[str, ...], code: int) -> None:
    result = installed(*arguments)
    assert result.returncode == code
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("format", ["text", "json"])
def test_a_crash_exits_5_and_writes_no_envelope(
    format: str, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    break_the_library(home, monkeypatch, "RuntimeError('boom')")
    result = installed("validate", "--format", format, "clean-deck")

    assert result.returncode == 5
    assert result.stdout == ""
    assert "RuntimeError: boom" in result.stderr
    assert result.stderr.endswith("cartomancer: internal error\n")


def test_an_interrupt_exits_130_quietly(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    break_the_library(home, monkeypatch, "KeyboardInterrupt")
    result = installed("list")
    assert (result.returncode, result.stdout, result.stderr) == (130, "", "")


def test_a_closed_pipe_ends_it_quietly() -> None:
    reader, writer = os.pipe()
    os.close(reader)
    try:
        result = subprocess.run(
            [COMMAND, "list"], stdout=writer, stderr=subprocess.PIPE, check=False
        )
    finally:
        os.close(writer)

    assert result.returncode == -signal.SIGPIPE
    assert result.stderr == b""


def test_output_is_utf8_in_any_locale(monkeypatch: pytest.MonkeyPatch, home: Path) -> None:
    manifest = home / "tarot/decks/clean-deck/deck.toml"
    manifest.write_text(manifest.read_text().replace("Clean Deck", "Дек"))
    monkeypatch.setenv("LC_ALL", "C")
    monkeypatch.setenv("PYTHONIOENCODING", "latin-1")

    result = subprocess.run(
        [COMMAND, "validate", "clean-deck"], capture_output=True, check=True
    )
    assert result.stdout.decode() == "[ok] Дек - no problems found\n"


def test_an_undecodable_argument_is_printed_with_a_replacement_character() -> None:
    result = subprocess.run(
        [COMMAND, "validate", "--explain", b"caf\xe9"], capture_output=True, check=False
    )
    assert result.returncode == 4
    assert result.stderr.decode() == "✗ no such diagnostic code: caf\ufffd\n"
