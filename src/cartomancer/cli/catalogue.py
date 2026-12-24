# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The rule catalogue"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from cartomancer.arcana import Rule, find_rule, list_rules
from cartomancer.cli.exit_code import ExitCode
from cartomancer.cli.theme import Terminal

LABEL_WIDTH = 14


def run_list_codes(terminal: Terminal, *, as_json: bool) -> ExitCode:
    catalogue = list_rules()
    if as_json:
        terminal.print_json({"rules": [_entry(rule) for rule in catalogue]})
    else:
        _print_codes(terminal, catalogue)
    return ExitCode.ok


def run_explain(terminal: Terminal, code: str, *, as_json: bool) -> ExitCode:
    rule = find_rule(code)
    if rule is None:
        terminal.print_error(f"no such diagnostic code: {code}")
        return ExitCode.usage

    if as_json:
        terminal.print_json({**_entry(rule), "explanation": rule.explanation})
    else:
        print_rule(terminal, rule)
    return ExitCode.ok


def _entry(rule: Rule) -> dict[str, Any]:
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


def _print_codes(terminal: Terminal, catalogue: Sequence[Rule]) -> None:
    palette = terminal.theme.palette

    header = ("CODE", "STATE", "LEVEL", "AREA", "NEEDS")
    rows = [
        (rule.code, rule.state, rule.default_level.name, rule.area, rule.needs)
        for rule in catalogue
    ]
    code, state, level, area, needs = (
        max(map(len, column)) for column in zip(header, *rows, strict=True)
    )

    terminal.print_line(
        (
            f"{'CODE':{code}}  {'STATE':{state}}  {'LEVEL':{level}}  {'AREA':{area}}  NEEDS",
            palette.muted,
        )
    )

    for rule in catalogue:
        terminal.print_line(
            (f"{rule.code:{code}}", palette.accent),
            "  ",
            (f"{rule.state:{state}}", _state_style(terminal, rule)),
            "  ",
            (
                f"{rule.default_level.name:{level}}",
                terminal.theme.severity_style(rule.default_level),
            ),
            f"  {rule.area:{area}}  ",
            f"{rule.needs:{needs}}  " if rule.experimental else rule.needs,
            ("experimental" if rule.experimental else "", palette.muted),
        )


def print_rule(terminal: Terminal, rule: Rule) -> None:
    def field(label: str, value: str) -> None:
        terminal.print_line((label.ljust(LABEL_WIDTH), terminal.theme.palette.muted), value)

    level = rule.default_level
    terminal.print_line((rule.code, terminal.theme.severity_style(level)), f" ({level.name})")
    terminal.print_line()
    terminal.print_line(rule.explanation)
    terminal.print_line()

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
