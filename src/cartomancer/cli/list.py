# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The list command"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from cartomancer.arcana import DeckSummary, Library, MalformedDeck, printable_name
from cartomancer.cli.exit_code import ExitCode
from cartomancer.cli.theme import Terminal, truncate_text

COLUMN_GAP = 2

# The narrowest a free-text column gets before a column to its right is dropped
MIN_COLUMN_WIDTH = 6


@dataclass(frozen=True)
class Columns:
    """Column widths."""

    deck: int
    name: int | None
    cards: int | None
    version: int | None

    @property
    def total(self) -> int:
        shown = [
            width
            for width in (self.deck, self.name, self.cards, self.version)
            if width is not None
        ]

        return sum(shown) + COLUMN_GAP * (len(shown) - 1)


def run_list(terminal: Terminal, *, as_json: bool) -> ExitCode:
    library = Library()
    roots, decks, malformed = (
        library.list_roots(),
        library.list_decks(),
        library.list_malformed(),
    )

    if as_json:
        terminal.print_json(_envelope(roots, decks, malformed))
    else:
        _print_listing(terminal, roots, decks, malformed)
    return ExitCode.ok


def _envelope(
    roots: Sequence[Path], decks: Sequence[DeckSummary], malformed: Sequence[MalformedDeck]
) -> dict[str, Any]:
    return {
        "roots": [printable_name(str(root)) for root in roots],
        "decks": [
            {
                "directory_name": deck.directory_name,
                "path": deck.path,
                "identifier": deck.identifier,
                "name": deck.name,
                "version": deck.version,
                "artist": deck.artist,
                "icon": deck.icon,
                "card_count": deck.card_count,
            }
            for deck in decks
        ],
        "malformed": [
            {
                "directory_name": broken.directory_name,
                "path": broken.path,
                "problem": broken.problem.message,
            }
            for broken in malformed
        ],
    }


def _print_listing(
    terminal: Terminal,
    roots: Sequence[Path],
    decks: Sequence[DeckSummary],
    malformed: Sequence[MalformedDeck],
) -> None:
    palette, glyphs = terminal.theme.palette, terminal.theme.glyphs

    if not decks and not malformed:
        _print_fitted(terminal, "no decks found in:", palette.muted)
        for root in roots:
            _print_fitted(terminal, f"  {printable_name(str(root))}", palette.muted)
        return

    if decks:
        _print_fitted(terminal, _preamble(roots, len(decks)), palette.muted)
        terminal.print_line()
        _print_table(terminal, decks)

    if malformed:
        terminal.print_line()
        _print_fitted(terminal, f"{len(malformed)} malformed", palette.strong)
        for broken in malformed:
            line = f"  {glyphs.bad} {broken.directory_name}: {broken.problem.message}"
            _print_fitted(terminal, line, palette.error)


def measure_columns(decks: Sequence[DeckSummary]) -> Columns:
    return Columns(
        deck=max(len("DECK"), *(len(deck.directory_name) for deck in decks)),
        name=max(len("NAME"), *(len(deck.name) for deck in decks)),
        cards=max(len("CARDS"), *(len(str(deck.card_count)) for deck in decks)),
        version=max(len("VERSION"), *(len(deck.version) for deck in decks)),
    )


def fit_columns(columns: Columns, width: int | None) -> Columns:
    """Drop columns from the right, then narrow the free text, until the table fits"""
    if width is None or columns.total <= width:
        return columns

    if _floored(columns).total > width:
        columns = replace(columns, version=None)
    if _floored(columns).total > width:
        columns = replace(columns, cards=None)
    if _floored(columns).total > width:
        columns = replace(columns, name=None)

    # Take from whichever free-text column is the wider
    while columns.total > width:
        name = columns.name or 0
        if name > MIN_COLUMN_WIDTH and name >= columns.deck:
            columns = replace(columns, name=name - 1)
        elif columns.deck > MIN_COLUMN_WIDTH:
            columns = replace(columns, deck=columns.deck - 1)
        elif name > MIN_COLUMN_WIDTH:
            columns = replace(columns, name=name - 1)
        else:
            # Narrower than any floor allows, so only the deck column is left
            return replace(columns, deck=width)

    return columns


def _floored(columns: Columns) -> Columns:
    return replace(
        columns,
        deck=min(columns.deck, MIN_COLUMN_WIDTH),
        name=None if columns.name is None else min(columns.name, MIN_COLUMN_WIDTH),
    )


def _print_table(terminal: Terminal, decks: Sequence[DeckSummary]) -> None:
    palette, width = terminal.theme.palette, terminal.theme.width
    columns = fit_columns(measure_columns(decks), width)

    muted = palette.muted
    _print_row(terminal, columns, ("DECK", "NAME", "CARDS", "VERSION"), (muted,) * 4)
    for deck in decks:
        cells = (deck.directory_name, deck.name, str(deck.card_count), deck.version)
        _print_row(terminal, columns, cells, (palette.accent, "", "", muted))


def _print_row(
    terminal: Terminal,
    columns: Columns,
    cells: tuple[str, str, str, str],
    styles: tuple[str, ...],
) -> None:
    widths = (columns.deck, columns.name, columns.cards, columns.version)
    parts: list[str | tuple[str, str]] = []
    slack = ""

    for index, (cell, width, style) in enumerate(zip(cells, widths, styles, strict=True)):
        if width is None:
            continue

        shown = truncate_text(cell, width, terminal.theme.glyphs.ellipsis)
        padding = " " * (width - len(shown))
        right_aligned = index == 2
        # Held back until another cell follows, so that no line ends in spaces
        parts.append(slack + (padding if right_aligned else ""))
        parts.append((shown, style))
        slack = " " * COLUMN_GAP if right_aligned else padding + " " * COLUMN_GAP

    terminal.print_line(*parts)


def _print_fitted(terminal: Terminal, text: str, style: str) -> None:
    theme = terminal.theme
    shown = (
        text if theme.width is None else truncate_text(text, theme.width, theme.glyphs.ellipsis)
    )
    terminal.print_line((shown, style))


def _preamble(roots: Sequence[Path], count: int) -> str:
    where = _contract_home(roots[0]) if len(roots) == 1 else f"{len(roots)} roots"
    return f"Showing {count} {'deck' if count == 1 else 'decks'} in {where}"


def _contract_home(path: Path) -> str:
    try:
        return printable_name(str("~" / path.relative_to(Path.home())))
    except ValueError, RuntimeError:
        return printable_name(str(path))
