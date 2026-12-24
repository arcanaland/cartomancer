# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

from __future__ import annotations

import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from cartomancer.cli.app import run_command_line

FIXTURES = Path(__file__).parent / "fixtures"


@dataclass(frozen=True)
class Result:
    code: int
    out: str
    err: str


type Cli = Callable[..., Result]


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A home with the fixture decks installed, which is also the working directory"""
    home = tmp_path.resolve()
    shutil.copytree(FIXTURES / "library", home / "tarot/decks")
    shutil.copytree(FIXTURES / "not-a-deck", home / "not-a-deck")

    for name in ("COLUMNS", "NO_COLOR", "COLORTERM", "TERM", "LC_CTYPE", "LANG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(home / "home"))
    monkeypatch.setenv("XDG_DATA_HOME", str(home))
    monkeypatch.setenv("LC_ALL", "C.UTF-8")
    monkeypatch.chdir(home)
    return home


@pytest.fixture
def cli(capsys: pytest.CaptureFixture[str]) -> Cli:
    """Run a command line in this process, with stdout as a pipe"""

    def invoke(*arguments: str) -> Result:
        code = run_command_line(arguments)
        captured = capsys.readouterr()
        return Result(code, captured.out, captured.err)

    return invoke
