@AGENTS.md

## Claude Code Notes

- Read `docs/PROTOCOL.md` on demand when starting a new stage (do not preload it into every turn).
- Path-scoped Lean 4 module rules load automatically from `.claude/rules/lean.md` when editing `**/*.lean`.
- Specialized subagents live in `.claude/agents/` (`statement-auditor`, `mathlib-scout`, `computational-skeptic`, `lean-prover`). None of them have the `Agent` tool, so subagents cannot nest.
- `.claude/settings.json` guards `Challenge.lean`, `comparator.json`, and outward-facing publish commands; `lean-prover` additionally restricts `Edit`/`Write` strictly to `<Name>/Lemmas/*.lean` via `.claude/hooks/prover-file-guard.sh` (Orchestrator still verifies `git status` before accepting `DONE`).
