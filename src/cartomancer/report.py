# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""What a command concludes: the severity floor, the exit code and the JSON envelopes

Every JSON key is API, and an envelope has the same keys whether or not the deck loaded.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from enum import IntEnum
from typing import Any

from cartomancer.arcana import (
    Deck,
    DeckSummary,
    Diagnostic,
    MalformedDeck,
    Problem,
    Rule,
    Severity,
)


class ExitCode(IntEnum):
    """What a command can conclude. A crash exits 5, from the entry point"""

    ok = 0
    warnings = 1
    errors = 2
    unloadable = 3
    usage = 4


def apply_floor(found: Iterable[Diagnostic], floor: Severity) -> list[Diagnostic]:
    return [one for one in found if one.level >= floor]


def verdict(reported: Iterable[Diagnostic]) -> ExitCode:
    """The exit code for what was reported. Only warnings and errors count"""
    levels = {one.level for one in reported}
    if Severity.error in levels:
        return ExitCode.errors
    if Severity.warning in levels:
        return ExitCode.warnings
    return ExitCode.ok


def tally(reported: Iterable[Diagnostic]) -> dict[Severity, int]:
    """How many of each severity, worst first, zeros included"""
    counts = dict.fromkeys(sorted(Severity, reverse=True), 0)
    for one in reported:
        counts[one.level] += 1
    return counts


def validation_envelope(
    target: str, outcome: Deck | Problem, reported: Sequence[Diagnostic]
) -> dict[str, Any]:
    deck = outcome if isinstance(outcome, Deck) else None
    problem = outcome if isinstance(outcome, Problem) else None
    return {
        "target": target,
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


def list_envelope(
    roots: Iterable[str], decks: Iterable[DeckSummary], malformed: Iterable[MalformedDeck]
) -> dict[str, Any]:
    return {
        "roots": list(roots),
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


def catalogue_envelope(rules: Iterable[Rule]) -> dict[str, Any]:
    return {"rules": [_rule_entry(rule) for rule in rules]}


def explain_envelope(rule: Rule) -> dict[str, Any]:
    return {**_rule_entry(rule), "explanation": rule.explanation}


def to_json(envelope: dict[str, Any]) -> str:
    return json.dumps(envelope, indent=2, ensure_ascii=False)


def _rule_entry(rule: Rule) -> dict[str, Any]:
    return {
        "code": rule.code,
        "state": rule.state,
        "default_level": rule.default_level.name,
        "area": rule.area,
        "needs": rule.needs,
        "spec_refs": [
            {"schema_major": ref.schema_major, "anchor": ref.anchor, "url": ref.url}
            for ref in rule.citations
        ],
        # The arcana-tarot wheel does not expose it yet
        "applies_to": None,
        "experimental": rule.experimental,
    }
