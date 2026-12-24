# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""Finding and loading a deck"""

from __future__ import annotations

import os
from dataclasses import dataclass

from cartomancer.arcana import Deck, Library, Problem, printable_name


@dataclass(frozen=True)
class LoadResult:
    """A deck, or why there is none, and where it was looked for"""

    location: str
    outcome: Deck | Problem


def load_deck(library: Library, target: str) -> LoadResult:
    """Load a directory if `target` is one, and an installed deck by name if not"""
    if os.path.isdir(target):
        return LoadResult(
            location=printable_name(os.path.realpath(target)),
            outcome=library.load_directory(target),
        )

    return load_installed(library, target)


def load_installed(library: Library, name: str) -> LoadResult:
    path = library.find_deck(name)
    if path is not None:
        return LoadResult(
            location=printable_name(str(path)), outcome=library.load_installed(name)
        )

    shown = printable_name(name)
    # A name with a separator was almost certainly meant as a path
    message = (
        f"no deck directory at '{shown}'"
        if os.sep in name
        else f"no deck named '{shown}' in the library"
    )
    return LoadResult(location=shown, outcome=Problem("not_found", message))
