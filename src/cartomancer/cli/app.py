# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from importlib.metadata import version as installed_version
from typing import Annotated, Literal

from cyclopts import App, CycloptsError, Parameter

from cartomancer import arcana
from cartomancer.arcana import Library, Severity
from cartomancer.cli.catalogue import run_explain, run_list_codes
from cartomancer.cli.exit_code import ExitCode
from cartomancer.cli.list import run_list
from cartomancer.cli.theme import ColorMode, Terminal, resolve_theme
from cartomancer.cli.validate import run_validate
from cartomancer.decks import load_deck, load_installed

EXIT_CODES = """\
Exit codes:

- 0: no warnings or errors at or above --level
- 1: warnings at or above --level, and no errors
- 2: at least one error diagnostic
- 3: the deck could not be loaded at all
- 4: usage error
- 5: internal error
"""


@dataclass(frozen=True)
class Session:
    """What the global flags decided"""

    terminal: Terminal
    deck: str | None


type OutputFormat = Literal["text", "json"]
type LevelName = Literal["pedantic", "info", "warning", "error"]
type FormatFlag = Annotated[OutputFormat, Parameter(help="Output format.")]
type SessionArgument = Annotated[Session, Parameter(parse=False)]

app = App(
    name="cartomancer",
    help="Validate and inspect tarot decks.",
    help_epilogue=EXIT_CODES,
    help_flags=[],
    version_flags=[],
    default_parameter=Parameter(negative=(), allow_repeating=True),
    result_action="return_value",
    suppress_keyboard_interrupt=False,
)


def run_command_line(arguments: Sequence[str]) -> int:
    """Run one command line and return its exit code"""
    try:
        return int(app.meta(arguments, exit_on_error=False, print_error=False))
    except CycloptsError as error:
        # Only the global flags are parsed out here, so --color itself may be what is wrong
        return _usage_error(Terminal(resolve_theme(None)), error)


@app.meta.default
def run_with_globals(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)],
    deck: Annotated[
        str | None,
        Parameter(help="Act on an installed deck, by directory name.", metavar="NAME"),
    ] = None,
    color: Annotated[
        ColorMode | None,
        Parameter(help="When to use color. The default is auto.", metavar="WHEN"),
    ] = None,
    no_color: Annotated[
        bool, Parameter(help="Alias for --color=never.", show_default=False)
    ] = False,
    version: Annotated[
        bool,
        Parameter(
            help="Print the versions of cartomancer, libarcana and the deck spec.",
            show_default=False,
        ),
    ] = False,
    help_: Annotated[
        bool, Parameter(name="--help", help="Print this text.", show_default=False)
    ] = False,
) -> int:
    terminal = Terminal(resolve_theme("never" if no_color else color))
    session = Session(terminal=terminal, deck=deck)

    if version and not help_:
        _print_version(terminal)
        return ExitCode.ok

    try:
        named, _, _ = app.parse_commands(tokens)
        if not tokens or (help_ and named):
            app.help_print(tokens, console=terminal.console)
            return ExitCode.ok

        command, bound, ignored = app.parse_args(tokens, exit_on_error=False, print_error=False)
        return int(command(*bound.args, **bound.kwargs, **dict.fromkeys(ignored, session)))
    except CycloptsError as error:
        return _usage_error(terminal, error)


@app.command(name="validate")
def validate_command(
    target: Annotated[
        str | None,
        Parameter(help="A deck directory, or an installed deck's directory name. Default: `.`"),
    ] = None,
    /,
    *,
    format: FormatFlag = "text",
    level: Annotated[LevelName, Parameter(help="Which level to report.")] = "info",
    explain: Annotated[
        str | None, Parameter(help="Print one rule and exit.", metavar="CODE")
    ] = None,
    list_codes: Annotated[
        bool, Parameter(help="Print every rule and exit.", show_default=False)
    ] = False,
    session: SessionArgument,
) -> int:
    """Validate a deck against the tarot deck spec."""
    if session.deck is not None and target is not None:
        raise CycloptsError(msg="pass either --deck NAME or a positional TARGET, not both")

    terminal, as_json = session.terminal, format == "json"
    if list_codes:
        return run_list_codes(terminal, as_json=as_json)

    if explain is not None:
        return run_explain(terminal, explain, as_json=as_json)

    library = Library()
    if session.deck is not None:
        result = load_installed(library, session.deck)
    else:
        result = load_deck(library, "." if target is None else target)
    return run_validate(terminal, result, Severity[level], as_json=as_json)


@app.command(name="list")
def list_command(*, format: FormatFlag = "text", session: SessionArgument) -> int:
    """List the decks installed on this system."""
    return run_list(session.terminal, as_json=format == "json")


def _print_version(terminal: Terminal) -> None:
    terminal.print_line(f"cartomancer {installed_version('arcana-cartomancer')}")
    terminal.print_line(f"libarcana {arcana.library_version()}")
    terminal.print_line(f"deck spec: {', '.join(arcana.spec_labels())}")


def _usage_error(terminal: Terminal, error: CycloptsError) -> int:
    error.verbose = False
    terminal.print_error(f"cartomancer: {' '.join(str(error).split())}")
    terminal.print_error_hint("Usage: cartomancer --help")
    return ExitCode.usage
