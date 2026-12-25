# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT

default: check

# Every gate: lint, then tests
check: lint lint-reuse test

test:
    uv run --frozen pytest -q

run *ARGS:
    uv run cartomancer {{ARGS}}

# Rewrite Python and Markdown in place
fmt:
    uv run --frozen ruff format
    uv run --frozen rumdl fmt .

lint:
    uv run --frozen ruff check
    uv run --frozen ruff format --check
    uv run --frozen tombi format --check
    uv run --frozen tombi lint --error-on-warnings
    uv run --frozen ty check
    uv run --frozen lint-imports --no-cache
    uv run --frozen rumdl check .
    ./scripts/slop-guard.sh

# Check that every file declares its copyright and licence
lint-reuse:
    uvx reuse lint

# Check if ready to tag
release-check rev="origin/main":
    ./scripts/release.sh check {{rev}}

# Tag and push tag
[confirm("Tag and push? CI publishes to PyPI and GitHub Releases from the tag. [y/N]")]
release rev="origin/main":
    ./scripts/release.sh tag {{rev}}

# Check a published release
release-verify version:
    ./scripts/release.sh verify {{version}}
