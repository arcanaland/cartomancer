#!/bin/bash
# SPDX-FileCopyrightText: 2026 Adam Fidel
# SPDX-License-Identifier: MIT
#
#   release.sh check [REV]    build REV from a clean worktree and check it
#   release.sh tag [REV]      check, then tag v<version> and push the tag
#   release.sh verify VERSION check a published release against a local build

set -euo pipefail
shopt -s inherit_errexit

repo=arcanaland/cartomancer

die() {
  echo "release: $*" >&2
  exit 1
}

work=$(mktemp -d -t cartomancer-release.XXXXXX)
cleanup() {
  rm -rf "$work"
  git worktree prune
}
trap cleanup EXIT

# Run a command in a fresh worktree of $1, so nothing untracked in this checkout can reach it.
in_clean_worktree() {
  local commit=$1 tree
  shift
  tree=$(mktemp -d -p "$work" tree.XXXXXX)
  git worktree add --quiet --detach "$tree" "$commit"
  (cd "$tree" && "$@")
  git worktree remove --force "$tree"
}

build_clean() {
  in_clean_worktree "$1" uv build --quiet --sdist --wheel -o "$2" .
}

wheel_version() {
  unzip -p "$1"/*.whl '*.dist-info/METADATA' | sed -n 's/^Version: //p'
}

# Listing the codes proves that the arcana-tarot wheel loads.
smoke_test() {
  "$1" --version >/dev/null
  "$1" validate --list-codes >/dev/null
}

changelog_section() {
  awk -v head="## [$2]" '
    index($0, "## [") == 1 { on = (index($0, head) == 1); next }
    on
  ' <(git show "$1:CHANGELOG.md")
}

# Prints the version on stdout, after building and checking $1. Everything else goes to stderr.
check() {
  local rev=${1:-origin/main} commit version

  git fetch --quiet --tags origin
  commit=$(git rev-parse --verify "$rev^{commit}") || die "no commit $rev"
  git merge-base --is-ancestor "$commit" origin/main || die "$rev isn't on origin/main"
  echo "commit: $commit" >&2

  build_clean "$commit" "$work/dist"
  version=$(wheel_version "$work/dist")
  echo "version: $version" >&2

  if git rev-parse --quiet --verify "refs/tags/v$version" >/dev/null; then
    die "v$version is already tagged"
  fi
  grep -qE "^## \[${version//./\\.}\] - [0-9]{4}-[0-9]{2}-[0-9]{2}\$" <(git show "$commit:CHANGELOG.md") ||
    die "CHANGELOG.md's heading for $version has no date"
  grep -q '[^[:space:]]' <(changelog_section "$commit" "$version") ||
    die "CHANGELOG.md has no section for $version"

  echo "running just check in a clean worktree" >&2
  in_clean_worktree "$commit" just check >&2

  (cd "$work/dist" && sha256sum -- *) >&2
  echo "$version"
}

tag() {
  local rev=${1:-origin/main} commit version
  version=$(check "$rev")
  commit=$(git rev-parse --verify "$rev^{commit}")
  git tag -a "v$version" -m "cartomancer $version" "$commit"
  git push origin "v$version"
  echo "pushed v$version; when the release workflow finishes: just release-verify $version"
}

verify() {
  local version=${1:?usage: release.sh verify VERSION} name local_sum published_sum
  local assets=$work/release

  gh release download "v$version" --repo "$repo" --dir "$assets"
  (cd "$assets" && sha256sum --check --strict SHA256SUMS)

  git fetch --quiet --tags origin
  build_clean "v$version" "$work/dist"
  for name in "arcana_cartomancer-$version-py3-none-any.whl" "arcana_cartomancer-$version.tar.gz"; do
    [ -f "$assets/$name" ] || die "the release has no $name"
    local_sum=$(sha256sum "$work/dist/$name" | cut -d' ' -f1)
    published_sum=$(sha256sum "$assets/$name" | cut -d' ' -f1)
    if [ "$local_sum" != "$published_sum" ]; then
      die "$name differs from a local build ($published_sum published, $local_sum local)"
    fi
    gh attestation verify "$assets/$name" --repo "$repo" >/dev/null
    echo "$name: matches a local build, attestation verified"
  done

  local wheel=$assets/arcana_cartomancer-$version-py3-none-any.whl
  UV_TOOL_DIR=$work/tools UV_TOOL_BIN_DIR=$work/bin \
    uv tool install --quiet "git+https://github.com/$repo@v$version"
  smoke_test "$work/bin/cartomancer"
  echo "uv tool install from git: ok"

  UV_TOOL_DIR=$work/pypi-tools UV_TOOL_BIN_DIR=$work/pypi-bin \
    uv tool install --quiet --refresh "arcana-cartomancer==$version"
  smoke_test "$work/pypi-bin/cartomancer"
  echo "uv tool install from PyPI: ok"

  uv venv --quiet -p 3.14 "$work/uv-venv"
  VIRTUAL_ENV=$work/uv-venv uv pip install --quiet "$wheel"
  smoke_test "$work/uv-venv/bin/cartomancer"
  echo "uv pip install of the wheel: ok"

  uv venv --quiet --seed -p 3.14 "$work/pip-venv"
  "$work/pip-venv/bin/pip" install --quiet "$wheel"
  smoke_test "$work/pip-venv/bin/cartomancer"
  echo "pip install of the wheel: ok"
}

case ${1:-} in
check) check "${2:-}" >/dev/null ;;
tag) tag "${2:-}" ;;
verify) verify "${2:-}" ;;
*) die "usage: release.sh check [REV] | tag [REV] | verify VERSION" ;;
esac
