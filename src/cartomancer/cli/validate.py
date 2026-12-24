# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The validate command"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from cartomancer.arcana import Deck, Diagnostic, Problem, Severity, validate
from cartomancer.cli.exit_code import ExitCode
from cartomancer.cli.theme import Terminal
from cartomancer.decks import Opened
from cartomancer.validation import apply_floor, tally, worst


def run_validate(
    terminal: Terminal, opened: Opened, floor: Severity, *, as_json: bool
) -> ExitCode:
    outcome = opened.outcome
    if isinstance(outcome, Problem):
        if as_json:
            terminal.json(_envelope(opened, []))
        else:
            terminal.error(f"cannot read deck {opened.location}: {outcome.message}")
        return ExitCode.unloadable

    reported = apply_floor(validate(outcome), floor)
    if as_json:
        terminal.json(_envelope(opened, reported))
    else:
        _print_findings(terminal, outcome.name or opened.location, reported)
    return exit_code_for(reported)


def exit_code_for(reported: Sequence[Diagnostic]) -> ExitCode:
    match worst(reported):
        case Severity.error:
            return ExitCode.errors
        case Severity.warning:
            return ExitCode.warnings
        case _:
            return ExitCode.ok


def _envelope(opened: Opened, reported: Sequence[Diagnostic]) -> dict[str, Any]:
    """The same keys whether or not the deck loaded"""
    deck = opened.outcome if isinstance(opened.outcome, Deck) else None
    problem = opened.outcome if isinstance(opened.outcome, Problem) else None
    return {
        "target": opened.location,
        "deck_identifier": deck.identifier if deck else None,
        "schema_version": deck.schema_version if deck else None,
        "diagnostics": [
            {
                "level": one.level.name,
                "code": one.code,
                "message": one.message,
                "card": one.card,
                "path": one.path,
                "key": one.key,
            }
            for one in reported
        ],
        "summary": {level.name: count for level, count in tally(reported).items()},
        "error": {"code": problem.code, "message": problem.message} if problem else None,
    }


def _print_findings(terminal: Terminal, name: str, reported: Sequence[Diagnostic]) -> None:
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
