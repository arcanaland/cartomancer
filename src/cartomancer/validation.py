# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""Judging a deck's diagnostics"""

from __future__ import annotations

from collections.abc import Iterable

from cartomancer.arcana import Diagnostic, Severity


def filter_by_severity(found: Iterable[Diagnostic], floor: Severity) -> list[Diagnostic]:
    return [one for one in found if one.level >= floor]


def worst_severity(reported: Iterable[Diagnostic]) -> Severity | None:
    return max((one.level for one in reported), default=None)


def count_by_severity(reported: Iterable[Diagnostic]) -> dict[Severity, int]:
    """How many of each severity, worst first, zeros included"""
    counts = dict.fromkeys(sorted(Severity, reverse=True), 0)
    for one in reported:
        counts[one.level] += 1
    return counts
