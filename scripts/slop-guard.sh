#!/bin/bash
# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

set -euo pipefail

pattern='(^|[^[:alnum:]_])(RFC|ADR|TASK)-[0-9]+'

if [ $# -eq 0 ]; then
  source=(--untracked)
  set -- '*.py' '*.sh' '*.just' 'justfile' '*.toml' '*.yml' '*.yaml' '*.md'
else
  source=(--cached)
fi

if git grep -nE ${source[@]+"${source[@]}"} "$pattern" -- "$@"; then
  echo "slop detected: keep doc IDs out of here"
  exit 1
fi
