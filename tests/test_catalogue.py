# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The rule catalogue. What to expect comes from the library, so a new release needs no edits"""

from __future__ import annotations

import json

import pytest
from conftest import Cli

from cartomancer import arcana
from cartomancer.arcana import Citation, Rule, Severity
from cartomancer.cli.catalogue import print_rule
from cartomancer.cli.theme import Terminal, Theme

RULES = arcana.list_rules()


def test_list_codes_prints_a_line_per_rule(cli: Cli) -> None:
    result = cli("validate", "--list-codes")
    header, *rows = result.out.splitlines()

    assert result.code == 0
    assert header.split() == ["CODE", "STATE", "LEVEL", "AREA", "NEEDS"]
    for rule, row in zip(RULES, rows, strict=True):
        cells = [rule.code, rule.state, rule.default_level.name, rule.area, rule.needs]
        assert row.split() == cells + ["experimental"] * rule.experimental
        assert row == row.rstrip()


def test_list_codes_json(cli: Cli) -> None:
    entries = json.loads(cli("validate", "--list-codes", "--format", "json").out)["rules"]
    for rule, entry in zip(RULES, entries, strict=True):
        assert entry == {
            "code": rule.code,
            "state": rule.state,
            "default_level": rule.default_level.name,
            "area": rule.area,
            "needs": rule.needs,
            "spec_refs": [vars(ref) for ref in rule.citations],
            "applies_to": None,
            "experimental": rule.experimental,
        }


def test_every_rule_has_a_known_state() -> None:
    assert {rule.state for rule in RULES} <= {"checked", "pending", "deferred"}


def test_citations_link_to_the_pinned_spec() -> None:
    urls = [ref.url for rule in RULES for ref in rule.citations]
    assert urls
    assert all(url.startswith("https://") and "#" in url for url in urls)


def test_explain_json_adds_the_explanation(cli: Cli) -> None:
    rule = RULES[0]
    entry = json.loads(cli("validate", "--explain", rule.code, "--format", "json").out)
    assert list(entry)[-1] == "explanation"
    assert entry["code"] == rule.code
    assert entry["explanation"] == rule.explanation


def test_explain_labels_only_the_first_citation(cli: Cli) -> None:
    rule = max(RULES, key=lambda rule: len(rule.citations))
    assert len(rule.citations) > 1

    result = cli("validate", "--explain", rule.code)
    assert result.code == 0
    assert rule.explanation in result.out
    assert result.out.count("spec:") == 1
    for ref in rule.citations:
        assert ref.url in result.out


def test_a_citation_without_a_pin_names_its_section(capsys: pytest.CaptureFixture[str]) -> None:
    rule = Rule(
        code="some-code",
        state="pending",
        default_level=Severity.info,
        area="deck",
        needs="document",
        citations=(Citation(9, "54-baseline", ""),),
        experimental=True,
        explanation="Why.",
    )
    print_rule(Terminal(Theme()), rule)
    out = capsys.readouterr().out
    assert "spec:         v9 54-baseline\n" in out
    assert out.endswith("experimental: yes\n")


@pytest.mark.parametrize("format", ["text", "json"])
def test_an_unknown_code_is_a_usage_error(format: str, cli: Cli) -> None:
    result = cli("validate", "--explain", "nope", "--format", format)
    assert (result.code, result.out) == (4, "")
    assert result.err == "✗ no such diagnostic code: nope\n"
