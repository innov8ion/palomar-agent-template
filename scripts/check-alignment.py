#!/usr/bin/env python3
"""Read the results table in formalization.yaml and say where it departs from the convention.

The table is `alignment.statements`: one row for each result of the paper, with the place in
the paper (`source`), the Lean declaration (`lean`), its module, a `status` and a `note`
(docs/PROTOCOL.md, Stage 2, step 3). This script warns and never fails: the upstream schema
leaves `alignment` free-form, and a repository whose table was written before the convention
is not at fault. It exits 0 whenever it could read the files, with or without warnings, and
1 only when it could not run.

It checks the form of each row, that every compared theorem of comparator.json has a row,
and what the table says about itself (`alignment.inventory`). It does not read the paper:
whether a result of the paper is missing from the table is for the Statement Audit.

Usage: python3 scripts/check-alignment.py [--metadata formalization.yaml] [--comparator comparator.json]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

STATUS_WORDS = ("proved", "partial", "adapted", "conditional", "not formalized")
INVENTORY = "all-results"
ROW_KEYS = ("source", "lean", "module", "status", "note")
# A relationship that makes a source one whose results the table lists.
SOURCE_BASED = {"formalizes", "adapts", "independently-proves"}
ARXIV_RE = re.compile(r"(\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?")
# Something in a row's `source` that names a work: an identifier, or a year beside an author. A
# theorem that is in no paper says "this formalization".
PAPER_RE = re.compile(r"arXiv:|doi:|10\.\d{4,}/|\b(?:19|20)\d{2}\b|\bthis formalization\b", re.IGNORECASE)


def load_yaml(path: pathlib.Path):
    """The file as plain data, read by Ruby's standard YAML, as the other scripts here do."""
    out = subprocess.check_output(
        [
            "ruby",
            "-rdate",
            "-ryaml",
            "-rjson",
            "-e",
            "puts JSON.generate(YAML.safe_load(File.read(ARGV[0]), permitted_classes: [Date], aliases: false))",
            str(path),
        ],
        text=True,
    )
    return json.loads(out)


def text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def status_word(status: str) -> str | None:
    """The word of the convention that `status` starts with, or None."""
    low = status.lower()
    for word in STATUS_WORDS:
        if low == word or (low.startswith(word) and not low[len(word)].isalnum()):
            return word
    return None


def lean_names(value) -> list[str]:
    """The declarations a row names. One string may hold several; "none" names nothing."""
    parts = value if isinstance(value, list) else re.split(r"[\s,;]+", value if isinstance(value, str) else "")
    names = [part.strip() for part in parts if isinstance(part, str) and part.strip()]
    return [name for name in names if name.lower() not in ("none", "n/a")]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--metadata", default="formalization.yaml")
    parser.add_argument("--comparator", default="comparator.json")
    args = parser.parse_args()

    metadata_path = pathlib.Path(args.metadata)
    try:
        document = load_yaml(metadata_path)
    except FileNotFoundError:
        print("error: ruby is needed to read YAML and was not found", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError:
        print(f"error: could not read {metadata_path}", file=sys.stderr)
        return 1
    if not isinstance(document, dict):
        print(f"error: {metadata_path} is not a mapping", file=sys.stderr)
        return 1

    warnings: list[str] = []
    notes: list[str] = []
    warn = warnings.append

    alignment = document.get("alignment")
    rows = alignment.get("statements") if isinstance(alignment, dict) else None
    if not isinstance(rows, list) or not rows:
        print("check-alignment: formalization.yaml has no rows under alignment.statements.")
        print("WARNINGS: 1 (this check never fails; read each one)")
        print("  - there is no results table: nothing says, result by result, what is formalized")
        return 0
    if all(isinstance(row, dict) and text(row.get("source")).startswith("TEMPLATE") for row in rows):
        print("check-alignment: the results table still holds the template's placeholders; nothing to check yet.")
        return 0

    sources = [source for source in document.get("sources") or [] if isinstance(source, dict)]
    original = any(text(source.get("type")) == "original-proof" for source in sources)
    listed = [source for source in sources if text(source.get("relationship")) in SOURCE_BASED]
    arxiv_ids = {match.group(1) for source in listed for match in [ARXIV_RE.search(f"{text(source.get('id'))} {text(source.get('location'))}")] if match}

    counts = dict.fromkeys(STATUS_WORDS, 0)
    named: set[str] = set()
    seen_sources: dict[str, int] = {}
    # One line for each kind of finding, with the rows it was found in: a table written before the
    # convention has the same gap in every row, and a line for each row would bury the rest.
    found: dict[str, list[int]] = {}

    def flag(kind: str, number: int) -> None:
        found.setdefault(kind, []).append(number)

    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            flag("is not a mapping with source, lean, module, status and note", number)
            continue
        source = text(row.get("source"))
        lean = row.get("lean")
        status = text(row.get("status"))
        word = status_word(status) if status else None
        names = lean_names(lean)
        named.update(names)
        for key in ROW_KEYS:
            if text(row.get(key)).startswith("TEMPLATE"):
                flag(f"still has the template's placeholder in {key}", number)
        for key in ("source", "lean", "module", "status"):
            if not (text(row.get(key)) or (key == "lean" and isinstance(lean, list) and lean)):
                flag(f"has no {key}", number)
        # A note is the reason or the qualification: a row that is simply proved may go without one.
        if not text(row.get("note")) and word not in (None, "proved"):
            flag("has no note, and its status needs one: what is left out, what differs, or why", number)
        if source:
            if source in seen_sources:
                flag("repeats the source of an earlier row; one row for each result, with every declaration that states it in that row's lean, and a second row only where the parts differ in status, each naming its part in source", number)
            seen_sources.setdefault(source, number)
            if arxiv_ids and not any(arxiv_id in source for arxiv_id in arxiv_ids) and not PAPER_RE.search(source):
                flag("does not name the paper before the label; a bare \"Theorem 1\" could be another paper's", number)
        if status and word is None:
            flag(f"has a status that does not start with one of: {', '.join(STATUS_WORDS)}", number)
        if word:
            counts[word] += 1
        if word == "not formalized":
            if names:
                flag("is \"not formalized\" and names a Lean declaration; write lean: \"none\", or give the row another status", number)
            if text(row.get("module")).lower() not in ("none", ""):
                flag("is \"not formalized\" and names a module; write module: \"none\"", number)
        elif word:
            if not names:
                flag("has a status other than \"not formalized\" and names no Lean declaration", number)
            if text(row.get("module")).lower() in ("none", "n/a"):
                flag("has a status other than \"not formalized\" and no module; name the module that holds the declaration", number)

    for kind, numbers in found.items():
        shown = ", ".join(str(number) for number in numbers[:12]) + (f" and {len(numbers) - 12} more" if len(numbers) > 12 else "")
        warn(f"{'row' if len(numbers) == 1 else 'rows'} {shown}: {kind}")

    # Every compared theorem is some row's declaration.
    comparator_path = pathlib.Path(args.comparator)
    compared: list[str] = []
    try:
        comparator = json.loads(comparator_path.read_text(encoding="utf-8"))
        compared = [name for name in comparator.get("theorem_names") or [] if isinstance(name, str)]
    except (OSError, ValueError, AttributeError):
        notes.append(f"{comparator_path} could not be read, so the table was not compared with it")
    namespace = text(alignment.get("namespace"))
    qualified = named | {f"{namespace}.{name}" for name in named if namespace}
    for name in compared:
        if name not in qualified:
            warn(f"compared theorem {name} has no row: every theorem of {comparator_path.name} is a result the table should list")
    if compared:
        extra = sorted(name for name in named if name not in compared and f"{namespace}.{name}" not in compared)
        if extra:
            shown = ", ".join(extra[:8]) + (f" and {len(extra) - 8} more" if len(extra) > 8 else "")
            notes.append(
                f"in the table and not among the compared theorems: {shown}. "
                "If that is meant, each row's note should say so"
            )

    # What the table says about itself.
    inventory = alignment.get("inventory")
    if inventory is None:
        # An original proof has no paper whose results could be listed, and is not asked for the line.
        if not original:
            notes.append(
                "alignment.inventory is not set, so a reader takes the table as a list of what was formalized, "
                f"not of the paper's results. Set it to \"{INVENTORY}\" only once every result of the paper has a row"
            )
    elif inventory != INVENTORY:
        warn(f"alignment.inventory is {json.dumps(inventory)}; the one value a reader knows is \"{INVENTORY}\"")
    else:
        if original:
            warn("alignment.inventory is set for an original proof, which has no paper whose results could be listed; remove it")
        elif not listed:
            warn("alignment.inventory is set, and no source has the relationship formalizes, adapts or independently-proves")
        if counts["proved"] == len(rows):
            notes.append(
                "the table says every result of the paper is formalized in full. "
                "Check that status.scope says the same, and that the Statement Audit read the paper for results with no row"
            )

    summary = ", ".join(f"{counts[word]} {word}" for word in STATUS_WORDS if counts[word])
    print(f"check-alignment: {len(rows)} row(s){': ' + summary if summary else ''}.")
    if warnings:
        print(f"WARNINGS: {len(warnings)} (this check never fails; read each one)")
        for line in warnings:
            print(f"  - {line}")
    else:
        print("OK: no warnings.")
    for line in notes:
        print(f"note: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
