# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The cartomancer command"""

from __future__ import annotations

import codecs
import signal
import sys
import traceback

INTERNAL_ERROR = 5
INTERRUPTED = 130


def main() -> None:
    """The console script. Every way out of it is a documented exit code"""
    # `cartomancer list | head -1` ends quietly, as any other filter's input would
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    _write_utf8()

    try:
        # Here, so that a failed import is reported as a crash too
        from cartomancer.cli.app import run

        code = run(sys.argv[1:])
        sys.stdout.flush()
    except KeyboardInterrupt:
        sys.exit(INTERRUPTED)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        print("cartomancer: internal error", file=sys.stderr)
        sys.exit(INTERNAL_ERROR)

    sys.exit(code)


def _write_utf8() -> None:
    """Write UTF-8 in any locale, with U+FFFD for what cannot be encoded"""
    codecs.register_error("cartomancer.replace", _replace)
    for stream in (sys.stdout, sys.stderr):
        # Already closed, or replaced by something that is not a text file
        if reconfigure := getattr(stream, "reconfigure", None):
            reconfigure(encoding="utf-8", errors="cartomancer.replace")


def _replace(error: UnicodeError) -> tuple[bytes, int]:
    if not isinstance(error, UnicodeEncodeError):
        raise error
    # As bytes: the UTF-8 encoder rejects a replacement string that is not ASCII
    return "\N{REPLACEMENT CHARACTER}".encode() * (error.end - error.start), error.end
