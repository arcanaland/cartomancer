# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    ok = 0
    warnings = 1
    errors = 2
    unloadable = 3
    usage = 4
    internal = 5
    interrupted = 130
