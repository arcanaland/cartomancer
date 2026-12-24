# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The shim around libarcana: its types, copied into ours"""

from __future__ import annotations

import contextlib
import os
from collections.abc import Callable
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path

import arcana_tarot as arcana


class Severity(IntEnum):
    """How bad a diagnostic is, mildest first. The names are the ones we print"""

    pedantic = 0
    info = 1
    warning = 2
    error = 3


@dataclass(frozen=True)
class Problem:
    """Why a deck could not be loaded"""

    code: str
    message: str


@dataclass(frozen=True)
class Diagnostic:
    level: Severity
    code: str
    message: str
    card: str | None = None
    path: str | None = None
    key: str | None = None


@dataclass(frozen=True)
class Deck:
    name: str
    identifier: str | None
    schema_version: str
    handle: arcana.deck


@dataclass(frozen=True)
class DeckSummary:
    directory_name: str
    path: str
    identifier: str | None
    name: str
    version: str
    artist: str | None
    icon: str | None
    card_count: int


@dataclass(frozen=True)
class MalformedDeck:
    directory_name: str
    path: str
    problem: Problem


@dataclass(frozen=True)
class Citation:
    """A section of the spec. `url` is empty when the library has no pin for its major"""

    schema_major: int
    anchor: str
    url: str


@dataclass(frozen=True)
class Rule:
    code: str
    state: str
    default_level: Severity
    area: str
    needs: str
    citations: tuple[Citation, ...]
    experimental: bool
    explanation: str


class Library:
    """The decks installed on this system"""

    def __init__(self) -> None:
        self._library = arcana.deck_library()

    def roots(self) -> list[Path]:
        return [Path(root) for root in self._library.roots()]

    def decks(self) -> list[DeckSummary]:
        return [_summary(raw) for raw in self._library.decks()]

    def malformed(self) -> list[MalformedDeck]:
        return [
            MalformedDeck(
                directory_name=_text(lambda raw=raw: raw.directory_name),
                path=_path_text(raw.path),
                problem=_problem(raw.problem),
            )
            for raw in self._library.malformed_decks()
        ]

    def find(self, name: str) -> Path | None:
        """The directory of the deck whose directory name is `name`"""
        if _is_utf8(name):
            found = self._library.find(name)
            return None if found is None else Path(found.path)

        # The binding takes only valid UTF-8 names
        return next((raw.path for raw in self._library.decks() if raw.path.name == name), None)

    def load(self, name: str) -> Deck | Problem:
        """Load a deck that `find` found"""
        if _is_utf8(name):
            return _load(lambda: self._library.load(name))

        path = self.find(name)
        assert path is not None
        return self.load_external(str(path))

    def load_external(self, directory: str) -> Deck | Problem:
        # Stopgap: the binding segfaults on an error message that is not valid UTF-8, and the
        # message holds the path. Try such a deck from inside, where its path is "."
        if not _is_utf8(directory):
            try:
                with contextlib.chdir(directory):
                    inside = _load(lambda: self._library.load_external("."))
            except OSError as error:
                return Problem("io_error", error.strerror or "cannot be entered")
            if isinstance(inside, Problem):
                return inside

        return _load(lambda: self._library.load_external(directory))


def validate(deck: Deck) -> list[Diagnostic]:
    return [
        Diagnostic(
            level=Severity[raw.level.name],
            code=raw.code,
            message=_text(lambda raw=raw: raw.message),
            card=_optional_text(lambda raw=raw: raw.card),
            path=None if raw.path is None else _path_text(raw.path),
            key=_optional_text(lambda raw=raw: raw.key),
        )
        for raw in arcana.validate(deck.handle)
    ]


def rules() -> list[Rule]:
    return [_rule(raw) for raw in arcana.rules()]


def find_rule(code: str) -> Rule | None:
    raw = arcana.find_rule(code) if _is_utf8(code) else None
    return None if raw is None else _rule(raw)


def library_version() -> str:
    return str(arcana.__version__)


def spec_labels() -> list[str]:
    """The spec versions the library's rules cite"""
    return [
        pin.label.removeprefix("v") or f"v{pin.schema_major}@{pin.revision[:7]}"
        for pin in arcana.spec_pins()
    ]


def _load(load: Callable[[], arcana.deck]) -> Deck | Problem:
    try:
        raw = load()
    except arcana.deck_error as error:
        return _problem(error)

    return Deck(
        name=raw.metadata.name,
        identifier=raw.metadata.identifier,
        schema_version=raw.metadata.schema_version,
        handle=raw,
    )


def _problem(raw: arcana.error | arcana.deck_error) -> Problem:
    return Problem(raw.code.name, _text(lambda: raw.message))


def _summary(raw: arcana.deck_summary) -> DeckSummary:
    return DeckSummary(
        directory_name=_text(lambda: raw.directory_name),
        path=_path_text(raw.path),
        identifier=raw.identifier,
        name=raw.name,
        version=raw.version,
        artist=raw.artist,
        icon=None if raw.icon is None else _path_text(raw.icon),
        card_count=raw.card_count,
    )


def _rule(raw: arcana.rule) -> Rule:
    state = arcana.state_of(raw.code)
    return Rule(
        code=raw.code,
        state="unknown" if state is None else state.name,
        default_level=Severity[raw.default_level.name],
        area=raw.area,
        needs=raw.needs.name,
        citations=tuple(
            Citation(section.schema_major, section.anchor, arcana.spec_url(section))
            for section in raw.citations()
        ),
        experimental=raw.experimental,
        explanation=raw.explanation,
    )


def _text(read: Callable[[], str]) -> str:
    """A string field that may quote a file name, with U+FFFD for whatever is not UTF-8"""
    try:
        return read()
    except UnicodeDecodeError as error:
        return error.object.decode("utf-8", "replace")


def _optional_text(read: Callable[[], str | None]) -> str | None:
    try:
        return read()
    except UnicodeDecodeError as error:
        return error.object.decode("utf-8", "replace")


def _path_text(path: Path) -> str:
    return printable(str(path))


def printable(name: str) -> str:
    """A file name or argument as the OS gave it, with U+FFFD for whatever is not UTF-8"""
    return os.fsencode(name).decode("utf-8", "replace")


def _is_utf8(name: str) -> bool:
    try:
        name.encode()
    except UnicodeEncodeError:
        return False
    return True
