# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""Which deck a command acts on"""

from __future__ import annotations

import os
from dataclasses import dataclass

from cartomancer.arcana import Deck, Library, Problem, printable


@dataclass(frozen=True)
class Resolution:
    target: str
    outcome: Deck | Problem


def resolve(library: Library, *, deck: str | None, target: str | None) -> Resolution:
    """Load `deck` by name, or else `target` as a directory if it is one and by name if not"""
    if deck is not None:
        return _by_name(library, deck)

    requested = "." if target is None else target
    if os.path.isdir(requested):
        return Resolution(
            target=printable(os.path.realpath(requested)),
            outcome=library.load_external(requested),
        )

    return _by_name(library, requested)


def _by_name(library: Library, name: str) -> Resolution:
    path = library.find(name)
    if path is not None:
        return Resolution(target=printable(str(path)), outcome=library.load(name))

    shown = printable(name)
    # A name with a separator was almost certainly meant as a path
    message = (
        f"no deck directory at '{shown}'"
        if os.sep in name
        else f"no deck named '{shown}' in the library"
    )
    return Resolution(target=shown, outcome=Problem("not_found", message))
