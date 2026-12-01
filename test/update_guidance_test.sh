#!/usr/bin/env bash
set -uo pipefail

# Tests for scripts/update-guidance.sh, run against throwaway repositories with no network.
# Usage: test/update_guidance_test.sh

script="$(cd "$(dirname "$0")/.." && pwd)/scripts/update-guidance.sh"
work=$(mktemp -d "${TMPDIR:-/tmp}/update-guidance-test.XXXXXX")
trap 'rm -rf "$work"' EXIT
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.invalid
export GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.invalid

failures=0
ok() { echo "ok    $1"; }
bad() { echo "FAIL  $1"; failures=$((failures + 1)); }
expect() { # description, actual, wanted
  if [ "$2" = "$3" ]; then ok "$1"; else bad "$1 (got '$2', wanted '$3')"; fi
}

# A guidance tree at a version; $3 is a line placed inside the guardrails section.
tree() { # dir version guardrail-line
  mkdir -p "$1/docs" "$1/.claude/agents" "$1/.claude/rules" "$1/.agents/skills/x" "$1/scripts"
  printf '%s\n' "$2" > "$1/.template-version"
  printf '# Agent Instructions\n\n## Hard Repository Invariants\n\nrules for %s\n\n## Submission & Release Guardrails\n\n%s\n' "$2" "$3" > "$1/AGENTS.md"
  printf '# Protocol\n\n## Before Every Stage — Template Update\n\nrun the script\n\n## Stage 1\n\nstage one for %s\n\n## Stage 5\n\nsubmit by hand\n' "$2" > "$1/docs/PROTOCOL.md"
  printf '# Changelog\n\n## %s — today\n\n- change for %s\n\n## 0.1.0 — before\n\n- first\n' "$2" "$2" > "$1/CHANGELOG.md"
  printf 'auditor %s\n' "$2" > "$1/.claude/agents/statement-auditor.md"
  printf 'skill %s\n' "$2" > "$1/.agents/skills/x/SKILL.md"
  printf 'echo %s\n' "$2" > "$1/scripts/tool.sh"
}

# A repository created from the 0.1.0 tree, with unrelated work in progress.
repo() { # dir
  tree "$1" 0.1.0 "never register"
  printf 'old rule\n' > "$1/.claude/rules/old.md"
  (cd "$1" && git init -q && git add -A && git commit -q -m "Initial commit" \
    && printf 'work in progress\n' > notes.txt)
}

run() { # dir, args...  -> sets $out and $code
  local dir="$1"; shift
  out=$(cd "$dir" && "$script" "$@" 2>&1); code=$?
}

# 1. Same version: nothing to do.
tree "$work/t1" 0.1.0 "never register"; repo "$work/r1"
run "$work/r1" --source-dir "$work/t1"
expect "same version exits 0" "$code" 0
expect "same version commits nothing" "$(cd "$work/r1" && git rev-list --count HEAD)" 1

# 2. A newer version is applied, committed on its own, and touches only guidance files.
tree "$work/t2" 0.2.0 "never register"; printf 'new role\n' > "$work/t2/.claude/agents/new-role.md"
repo "$work/r2"
run "$work/r2" --source-dir "$work/t2"
expect "newer version exits 0" "$code" 0
expect "version file updated" "$(cat "$work/r2/.template-version")" 0.2.0
expect "commit subject" "$(cd "$work/r2" && git log -1 --format=%s)" "Update template guidance to v0.2.0"
expect "new guidance file added" "$(cat "$work/r2/.claude/agents/new-role.md" 2>/dev/null)" "new role"
expect "guidance file the template dropped is removed" "$([ -e "$work/r2/.claude/rules/old.md" ] && echo present || echo gone)" gone
expect "a script is never copied" "$(cat "$work/r2/scripts/tool.sh")" "echo 0.1.0"
expect "unrelated work is left uncommitted" "$(cd "$work/r2" && git status --porcelain)" "?? notes.txt"
expect "only guidance paths in the commit" "$(cd "$work/r2" && git show --name-only --format= HEAD | grep -vcE '^(AGENTS\.md|CHANGELOG\.md|\.template-version|docs/PROTOCOL\.md|\.claude/|\.agents/)')" 0
run "$work/r2" --source-dir "$work/t2"
expect "second run is up to date" "$(cd "$work/r2" && git rev-list --count HEAD)" 2

# 3. --check writes nothing.
repo "$work/r3"
run "$work/r3" --check --source-dir "$work/t2"
expect "--check exits 0" "$code" 0
expect "--check leaves the version" "$(cat "$work/r3/.template-version")" 0.1.0

# 4. A change to the guardrails stops for the owner; approval applies it.
tree "$work/t4" 0.2.0 "agents may register"; repo "$work/r4"
run "$work/r4" --source-dir "$work/t4"
expect "guardrail change exits 3" "$code" 3
expect "guardrail change writes nothing" "$(cat "$work/r4/.template-version")" 0.1.0
case "$out" in *"agents may register"*) ok "guardrail difference is shown" ;; *) bad "guardrail difference is shown" ;; esac
run "$work/r4" --owner-approved --source-dir "$work/t4"
expect "owner-approved exits 0" "$code" 0
expect "owner-approved applies it" "$(cat "$work/r4/.template-version")" 0.2.0

# 5. Guidance edited and committed here stops for the owner.
repo "$work/r5"
(cd "$work/r5" && printf 'my own rule\n' >> AGENTS.md && git commit -q -m "Local rule" -- AGENTS.md)
run "$work/r5" --source-dir "$work/t2"
expect "committed local edit exits 3" "$code" 3
expect "committed local edit is kept" "$(tail -1 "$work/r5/AGENTS.md")" "my own rule"

# 6. Guidance edited here and not committed stops for the owner.
repo "$work/r6"
(cd "$work/r6" && printf 'draft rule\n' >> docs/PROTOCOL.md)
run "$work/r6" --source-dir "$work/t2"
expect "uncommitted local edit exits 3" "$code" 3
expect "uncommitted local edit is kept" "$(tail -1 "$work/r6/docs/PROTOCOL.md")" "draft rule"

# 7. An earlier template update is not a local edit.
tree "$work/t7" 0.3.0 "never register"; printf 'new role\n' > "$work/t7/.claude/agents/new-role.md"
run "$work/r2" --source-dir "$work/t7"
expect "update on top of an update exits 0" "$code" 0
expect "update on top of an update applies" "$(cat "$work/r2/.template-version")" 0.3.0

# 8. An older template is never applied.
run "$work/r2" --source-dir "$work/t1"
expect "older template exits 0" "$code" 0
expect "older template is ignored" "$(cat "$work/r2/.template-version")" 0.3.0

echo
if [ "$failures" -eq 0 ]; then echo "all passed"; else echo "$failures failed"; exit 1; fi
