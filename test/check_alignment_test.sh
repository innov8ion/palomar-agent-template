#!/usr/bin/env bash
set -uo pipefail

# Tests for scripts/check-alignment.py, in a throwaway folder. Ruby reads the YAML; Lean is not needed.
# Usage: test/check_alignment_test.sh

root="$(cd "$(dirname "$0")/.." && pwd)"
script="$root/scripts/check-alignment.py"
work=$(mktemp -d "${TMPDIR:-/tmp}/check-alignment-test.XXXXXX")
trap 'rm -rf "$work"' EXIT

failures=0
ok() { echo "ok    $1"; }
bad() { echo "FAIL  $1"; failures=$((failures + 1)); }
expect() { if [ "$2" = "$3" ]; then ok "$1"; else bad "$1 (got '$2', wanted '$3')"; fi; }
shows() { case "$out" in *"$2"*) ok "$1" ;; *) bad "$1 (output lacks '$2')" ;; esac; }
lacks() { case "$out" in *"$2"*) bad "$1 (output has '$2')" ;; *) ok "$1" ;; esac; }

# metadata <extra lines under alignment> <<rows   -> writes $work/formalization.yaml
metadata() {
  {
    printf 'sources:\n  - title: "A paper"\n    id: "arXiv:2601.12345v2"\n    relationship: "%s"\n%s' "${RELATIONSHIP:-formalizes}" "${SOURCE_EXTRA:-}"
    printf 'alignment:\n  namespace: "P"\n%s  statements:\n' "${1:-}"
    cat
  } > "$work/formalization.yaml"
}
row() { # source lean module status note
  printf '    - source: "%s"\n      lean: "%s"\n      module: "%s"\n      status: "%s"\n      note: "%s"\n' "$1" "$2" "$3" "$4" "$5"
}
run() { out=$(cd "$work" && python3 -I "$script" "$@" 2>&1); code=$?; }

printf '{"theorem_names": ["P.main", "P.second"]}\n' > "$work/comparator.json"

# The template's own file: placeholders, nothing to check.
out=$(cd "$root" && python3 -I "$script" 2>&1); code=$?
expect "the template's placeholders: exit 0" "$code" 0
shows "the template's placeholders are recognised" "still holds the template's placeholders"

# A table that follows the convention.
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main" "P.Basic" "proved" ""
  row "arXiv:2601.12345v2, Corollary 2" "P.second" "P.Basic" "partial: the upper bound" "The lower bound is left."
  row "arXiv:2601.12345v2, Remark 3 (sharpness)" "none" "none" "not formalized" "Left out at Gate 1."
} | metadata '  inventory: "all-results"
'
run
expect "a table that follows the convention: exit 0" "$code" 0
shows "it is counted by status" "3 row(s): 1 proved, 1 partial, 1 not formalized."
shows "it has no warnings" "OK: no warnings."
lacks "a proved row needs no note" "has no note"
lacks "a whole list with an open row gets no reminder" "formalized in full"

# No inventory line: a note, not a warning.
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main, P.second" "P.Basic" "Proved" "Both parts."
} | metadata
run
shows "no inventory line is a note" "note: alignment.inventory is not set"
shows "and not a warning" "OK: no warnings."
shows "several declarations in one row are read, whatever the case of the status" "1 row(s): 1 proved."

# A list of declarations, and names given without the namespace.
printf 'sources:\n  - title: "A paper"\n    id: "arXiv:2601.12345v2"\n    relationship: "formalizes"\nalignment:\n  namespace: "P"\n  inventory: "all-results"\n  statements:\n    - source: "arXiv:2601.12345v2, Theorem 1"\n      lean: ["main", "second"]\n      module: "P.Basic"\n      status: "proved"\n      note: ""\n' > "$work/formalization.yaml"
run
shows "a list of declarations without the namespace covers the compared theorems" "OK: no warnings."
shows "a table that says everything is proved is reminded of status.scope" "note: the table says every result of the paper is formalized in full"

# Statuses outside the five words.
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main" "P.Basic" "proven" ""
  row "arXiv:2601.12345v2, Corollary 2" "P.second" "P.Basic" "done" ""
} | metadata
run
expect "an unknown status: still exit 0" "$code" 0
shows "an unknown status is a warning, once for both rows" "rows 1, 2: has a status that does not start with one of: proved, partial, adapted, conditional, not formalized"
shows "the warnings are counted" "WARNINGS: 1 (this check never fails; read each one)"

# A row that contradicts its own status.
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main" "P.Basic" "not formalized" "Later."
  row "arXiv:2601.12345v2, Corollary 2" "none" "none" "conditional" "On a cited theorem."
  row "arXiv:2601.12345v2, Lemma 4" "P.second" "P.Basic" "adapted" ""
} | metadata
run
shows "not formalized with a declaration" 'row 1: is "not formalized" and names a Lean declaration'
shows "not formalized with a module" 'row 1: is "not formalized" and names a module'
shows "another status with no declaration" 'row 2: has a status other than "not formalized" and names no Lean declaration'
shows "a status that needs a note and has none" "row 3: has no note, and its status needs one"

# A row that was "not formalized" and now has a declaration, with its module left as "none".
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main, P.second" "none" "proved" ""
} | metadata
run
shows "a declaration with no module" 'row 1: has a status other than "not formalized" and no module'

# A placeholder left in one row: it is said, and the other rows are still checked.
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main" "P.Basic" "done" ""
  row "arXiv:2601.12345v2, Corollary 2" "P.second" "P.Basic" "proved" "TEMPLATE: explain the correspondence and any qualifications"
} | metadata
run
lacks "one placeholder does not skip the check" "nothing to check yet"
shows "the placeholder is said" "row 2: still has the template's placeholder in note"
shows "and the other rows are checked" "row 1: has a status that does not start with one of"

# A compared theorem with no row; a declaration that is not compared.
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main" "P.Basic" "proved" ""
  row "arXiv:2601.12345v2, Lemma 5" "P.helper" "P.Lemmas.Helper" "proved" ""
} | metadata
run
shows "a compared theorem with no row" "compared theorem P.second has no row"
shows "a declaration that is not compared is a note" "note: in the table and not among the compared theorems: P.helper."

# Several such declarations share one note.
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main, P.second" "P.Basic" "proved" ""
  row "arXiv:2601.12345v2, Lemma 5" "P.helper, P.other" "P.Lemmas.Helper" "proved" ""
} | metadata
run
shows "several declarations that are not compared share one note" "not among the compared theorems: P.helper, P.other."
expect "and it is one line" "$(printf '%s\n' "$out" | grep -c 'not among the compared theorems')" 1

# The source names the paper.
{
  row "Theorem 1" "P.main" "P.Basic" "proved" ""
  row "Smith and Jones 2009, Theorem 4 (cited in the paper)" "P.second" "P.Basic" "proved" ""
} | metadata
run
shows "a bare label" "row 1: does not name the paper before the label"
lacks "another work named with its year is accepted" "rows 1, 2"
{
  row "arxiv:2401.00001, Theorem 3 (cited in the paper)" "P.main" "P.Basic" "proved" ""
  row "This formalization: the hypotheses can hold together" "P.second" "P.Basic" "proved" ""
} | metadata
run
shows "a lower-case identifier and a theorem of this formalization are accepted" "OK: no warnings."

# The paper's arXiv number is found in a source's location when its id is a DOI.
printf 'sources:\n  - title: "A paper"\n    id: "doi:10.1000/j.2026.001"\n    location: "https://arxiv.org/abs/2601.12345v2"\n    relationship: "formalizes"\nalignment:\n  namespace: "P"\n  statements:\n    - source: "Theorem 1"\n      lean: "P.main, P.second"\n      module: "P.Basic"\n      status: "proved"\n      note: ""\n' > "$work/formalization.yaml"
run
shows "a bare label is still caught when the id is a DOI" "row 1: does not name the paper before the label"

# The same source twice.
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main" "P.Basic" "proved" ""
  row "arXiv:2601.12345v2, Theorem 1" "P.second" "P.Basic" "proved" ""
} | metadata
run
shows "the same source twice" "row 2: repeats the source of an earlier row"

# What the table says about itself.
{ row "arXiv:2601.12345v2, Theorem 1" "P.main, P.second" "P.Basic" "proved" ""; } | metadata '  inventory: "complete"
'
run
shows "an inventory value no reader knows" 'alignment.inventory is "complete"'
{ row "A new theorem" "P.main, P.second" "P.Basic" "proved" ""; } | RELATIONSHIP=other SOURCE_EXTRA='    type: "original-proof"
' metadata '  inventory: "all-results"
'
run
shows "an inventory for an original proof" "alignment.inventory is set for an original proof"
{ row "A new theorem" "P.main, P.second" "P.Basic" "proved" ""; } | RELATIONSHIP=other SOURCE_EXTRA='    type: "original-proof"
' metadata
run
lacks "an original proof is not asked for an inventory" "alignment.inventory is not set"
shows "and has no warnings" "OK: no warnings."
{
  row "arXiv:2601.12345v2, Theorem 1" "P.main" "P.Basic" "proved" ""
  row "arXiv:2601.12345v2, Corollary 2" "P.second" "P.Basic" "adapted" "For finite graphs only."
} | metadata '  inventory: "all-results"
'
run
lacks "a whole list with an adapted row is not called formalized in full" "formalized in full"
{ row "arXiv:2601.12345v2, Theorem 1" "P.main, P.second" "P.Basic" "proved" ""; } | RELATIONSHIP=background metadata '  inventory: "all-results"
'
run
shows "an inventory with no source to list" "no source has the relationship formalizes, adapts or independently-proves"

# No table at all.
printf 'sources:\n  - title: "A paper"\n    relationship: "formalizes"\nalignment:\n  namespace: "P"\n' > "$work/formalization.yaml"
run
expect "no table: exit 0" "$code" 0
shows "no table is said" "there is no results table"

# No comparator file: said, and nothing else changes.
{ row "arXiv:2601.12345v2, Theorem 1" "P.main" "P.Basic" "proved" ""; } | metadata
run --comparator missing.json
expect "no comparator file: exit 0" "$code" 0
shows "no comparator file is a note" "note: missing.json could not be read"

# It could not run: the one case that is not exit 0.
run --metadata missing.yaml
expect "no metadata file: exit 1" "$code" 1
printf 'alignment: [unclosed\n' > "$work/formalization.yaml"
run
expect "a file that is not YAML: exit 1" "$code" 1

echo
if [ "$failures" -eq 0 ]; then echo "all passed"; else echo "$failures failed"; exit 1; fi
