# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The validate command"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from cartomancer.arcana import Deck, Diagnostic, Problem, Severity, validate_deck
from cartomancer.cli.exit_code import ExitCode
from cartomancer.cli.theme import Terminal
from cartomancer.decks import LoadResult
from cartomancer.validation import count_by_severity, filter_by_severity, worst_severity


def run_validate(
    terminal: Terminal, result: LoadResult, floor: Severity, *, as_json: bool
) -> ExitCode:
    outcome = result.outcome
    if isinstance(outcome, Problem):
        if as_json:
            terminal.print_json(_envelope(result, []))
        else:
            terminal.print_error(f"cannot read deck {result.location}: {outcome.message}")
        return ExitCode.unloadable

    reported = filter_by_severity(validate_deck(outcome), floor)
    if as_json:
        terminal.print_json(_envelope(result, reported))
    else:
        _print_findings(terminal, outcome.name or result.location, reported)
    return exit_code_for(reported)


def exit_code_for(reported: Sequence[Diagnostic]) -> ExitCode:
    match worst_severity(reported):
        case Severity.error:
            return ExitCode.errors
        case Severity.warning:
            return ExitCode.warnings
        case _:
            return ExitCode.ok


def _envelope(result: LoadResult, reported: Sequence[Diagnostic]) -> dict[str, Any]:
    """The same keys whether or not the deck loaded"""
    deck = result.outcome if isinstance(result.outcome, Deck) else None
    problem = result.outcome if isinstance(result.outcome, Problem) else None

    return {
        "target": result.location,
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
        "summary": {level.name: count for level, count in count_by_severity(reported).items()},
        "error": {"code": problem.code, "message": problem.message} if problem else None,
    }


def _print_findings(terminal: Terminal, name: str, reported: Sequence[Diagnostic]) -> None:
    theme = terminal.theme
    palette, glyphs = theme.palette, theme.glyphs

    if not reported:
        terminal.print_line(
            (glyphs.ok, palette.success),
            " ",
            (name, palette.strong),
            f" {glyphs.dash} no problems found",
        )
        return

    for found in reported:
        label = f"{found.level.name}[{found.code}]"
        terminal.print_line((label, theme.severity_style(found.level)), f": {found.message}")
        places = (found.card, found.path, found.key)
        if where := next((place for place in places if place is not None), ""):
            terminal.print_line("  ", (f"{glyphs.arrow} {where}", palette.muted))

    counts = count_by_severity(reported)
    if counts[Severity.error]:
        mark = (glyphs.bad, palette.error)
    elif counts[Severity.warning]:
        mark = (glyphs.warn, palette.warning)
    else:
        mark = (glyphs.ok, palette.success)

    terminal.print_line()
    terminal.print_line(mark, f" {_describe(counts)} in ", (name, palette.strong))


def _describe(counts: dict[Severity, int]) -> str:
    return ", ".join(
        f"{count} {level.name}{'s' if count > 1 and level >= Severity.warning else ''}"
        for level, count in counts.items()
        if count
    )
