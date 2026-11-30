#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

# Publish GeoCymru to GitHub Pages from a local build.
#
# One-time prerequisite: create an empty public repository named `geocymru`
# under the owner account (no README, no .gitignore). This script does not
# create repositories.
#
# Usage:
#   scripts/deploy_pages.sh
#   OWNER=someuser REPO=geocymru scripts/deploy_pages.sh
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OWNER=${OWNER:-PatrickMockridge}
REPO=${REPO:-geocymru}
REMOTE=${REMOTE:-git@github.com:$OWNER/$REPO.git}

if ! command -v mdbook >/dev/null 2>&1; then
  echo "mdbook is required to build the documentation book." >&2
  echo "Install mdBook 0.5.4, then rerun." >&2
  exit 1
fi

if ! gh repo view "$OWNER/$REPO" >/dev/null 2>&1; then
  echo "Repository $OWNER/$REPO does not exist." >&2
  echo "Create it as an empty public repo at https://github.com/new, then rerun." >&2
  exit 1
fi

if ! git -C "$ROOT" rev-parse --verify HEAD >/dev/null 2>&1; then
  echo "No commit in $ROOT; commit the source before deploying." >&2
  exit 1
fi

if ! git -C "$ROOT" remote get-url origin >/dev/null 2>&1; then
  git -C "$ROOT" remote add origin "$REMOTE"
fi
git -C "$ROOT" config --local credential.helper '!gh auth git-credential'
git -C "$ROOT" push -u origin main

VITE_BASE="/$REPO/" make -C "$ROOT" site

PAGES=$(mktemp -d)
trap 'rm -rf "$PAGES"' EXIT
cp -a "$ROOT/web/dist/." "$PAGES"/
touch "$PAGES/.nojekyll"
cd "$PAGES"
git init -q -b gh-pages
git config user.name "patrickmockridge"
git config user.email "patrickmockridge@gmail.com"
git config credential.helper '!gh auth git-credential'
git add -A
git commit -q -m "Deploy GeoCymru to GitHub Pages"
git branch -M gh-pages
git remote add origin "$REMOTE"
git push -f origin gh-pages

if ! gh api -X POST "repos/$OWNER/$REPO/pages" \
  -f 'source[branch]=gh-pages' -f 'source[path]=/' >/dev/null 2>&1; then
  gh api -X PUT "repos/$OWNER/$REPO/pages" \
    -f 'source[branch]=gh-pages' -f 'source[path]=/' >/dev/null
fi

BASE_URL="https://$(printf '%s' "$OWNER" | tr '[:upper:]' '[:lower:]').github.io/$REPO"
echo "Deployed: $BASE_URL/"
echo "Docs:     $BASE_URL/docs/"
echo "Pages source: gh-pages branch, root."
