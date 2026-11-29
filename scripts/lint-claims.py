#!/usr/bin/env python3
"""Reject run-specific kernel claims in public docs/metadata unless linked to a run URL.

Run-specific claims such as 'all three kernels accepted', 'con-ron completed', or
'accepts the solution with Lean's kernel, NanoDa and con-ron' have caused Palomar
withdrawals when later CI/registry runs differed (e.g. con-ron timeout).
Use run-independent wording (e.g. 'checked against Lean and external kernels',
'con-ron may decline') or link the exact GitHub Actions run URL on the same line.
"""
import pathlib
import re
import sys

TARGETS = [
    "README.md",
    "formalization.yaml",
    ".zenodo.json",
    "CITATION.cff",
    "Challenge.lean",
    "Solution.lean",
]

VERB = r"\b(accept|pass|complet|verif|succe)\w*"

FORBIDDEN_PATTERNS = [
    # con-ron + success verb (either order, same sentence/line)
    re.compile(rf"\bcon-ron[^.\n]*{VERB}", re.IGNORECASE),
    re.compile(rf"{VERB}[^.\n]*\bcon-ron\b", re.IGNORECASE),
    # nanoda + success verb (either order)
    re.compile(rf"\bnanoda[^.\n]*{VERB}", re.IGNORECASE),
    re.compile(rf"{VERB}[^.\n]*\bnanoda\b", re.IGNORECASE),
    # "all three/3 kernels" + success verb (either order)
    re.compile(rf"\b(all\s+)?(three|3)\s+kernels[^.\n]*{VERB}", re.IGNORECASE),
    re.compile(rf"{VERB}[^.\n]*\b(all\s+)?(three|3)\s+kernels\b", re.IGNORECASE),
]

RUN_URL_RE = re.compile(r"https://github\.com/[^/\s]+/[^/\s]+/actions/runs/\d+")


def main() -> int:
    root = pathlib.Path(__file__).resolve().parents[1]
    failed = False
    for rel in TARGETS:
        path = root / rel
        if not path.is_file():
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if RUN_URL_RE.search(line):
                continue
            for pat in FORBIDDEN_PATTERNS:
                if pat.search(line):
                    print(
                        f"FAIL: {rel}:{lineno}: run-specific kernel claim without an explicit GitHub Actions run URL:\n"
                        f"  {line.strip()}",
                        file=sys.stderr,
                    )
                    failed = True
                    break
    if not failed:
        print("PASS: no unlinked run-specific kernel claims found.")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
