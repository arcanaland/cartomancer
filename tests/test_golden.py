# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The output of the C++ cartomancer that this one replaced, which it must reproduce

Each file under golden/ is a transcript: command lines, what they printed and their exit codes.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import Cli

GOLDEN = sorted((Path(__file__).parent / "golden").glob("*.txt"))
PROMPT = "$ cartomancer "


@pytest.mark.parametrize("path", GOLDEN, ids=lambda path: path.stem)
def test_the_transcript_is_reproduced(path: Path, cli: Cli, home: Path) -> None:
    recorded = path.read_text()
    commands = [
        line.removeprefix(PROMPT) for line in recorded.splitlines() if line.startswith(PROMPT)
    ]
    assert commands

    replayed = []
    for command in commands:
        result = cli(*command.replace("<tmp>", str(home)).split())
        errors = f"[stderr]\n{result.err}" if result.err else ""
        text = f"{PROMPT}{command}\n{result.out}{errors}[exit {result.code}]\n"
        replayed.append(text.replace(str(home), "<tmp>"))

    assert "\n".join(replayed) == recorded
