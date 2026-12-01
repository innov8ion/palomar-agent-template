#!/usr/bin/env bash
set -euo pipefail

# Refresh this repository's guidance files from the latest tagged version of the
# template it was created from. It copies Markdown guidance only: the files matched
# by ALLOW_RE below, and nothing else. It never runs anything it downloads.
#
# Usage:
#   scripts/update-guidance.sh [--check] [--owner-approved]
#                              [--template OWNER/NAME] [--tag vX.Y.Z] [--source-dir DIR]
#
#   --check           report what would happen; write nothing
#   --owner-approved  apply an update the owner has seen and agreed to (see exit code 3)
#   --template        the template repository, if GitHub does not record one
#   --tag             a specific version tag instead of the latest
#   --source-dir      read the template's files from a local directory (tests, offline use)
#
# Exit codes:
#   0  already up to date, or updated and committed
#   3  the owner must see the difference first; nothing was written
#   1  error

ALLOW_RE='^(AGENTS\.md|CLAUDE\.md|GEMINI\.md|CHANGELOG\.md|\.template-version|docs/PROTOCOL\.md|\.claude/agents/[^/]+\.md|\.claude/rules/[^/]+\.md|\.agents/skills/[^/]+/SKILL\.md)$'
COMMIT_PREFIX='Update template guidance to '

check=0
approved=0
template=""
tag=""
source_dir=""
while [ $# -gt 0 ]; do
  case "$1" in
    --check) check=1; shift ;;
    --owner-approved) approved=1; shift ;;
    --template) template="$2"; shift 2 ;;
    --tag) tag="$2"; shift 2 ;;
    --source-dir) source_dir="$2"; shift 2 ;;
    *) sed -n '3,21p' "$0" >&2; exit 1 ;;
  esac
done

root=$(git rev-parse --show-toplevel)
cd "$root"

tmp=$(mktemp -d "${TMPDIR:-/tmp}/update-guidance.XXXXXX")
trap 'rm -rf "$tmp"' EXIT

local_version=$(tr -d '[:space:]' < .template-version 2>/dev/null || true)
[ -n "$local_version" ] || local_version="0.0.0"

if [ -n "$source_dir" ]; then
  src=$(cd "$source_dir" && pwd)
else
  if [ -z "$template" ]; then
    template=$(gh repo view --json templateRepository \
      -q '.templateRepository | "\(.owner.login)/\(.name)"' 2>/dev/null || true)
  fi
  if [ -z "$template" ] || [ "$template" = "/" ] || [ "$template" = "null/null" ]; then
    echo "No template is recorded for this repository (it is the template itself, or a fork). Nothing to do."
    exit 0
  fi
  url="https://github.com/$template"
  if [ -z "$tag" ]; then
    tag=$(git ls-remote --tags --refs "$url" 'v*' | sed 's|.*refs/tags/||' \
      | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -1 || true)
  fi
  if [ -z "$tag" ]; then
    echo "$template has no vX.Y.Z tag. Nothing to do."
    exit 0
  fi
  git clone -q --depth 1 --branch "$tag" "$url" "$tmp/src" 2>/dev/null
  src="$tmp/src"
fi

new_version=$(tr -d '[:space:]' < "$src/.template-version" 2>/dev/null || true)
if [ -z "$new_version" ]; then
  echo "error: the template has no .template-version" >&2
  exit 1
fi
label="${tag:-v$new_version}"

newest=$(printf '%s\n%s\n' "$local_version" "$new_version" | sort -V | tail -1)
if [ "$newest" = "$local_version" ]; then
  echo "Up to date: this repository's guidance is $local_version; the template's latest is $new_version."
  exit 0
fi

# Guidance files in the template, and tracked or untracked ones here.
if git -C "$src" rev-parse --git-dir >/dev/null 2>&1; then
  git -C "$src" ls-files
else
  (cd "$src" && find . -type f | sed 's|^\./||')
fi | grep -E "$ALLOW_RE" | sort > "$tmp/new.txt"
{ git ls-files; git ls-files --others --exclude-standard; } | grep -E "$ALLOW_RE" | sort -u > "$tmp/local.txt"

: > "$tmp/changed.txt"
while IFS= read -r f; do
  if [ ! -f "$f" ] || ! cmp -s "$src/$f" "$f"; then echo "$f" >> "$tmp/changed.txt"; fi
done < "$tmp/new.txt"
comm -23 "$tmp/local.txt" "$tmp/new.txt" > "$tmp/removed.txt"

if [ ! -s "$tmp/changed.txt" ] && [ ! -s "$tmp/removed.txt" ]; then
  echo "Up to date: no guidance file differs from $label."
  exit 0
fi

# A section from its heading to the next "## " heading; "to_end" keeps going to the end of the file.
section() { # file heading [to_end]
  [ -f "$1" ] || return 0
  awk -v h="$2" -v to_end="${3:-}" \
    'index($0, h) == 1 { p = 1; print; next } p && /^## / && to_end == "" { exit } p { print }' "$1"
}

: > "$tmp/reasons.txt"
protected() { # label file heading [to_end]
  section "$2" "$3" "${4:-}" > "$tmp/a.txt"
  section "$src/$2" "$3" "${4:-}" > "$tmp/b.txt"
  if ! cmp -s "$tmp/a.txt" "$tmp/b.txt"; then
    {
      echo "PROTECTED SECTION CHANGES: $1 ($2)"
      diff -u "$tmp/a.txt" "$tmp/b.txt" | sed '1,2d' || true
      echo
    } >> "$tmp/reasons.txt"
  fi
}
protected "Submission & Release Guardrails" AGENTS.md "## Submission & Release Guardrails"
protected "Stages 5 and 6" docs/PROTOCOL.md "## Stage 5" to_end
protected "the template update rule" docs/PROTOCOL.md "## Before Every Stage — Template Update"

# Guidance edited here, outside the first commit and earlier template updates.
roots=$(git rev-list --max-parents=0 HEAD 2>/dev/null || true)
cat "$tmp/changed.txt" "$tmp/removed.txt" | while IFS= read -r f; do
  [ -e "$f" ] || continue
  if [ -n "$(git status --porcelain -- "$f")" ]; then
    echo "LOCAL EDIT, NOT COMMITTED: $f" >> "$tmp/reasons.txt"
    continue
  fi
  git log --format='%H %s' -- "$f" | while read -r sha subject; do
    case " $roots " in *"$sha"*) continue ;; esac
    case "$subject" in "$COMMIT_PREFIX"*) continue ;; esac
    echo "LOCAL EDIT in commit ${sha:0:7} ($subject): $f" >> "$tmp/reasons.txt"
  done
done

echo "Template guidance $label is available (this repository has $local_version)."
echo "Files that would change:"
sed 's/^/  update  /' "$tmp/changed.txt"
sed 's/^/  remove  /' "$tmp/removed.txt"

if [ -s "$tmp/reasons.txt" ] && [ "$approved" -eq 0 ]; then
  echo
  echo "The owner must see this before it is applied. Nothing was written."
  echo
  cat "$tmp/reasons.txt"
  echo "After the owner agrees, run: scripts/update-guidance.sh --owner-approved"
  exit 3
fi

if [ "$check" -eq 1 ]; then
  echo
  echo "Check only: nothing was written."
  exit 0
fi

while IFS= read -r f; do
  mkdir -p "$(dirname "$f")"
  cp "$src/$f" "$f"
done < "$tmp/changed.txt"
while IFS= read -r f; do
  rm -f "$f"
done < "$tmp/removed.txt"

# Commit these paths only; anything else in the working tree stays as it is.
cat "$tmp/changed.txt" "$tmp/removed.txt" > "$tmp/paths.txt"
tr '\n' '\0' < "$tmp/paths.txt" | xargs -0 git add -A --
tr '\n' '\0' < "$tmp/paths.txt" | xargs -0 git commit -q -m "${COMMIT_PREFIX}${label}" --

echo
echo "Updated and committed: ${COMMIT_PREFIX}${label}"
echo "What changed since $local_version:"
awk -v stop="## $local_version " '/^## / && index($0, stop) == 1 { exit } NR > 1 { print }' CHANGELOG.md
