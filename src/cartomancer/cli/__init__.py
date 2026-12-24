# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

"""The cartomancer command"""

from __future__ import annotations

import codecs
import signal
import sys
import traceback

from cartomancer.cli.exit_code import ExitCode


def main() -> None:
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    _force_utf8()

    try:
        # Here, so that a failed import is reported as a crash too
        from cartomancer.cli.app import run_command_line

        code = run_command_line(sys.argv[1:])
        sys.stdout.flush()
    except KeyboardInterrupt:
        sys.exit(ExitCode.interrupted)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        print("cartomancer: internal error", file=sys.stderr)
        sys.exit(ExitCode.internal)

    sys.exit(code)


def _force_utf8() -> None:
    """Write UTF-8 in any locale"""
    codecs.register_error("cartomancer.replace", _replace_unencodable)
    for stream in (sys.stdout, sys.stderr):
        if reconfigure := getattr(stream, "reconfigure", None):
            reconfigure(encoding="utf-8", errors="cartomancer.replace")


def _replace_unencodable(error: UnicodeError) -> tuple[bytes, int]:
    if not isinstance(error, UnicodeEncodeError):
        raise error

    return "\N{REPLACEMENT CHARACTER}".encode() * (error.end - error.start), error.end
