# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The command line: its commands, flags and usage errors"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from importlib.metadata import version as installed_version
from typing import Annotated, Any, Literal

from cyclopts import App, CycloptsError, Parameter

from cartomancer import arcana, report
from cartomancer.arcana import Library, Problem, Severity
from cartomancer.cli.catalogue import print_codes, print_rule
from cartomancer.cli.findings import print_findings
from cartomancer.cli.listing import print_listing
from cartomancer.cli.theme import Terminal, When, resolve_theme
from cartomancer.report import ExitCode
from cartomancer.target import resolve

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


type Format = Literal["text", "json"]
type Level = Literal["pedantic", "info", "warning", "error"]
type FormatFlag = Annotated[Format, Parameter(help="Output format.")]
type SessionArgument = Annotated[Session, Parameter(parse=False)]

app = App(
    name="cartomancer",
    help="Validate and inspect tarot decks.",
    help_epilogue=EXIT_CODES,
    # Both are flags of `launch`, so that they see --color
    help_flags=[],
    version_flags=[],
    default_parameter=Parameter(negative=(), allow_repeating=True),
    result_action="return_value",
    suppress_keyboard_interrupt=False,
)


def run(arguments: Sequence[str]) -> int:
    """Run one command line and return its exit code"""
    try:
        return int(app.meta(arguments, exit_on_error=False, print_error=False))
    except CycloptsError as error:
        # Only the global flags are parsed out here, so --color itself may be what is wrong
        return _usage_error(Terminal(resolve_theme(None)), error)


@app.meta.default
def launch(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)],
    deck: Annotated[
        str | None,
        Parameter(help="Act on an installed deck, by directory name.", metavar="NAME"),
    ] = None,
    color: Annotated[
        When | None, Parameter(help="When to use color. The default is auto.", metavar="WHEN")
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


@app.command
def validate(
    target: Annotated[
        str | None,
        Parameter(help="A deck directory, or an installed deck's directory name. Default: `.`"),
    ] = None,
    /,
    *,
    format: FormatFlag = "text",
    level: Annotated[
        Level, Parameter(help="Report, and exit on, nothing milder than this.")
    ] = "info",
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

    terminal = session.terminal
    if list_codes:
        return _list_codes(terminal, format)
    if explain is not None:
        return _explain(terminal, format, explain)

    resolution = resolve(Library(), deck=session.deck, target=target)
    outcome = resolution.outcome
    found = [] if isinstance(outcome, Problem) else arcana.validate(outcome)
    reported = report.apply_floor(found, Severity[level])

    if format == "json":
        _print_json(report.validation_envelope(resolution.target, outcome, reported))
    elif isinstance(outcome, Problem):
        terminal.error(f"cannot read deck {resolution.target}: {outcome.message}")
    else:
        print_findings(terminal, outcome.name or resolution.target, reported)

    return ExitCode.unloadable if isinstance(outcome, Problem) else report.verdict(reported)


@app.command(name="list")
def list_decks(*, format: FormatFlag = "text", session: SessionArgument) -> int:
    """List the decks installed on this system."""
    library = Library()
    roots, decks, malformed = library.roots(), library.decks(), library.malformed()

    if format == "json":
        shown = [arcana.printable(str(root)) for root in roots]
        _print_json(report.list_envelope(shown, decks, malformed))
    else:
        print_listing(session.terminal, roots, decks, malformed)
    return ExitCode.ok


def _list_codes(terminal: Terminal, format: Format) -> int:
    rules = arcana.rules()
    if format == "json":
        _print_json(report.catalogue_envelope(rules))
    else:
        print_codes(terminal, rules)
    return ExitCode.ok


def _explain(terminal: Terminal, format: Format, code: str) -> int:
    rule = arcana.find_rule(code)
    if rule is None:
        terminal.error(f"no such diagnostic code: {code}")
        return ExitCode.usage

    if format == "json":
        _print_json(report.explain_envelope(rule))
    else:
        print_rule(terminal, rule)
    return ExitCode.ok


def _print_json(envelope: dict[str, Any]) -> None:
    print(report.to_json(envelope))


def _print_version(terminal: Terminal) -> None:
    terminal.line(f"cartomancer {installed_version('cartomancer')}")
    terminal.line(f"libarcana {arcana.library_version()}")
    terminal.line(f"deck spec: {', '.join(arcana.spec_labels())}")


def _usage_error(terminal: Terminal, error: CycloptsError) -> int:
    error.verbose = False
    terminal.error(f"cartomancer: {' '.join(str(error).split())}")
    terminal.error_hint("Usage: cartomancer --help")
    return ExitCode.usage
