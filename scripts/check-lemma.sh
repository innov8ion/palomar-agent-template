#!/usr/bin/env bash
set -euo pipefail

# Authoritative Orchestrator DONE gate for a Lean module and target declaration(s).
# Never rely on `lake env lean` alone (it reads stale .oleans and exits 0 on `sorry`).
#
# Usage:
#   scripts/check-lemma.sh <Module> [DeclName ...]
# If <Module> is `Solution` and no DeclName is given, reads theorem_names from comparator.json.

usage() {
  echo "Usage: $0 <Module> [DeclName ...]" >&2
  exit 2
}

[ $# -ge 1 ] || usage
module="$1"
shift

root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

decls=("$@")
if [ ${#decls[@]} -eq 0 ] && [ "$module" = "Solution" ] && [ -f "comparator.json" ]; then
  while IFS= read -r line; do
    [ -n "$line" ] && decls+=("$line")
  done < <(python3 -c 'import json; d = json.load(open("comparator.json")); print("\n".join(d.get("theorem_names", [])))')
fi

build_log=$(mktemp "${TMPDIR:-/tmp}/check-lemma-build.XXXXXX")
trap 'rm -f "$build_log"' EXIT

echo "==> lake build $module"
if ! lake build "$module" 2>&1 | tee "$build_log"; then
  echo "FAIL: lake build $module failed" >&2
  exit 1
fi

if grep -Eq "declaration uses 'sorry'|uses \`sorry\`" "$build_log"; then
  echo "FAIL: $module (or a rebuilt dependency) emitted a sorry warning" >&2
  exit 1
fi

if [ ${#decls[@]} -eq 0 ]; then
  echo "PASS: lake build $module succeeded with no sorry warnings (no declarations specified for axiom check)"
  exit 0
fi

lean_snippet="import ${module}"$'\n'
for decl in "${decls[@]}"; do
  lean_snippet+="#print axioms ${decl}"$'\n'
done

echo "==> Checking axioms for: ${decls[*]}"
axiom_out=$(printf '%s' "$lean_snippet" | lake env lean --stdin 2>&1) || {
  echo "$axiom_out" >&2
  echo "FAIL: axiom inspection failed" >&2
  exit 1
}
echo "$axiom_out"

python3 - "$axiom_out" "${decls[@]}" <<'PY'
import re
import sys

output = sys.argv[1]
decls = sys.argv[2:]
allowed = {"propext", "Classical.choice", "Quot.sound"}

failed = False
for decl in decls:
    pattern_no = re.compile(rf"'{re.escape(decl)}' does not depend on any axioms")
    pattern_yes = re.compile(rf"'{re.escape(decl)}' depends on axioms:\s*\[([^\]]*)\]")
    if pattern_no.search(output):
        continue
    m = pattern_yes.search(output)
    if not m:
        print(f"FAIL: could not parse axioms for '{decl}'", file=sys.stderr)
        failed = True
        continue
    used = {a.strip() for a in m.group(1).split(",") if a.strip()}
    bad = sorted(used - allowed)
    if bad:
        print(f"FAIL: '{decl}' uses disallowed axioms: {', '.join(bad)}", file=sys.stderr)
        failed = True

if failed:
    raise SystemExit(1)
PY

echo "PASS: $module built cleanly; all checked declarations use only permitted standard axioms."
