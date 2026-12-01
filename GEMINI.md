@AGENTS.md

## Gemini CLI / Antigravity Notes

- When starting a new stage, run the template-update check at the top of `docs/PROTOCOL.md`, then read the stage you need on demand (do not preload it into every turn).
- The cross-harness workflow skill lives at `.agents/skills/arxiv-to-palomar/SKILL.md`.
- When spawning subagents, reuse the portable role briefs in `.claude/agents/` (`statement-auditor.md`, `mathlib-scout.md`, `computational-skeptic.md`, `lean-prover.md`).
- Run `./scripts/install-git-hooks.sh` once after cloning to enforce `Challenge.lean` audit-pin and Lean source checks across all harnesses.
