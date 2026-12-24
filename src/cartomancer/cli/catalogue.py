# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""What `--list-codes` and `--explain` print about the rules"""

from __future__ import annotations

from collections.abc import Sequence

from cartomancer.arcana import Rule
from cartomancer.cli.theme import Terminal

LABEL_WIDTH = 14


def print_codes(terminal: Terminal, rules: Sequence[Rule]) -> None:
    palette = terminal.theme.palette

    header = ("CODE", "STATE", "LEVEL", "AREA", "NEEDS")
    rows = [
        (rule.code, rule.state, rule.default_level.name, rule.area, rule.needs)
        for rule in rules
    ]
    code, state, level, area, needs = (
        max(map(len, column)) for column in zip(header, *rows, strict=True)
    )

    terminal.line(
        (
            f"{'CODE':{code}}  {'STATE':{state}}  {'LEVEL':{level}}  {'AREA':{area}}  NEEDS",
            palette.muted,
        )
    )
    for rule in rules:
        terminal.line(
            (f"{rule.code:{code}}", palette.accent),
            "  ",
            (f"{rule.state:{state}}", _state_style(terminal, rule)),
            "  ",
            (f"{rule.default_level.name:{level}}", terminal.theme.severity(rule.default_level)),
            f"  {rule.area:{area}}  ",
            f"{rule.needs:{needs}}  " if rule.experimental else rule.needs,
            ("experimental" if rule.experimental else "", palette.muted),
        )


def print_rule(terminal: Terminal, rule: Rule) -> None:
    def field(label: str, value: str) -> None:
        terminal.line((label.ljust(LABEL_WIDTH), terminal.theme.palette.muted), value)

    level = rule.default_level
    terminal.line((rule.code, terminal.theme.severity(level)), f" ({level.name})")
    terminal.line()
    terminal.line(rule.explanation)
    terminal.line()

    field("state:", rule.state)
    field("area:", rule.area)
    field("needs:", rule.needs)
    for index, ref in enumerate(rule.citations):
        # A major the library has no pin for has no URL, so name the section instead
        field("" if index else "spec:", ref.url or f"v{ref.schema_major} {ref.anchor}")
    if rule.experimental:
        field("experimental:", "yes")


def _state_style(terminal: Terminal, rule: Rule) -> str:
    palette = terminal.theme.palette
    return palette.success if rule.state == "checked" else palette.muted
