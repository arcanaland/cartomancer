# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""How output looks: colour, glyphs and width, resolved once from the flags and environment"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import IO, Literal

from rich.console import Console
from rich.text import Text

from cartomancer.arcana import Severity

type When = Literal["auto", "always", "never", "256", "truecolor"]

# What a terminal is assumed to be when it will not say how wide it is
FALLBACK_WIDTH = 80


class Depth(Enum):
    """How much colour the output takes, by Rich's name for it"""

    none = None
    ansi16 = "standard"
    indexed_256 = "256"
    truecolor = "truecolor"


@dataclass(frozen=True)
class Palette:
    """A Rich style for each role"""

    strong: str
    muted: str
    accent: str
    success: str
    error: str
    warning: str
    info: str
    pedantic: str


PLAIN = Palette("", "", "", "", "", "", "", "")

PALETTES = {
    Depth.none: PLAIN,
    Depth.ansi16: Palette(
        strong="bold",
        muted="dim",
        accent="cyan",
        success="green",
        error="bold red",
        warning="bold yellow",
        info="bold cyan",
        pedantic="dim",
    ),
    Depth.indexed_256: Palette(
        strong="bold",
        muted="color(245)",
        accent="color(44)",
        success="color(77)",
        error="bold color(203)",
        warning="color(214)",
        info="color(81)",
        pedantic="color(245)",
    ),
    Depth.truecolor: Palette(
        strong="bold",
        muted="#888888",
        accent="#26c6da",
        success="#4caf50",
        error="bold #ef5350",
        warning="#ffa726",
        info="#42a5f5",
        pedantic="#888888",
    ),
}


@dataclass(frozen=True)
class Glyphs:
    ok: str
    bad: str
    warn: str
    arrow: str
    ellipsis: str
    dash: str


UNICODE_GLYPHS = Glyphs(ok="✓", bad="✗", warn="⚠", arrow="→", ellipsis="…", dash="·")
ASCII_GLYPHS = Glyphs(ok="[ok]", bad="[x]", warn="[!]", arrow="->", ellipsis="...", dash="-")


@dataclass(frozen=True)
class Theme:
    """`width` is None when lines may be any length"""

    depth: Depth = Depth.none
    glyphs: Glyphs = ASCII_GLYPHS
    width: int | None = None

    @property
    def palette(self) -> Palette:
        return PALETTES[self.depth]

    def severity(self, level: Severity) -> str:
        match level:
            case Severity.error:
                return self.palette.error
            case Severity.warning:
                return self.palette.warning
            case Severity.info:
                return self.palette.info
            case Severity.pedantic:
                return self.palette.pedantic


class Terminal:
    """Stdout and stderr, both in one theme"""

    def __init__(self, theme: Theme) -> None:
        self.theme = theme
        self.console = _console(sys.stdout, theme)
        self._errors = _console(sys.stderr, theme)

    def line(self, *parts: str | tuple[str, str]) -> None:
        """Print one line of plain and `(text, style)` parts, never wrapped or cropped"""
        self.console.print(Text.assemble(*parts), soft_wrap=True)

    def error(self, message: str) -> None:
        """Print one line to stderr behind the failure mark"""
        mark = (self.theme.glyphs.bad, self.theme.palette.error)
        self._errors.print(Text.assemble(mark, " ", message), soft_wrap=True)

    def error_hint(self, message: str) -> None:
        self._errors.print(Text(message), soft_wrap=True)


def resolve_theme(when: When | None, environment: Mapping[str, str] = os.environ) -> Theme:
    tty = sys.stdout.isatty()
    return Theme(
        depth=resolve_depth(when, tty=tty, environment=environment),
        glyphs=glyphs_for_locale(environment),
        width=resolve_width(environment, _window_columns() if tty else None, tty=tty),
    )


def resolve_depth(when: When | None, *, tty: bool, environment: Mapping[str, str]) -> Depth:
    """An explicit --color beats NO_COLOR, which beats whether stdout is a terminal"""
    match when:
        case "never":
            return Depth.none
        case "256":
            return Depth.indexed_256
        case "truecolor":
            return Depth.truecolor
        case "always":
            return _advertised_depth(environment)
        case None if environment.get("NO_COLOR", ""):  # https://no-color.org
            return Depth.none
        case "auto" | None:
            return _advertised_depth(environment) if tty else Depth.none


def glyphs_for_locale(environment: Mapping[str, str]) -> Glyphs:
    names = ("LC_ALL", "LC_CTYPE", "LANG")
    locale = next((value for name in names if (value := environment.get(name, ""))), "")
    # language_TERRITORY.codeset@modifier
    codeset = locale.rpartition(".")[2].partition("@")[0] if "." in locale else ""
    folded = codeset.lower().replace("-", "").replace("_", "")
    return UNICODE_GLYPHS if folded == "utf8" else ASCII_GLYPHS


def resolve_width(
    environment: Mapping[str, str], window: int | None, *, tty: bool
) -> int | None:
    asked = environment.get("COLUMNS", "")
    if asked.isascii() and asked.isdigit() and int(asked) > 0:
        return int(asked)
    if not tty:
        return None
    return window or FALLBACK_WIDTH


def fit(text: str, limit: int, ellipsis: str) -> str:
    """`text`, cut to `limit` characters and ending in `ellipsis` when it is too long"""
    if len(text) <= limit:
        return text
    if len(ellipsis) >= limit:
        return text[:limit]
    return text[: limit - len(ellipsis)] + ellipsis


def _advertised_depth(environment: Mapping[str, str]) -> Depth:
    if environment.get("COLORTERM") in ("truecolor", "24bit"):
        return Depth.truecolor
    if "256color" in environment.get("TERM", ""):
        return Depth.indexed_256
    return Depth.ansi16


def _window_columns() -> int | None:
    try:
        return os.get_terminal_size(sys.stdout.fileno()).columns
    except OSError:
        return None


def _console(stream: IO[str], theme: Theme) -> Console:
    # Everything Rich would otherwise work out for itself is answered here
    return Console(
        file=stream,
        color_system=theme.depth.value,
        force_terminal=theme.depth is not Depth.none,
        no_color=False,
        width=theme.width or FALLBACK_WIDTH,
        markup=False,
        highlight=False,
        emoji=False,
    )
