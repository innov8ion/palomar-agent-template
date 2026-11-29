#!/usr/bin/env python3
"""PreToolUse guard for `lean-prover` subagents.

Blocks Edit/Write to protected files and restricts prover writes strictly to
`<Name>/Lemmas/*.lean`. Exits 2 (Claude Code blocking code) on violation.
Note: covers Edit and Write tools only; the Orchestrator must still check
`git status` before accepting DONE.
"""
import json
import pathlib
import sys


def main() -> int:
    raw = sys.stdin.read()
    if not raw.strip():
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print("Blocked: prover-file-guard received malformed hook JSON.", file=sys.stderr)
        return 2

    tool_input = payload.get("tool_input") or {}
    file_path = tool_input.get("file_path") or tool_input.get("path") or ""
    if not file_path:
        return 0

    resolved = pathlib.Path(file_path).resolve()
    name = resolved.name

    forbidden_names = {"Challenge.lean", "comparator.json", "formalization.yaml", "Defs.lean"}
    if name in forbidden_names:
        print(
            f"Blocked: lean-prover cannot modify protected file '{name}'. Escalate to Orchestrator.",
            file=sys.stderr,
        )
        return 2

    if resolved.parent.name != "Lemmas" or resolved.suffix != ".lean":
        print(
            f"Blocked: lean-prover may only write <Name>/Lemmas/*.lean, not '{resolved}'.",
            file=sys.stderr,
        )
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
