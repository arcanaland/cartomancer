# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""What `validate` prints about a deck"""

from __future__ import annotations

from collections.abc import Sequence

from cartomancer.arcana import Diagnostic, Severity
from cartomancer.cli.theme import Terminal
from cartomancer.report import tally


def print_findings(terminal: Terminal, name: str, reported: Sequence[Diagnostic]) -> None:
    theme = terminal.theme
    palette, glyphs = theme.palette, theme.glyphs

    if not reported:
        terminal.line(
            (glyphs.ok, palette.success),
            " ",
            (name, palette.strong),
            f" {glyphs.dash} no problems found",
        )
        return

    for found in reported:
        label = f"{found.level.name}[{found.code}]"
        terminal.line((label, theme.severity(found.level)), f": {found.message}")
        places = (found.card, found.path, found.key)
        if where := next((place for place in places if place is not None), ""):
            terminal.line("  ", (f"{glyphs.arrow} {where}", palette.muted))

    counts = tally(reported)
    if counts[Severity.error]:
        mark = (glyphs.bad, palette.error)
    elif counts[Severity.warning]:
        mark = (glyphs.warn, palette.warning)
    else:
        mark = (glyphs.ok, palette.success)

    terminal.line()
    terminal.line(mark, f" {_describe(counts)} in ", (name, palette.strong))


def _describe(counts: dict[Severity, int]) -> str:
    return ", ".join(
        f"{count} {level.name}{'s' if count > 1 and level >= Severity.warning else ''}"
        for level, count in counts.items()
        if count
    )
