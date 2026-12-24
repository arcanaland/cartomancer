# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import IO, Any, Literal

from rich.console import Console
from rich.text import Text

from cartomancer.arcana import Severity

type ColorMode = Literal["auto", "always", "never", "256", "truecolor"]

FALLBACK_WIDTH = 80


class ColorDepth(Enum):
    """Rich's vocab"""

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


PLAIN_PALETTE = Palette("", "", "", "", "", "", "", "")

PALETTES = {
    ColorDepth.none: PLAIN_PALETTE,
    ColorDepth.ansi16: Palette(
        strong="bold",
        muted="dim",
        accent="cyan",
        success="green",
        error="bold red",
        warning="bold yellow",
        info="bold cyan",
        pedantic="dim",
    ),
    ColorDepth.indexed_256: Palette(
        strong="bold",
        muted="color(245)",
        accent="color(44)",
        success="color(77)",
        error="bold color(203)",
        warning="color(214)",
        info="color(81)",
        pedantic="color(245)",
    ),
    ColorDepth.truecolor: Palette(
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
    depth: ColorDepth = ColorDepth.none
    glyphs: Glyphs = ASCII_GLYPHS
    width: int | None = None

    @property
    def palette(self) -> Palette:
        return PALETTES[self.depth]

    def severity_style(self, level: Severity) -> str:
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
    def __init__(self, theme: Theme) -> None:
        self.theme = theme
        self.console = _console(sys.stdout, theme)
        self._errors = _console(sys.stderr, theme)

    def print_line(self, *parts: str | tuple[str, str]) -> None:
        """Print one line (not wrapped or cropped)"""
        self.console.print(Text.assemble(*parts), soft_wrap=True)

    def print_json(self, envelope: dict[str, Any]) -> None:
        """Print a JSON document, which Rich must not touch"""
        print(json.dumps(envelope, indent=2, ensure_ascii=False))

    def print_error(self, message: str) -> None:
        mark = (self.theme.glyphs.bad, self.theme.palette.error)
        self._errors.print(Text.assemble(mark, " ", message), soft_wrap=True)

    def print_error_hint(self, message: str) -> None:
        self._errors.print(Text(message), soft_wrap=True)


def resolve_theme(when: ColorMode | None, environment: Mapping[str, str] = os.environ) -> Theme:
    tty = sys.stdout.isatty()
    return Theme(
        depth=resolve_depth(when, tty=tty, environment=environment),
        glyphs=glyphs_for_locale(environment),
        width=resolve_width(environment, _window_columns() if tty else None, tty=tty),
    )


def resolve_depth(
    when: ColorMode | None, *, tty: bool, environment: Mapping[str, str]
) -> ColorDepth:
    match when:
        case "never":
            return ColorDepth.none
        case "256":
            return ColorDepth.indexed_256
        case "truecolor":
            return ColorDepth.truecolor
        case "always":
            return _advertised_depth(environment)
        case None if environment.get("NO_COLOR", ""):  # https://no-color.org
            return ColorDepth.none
        case "auto" | None:
            return _advertised_depth(environment) if tty else ColorDepth.none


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


def truncate_text(text: str, limit: int, ellipsis: str) -> str:
    """Fit text to a limit"""
    if len(text) <= limit:
        return text

    if len(ellipsis) >= limit:
        return text[:limit]

    return text[: limit - len(ellipsis)] + ellipsis


def _advertised_depth(environment: Mapping[str, str]) -> ColorDepth:
    if environment.get("COLORTERM") in ("truecolor", "24bit"):
        return ColorDepth.truecolor
    if "256color" in environment.get("TERM", ""):
        return ColorDepth.indexed_256
    return ColorDepth.ansi16


def _window_columns() -> int | None:
    try:
        return os.get_terminal_size(sys.stdout.fileno()).columns
    except OSError:
        return None


def _console(stream: IO[str], theme: Theme) -> Console:
    return Console(
        file=stream,
        color_system=theme.depth.value,
        force_terminal=theme.depth is not ColorDepth.none,
        no_color=False,
        width=theme.width or FALLBACK_WIDTH,
        markup=False,
        highlight=False,
        emoji=False,
    )
