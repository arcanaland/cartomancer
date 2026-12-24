# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""Finding and loading a deck"""

from __future__ import annotations

import os
from dataclasses import dataclass

from cartomancer.arcana import Deck, Library, Problem, printable


@dataclass(frozen=True)
class Opened:
    """A deck, or why there is none, and where it was looked for"""

    location: str
    outcome: Deck | Problem


def open_deck(library: Library, target: str) -> Opened:
    """Open a directory if `target` is one, and an installed deck by name if not"""
    if os.path.isdir(target):
        return Opened(
            location=printable(os.path.realpath(target)),
            outcome=library.load_external(target),
        )

    return open_installed(library, target)


def open_installed(library: Library, name: str) -> Opened:
    path = library.find(name)
    if path is not None:
        return Opened(location=printable(str(path)), outcome=library.load(name))

    shown = printable(name)
    # A name with a separator was almost certainly meant as a path
    message = (
        f"no deck directory at '{shown}'"
        if os.sep in name
        else f"no deck named '{shown}' in the library"
    )
    return Opened(location=shown, outcome=Problem("not_found", message))
