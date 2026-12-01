# Agent Instructions (`palomar-agent-template`)

Canonical rules for **any** coding agent harness (Claude Code, Codex, Antigravity, Grok Build, GitHub Copilot, or another). For the full 6-stage runbook and checklists, read `docs/PROTOCOL.md` on demand (do not preload it at session start).

- **Portable role briefs:** Any harness spawning subagents should reuse the plain-Markdown role prompts in `.claude/agents/` (`statement-auditor.md`, `mathlib-scout.md`, `computational-skeptic.md`, `lean-prover.md`).
- **Cross-harness local guard:** Run `./scripts/install-git-hooks.sh` once after cloning so Git enforces `.audit-pin`, Lean module headers, and claim linting regardless of which harness commits.

## Template Updates

Before starting each stage, run `./scripts/update-guidance.sh`, then the model check (`docs/PROTOCOL.md`, Before Every Stage). The script refreshes these guidance files from the latest tagged version of the template this repository was created from, and stops for the owner when an update touches the submission and release rules. The owner never has to ask for either.

## Owner Decisions

When a decision is the owner's, ask one question at a time, after the report and not inside it. Use your harness's question tool if it has one, with the recommended option first. Otherwise end with the question on its own line, followed by lettered choices, recommended first, so the owner can answer with a letter. This is about how to ask, not how often: never turn a status report into a question, and never ask what the protocol lets you decide.

## Authoritative Upstream Policy (Never Paraphrase)

Binding Palomar requirements live upstream — always defer to them and to the vendored scripts rather than memory:
- Submission policy: `https://github.com/PalomarRegistry/PalomarPolicy/blob/main/CONTRIBUTING.md`
- Agent intake spec: `https://submit.palomar-registry.org/llms.txt`
- Metadata schema (`formalization.yaml` v0.4): `https://github.com/mathlib-initiative/formalization.yaml`
- Vendored checks (keep unchanged): `scripts/check-lean-sources.py`, `scripts/validate-formalization.rb`, `scripts/verify-comparator.sh`.

## Hard Repository Invariants

1. **Module system & zero stray `.lean` files:** Every committed `.lean` file must start with `module` (doc comments go *after* `module`). Never leave scratch `.lean` files inside the repository — `scripts/check-lean-sources.py` walks the working tree including gitignored files. Use `lake env lean --stdin` for `#check`/`exact?`, and `/tmp` for throwaway Python/scratch scripts. Scripts that generate data a proof relies on are not scratch: they belong in `tools/` (see invariant 9).
2. **Challenge/Solution parity (`<Name>/Defs.lean`):** Put EVERY custom definition restated in `Challenge.lean` into the single module `<Name>/Defs.lean`, in the **exact same declaration order** as `Challenge.lean`. Put proofs only in `Basic.lean` and `Lemmas/*.lean`. Verify parity locally with `./scripts/check-statements.sh`.
3. **Audit pin on `Challenge.lean` + `comparator.json`:** After Statement Audit passes, pin both files with `python3 scripts/check-audit-pin.py --record --auditor "..."`. Never edit `Challenge.lean` or `comparator.json` without re-auditing and updating `.audit-pin`.
4. **Non-vacuity sanity check:** Every formalization must include a theorem in `<Name>/Basic.lean` proving that the main theorem's hypotheses are simultaneously satisfiable.
5. **Toolchain parity:** `lean-toolchain` must match `.lake/packages/mathlib/lean-toolchain` exactly (`./scripts/check-toolchain-sync.sh`).
6. **No unlinked run-specific kernel claims:** Never claim a specific run passed external kernels in `README.md`, `docs/`, or Lean comments unless linked to an explicit GitHub Actions run URL, and never put one-run kernel results in `formalization.yaml`, `.zenodo.json`, or `CITATION.cff` (`python3 scripts/lint-claims.py`).
7. **Authoritative `DONE` gate:** Never treat `lake env lean` exit 0 as proof of completion (it reads stale `.olean`s and allows `sorry`). A module/lemma is `DONE` ONLY when the Orchestrator runs `./scripts/check-lemma.sh <Module> <Decl...>` and it passes (`lake build` + zero `sorry` warnings + `#print axioms` restricted to `propext`, `Classical.choice`, `Quot.sound`).
8. **No unproved results as hypotheses:** Never state a result the paper proves, in particular one established by computation, as a hypothesis of the main theorem. A result the paper cites from other work, and Mathlib lacks, may be an explicit hypothesis only if the owner agreed at Gate 1 and `status.scope` and `fidelity.divergences` advertise the theorem as conditional. If part of the paper is out of reach, narrow the claim and say so there.
9. **Computational proofs:** When the kernel checks a large computation, state `Challenge.lean` with Mathlib's own notions, prove every reduction and checker sound, derive the data in Lean, and commit the generators to `tools/`. Follow the checklist in `docs/PROTOCOL.md` (Stage 3).

## Swarm Coordination Protocol

Right-size parallelism to the theorem:
- **Tier 1 (1–3 lemmas):** Single Orchestrator + independent `Statement Auditor`.
- **Tier 2 (4–10+ lemmas):** Orchestrator + `Mathlib Scout` + `Computational Skeptic` + 2–3 parallel `Lean Prover` workers.

Each extra agent multiplies usage, so fan out parallel provers only at Tier 2.

**Model tiers (any harness).** Lean's kernel checks every proof and an independent audit checks the statement, so a weaker model costs attempts, never correctness. The owner chooses the main session's model, and staying on it is always fine.
- **Helpers you start** take their model from you: the strongest the owner's plan offers for the Statement Auditor (different from the drafter's) and for Lean Provers on hard lemmas; the standard one for routine lemmas, the Mathlib Scout and the Computational Skeptic. Role briefs state their tier; Claude Code also reads their `model:` line.
- Record each lemma's tier on `.swarm/BOARD.md`, and retry a `DEAD END` once on a stronger model, if the plan has one, before changing its approach.
- **The main session:** profile the paper at Gate 1, and recommend a model change only on the triggers in `docs/PROTOCOL.md` (Model Check). Record which model did which stage.

Five mandatory rules:
1. **Gate 1 — Prior-work and foundations check:** Before writing Lean, check GitHub, the paper's own repo, `formal-conjectures`, and Palomar's `recent.json` so we do not duplicate an existing formalization. Then list what the proof rests on (computation, cited results, theory Mathlib lacks), profile the paper, and give the owner one recommendation with a fallback (`docs/PROTOCOL.md`, Stage 1).
2. **Independent Statement Audit:** Nothing checks a statement but this audit. Run it from your own harness with no question to the owner: a fresh-context, **read-only** subagent on a different model from the drafter's, given only the files and the paper's source. A different model family (e.g. Claude ↔ Gemini ↔ OpenAI ↔ Grok) is a further check the owner can opt into. Record which model audited in `formalization.yaml` (`docs/PROTOCOL.md`, Stage 2).
3. **Interface freeze before fan-out:** Freeze `<Name>/Defs.lean` and the `sorry`d skeleton (`Basic.lean`, `Lemmas/*.lean`, `Solution.lean`), confirm `lake build` and `./scripts/check-statements.sh` pass, and only then fan out `Lean Prover` workers.
4. **Skeptic-before-prover:** Test non-trivial intermediate claims — including the paper's own intermediate inequalities — using Python exact arithmetic (`fractions`) in `/tmp` before formalizing them in Lean.
5. **Single checkout + per-lemma ownership + `.swarm/BOARD.md`:**
   - Do **not** use git worktrees for Lean provers (`.lake` is ~8 GB). Give each prover one dedicated file under `<Name>/Lemmas/<lemma>.lean` and forbid edits to `Challenge.lean`, `comparator.json`, `<Name>/Defs.lean`, or other provers' files.
   - Only the Orchestrator writes `.swarm/BOARD.md` (gitignored), tracking `OPEN` / `TAKEN` / `DONE` / `DEAD END` (every `DEAD END` must include the exact Lean goal state and obstruction). Time-box workers by wall-clock or token budget rather than arbitrary round counts.

## Submission & Release Guardrails

- **Preflight first:** Always pass `CI` (`ci.yml`) and manual `palomar-preflight.yml` (both `submission.yml` and `render-challenge.yml`) on the exact target commit SHA before submitting.
- **Browser sign-in is primary:** Submit commit `A` at `https://submit.palomar-registry.org/` via browser sign-in. Never automate browser OAuth. Use `scripts/palomar-monitor.py` (read-only) to poll status; keep `scripts/palomar-submit.sh` strictly as an explicit human-approved fallback.
- **No agent registration or withdrawal:** Never call a Palomar route that registers or withdraws, and never use `.palomar/token` for anything but `GET /api/submission` and `GET /api/review`. Registration is permanent and is done by a person on the status page.
- **Exact SHA release:** Tag commit `A` directly (`./scripts/release.sh <owner/repo> v1.0.0 <commit-A>`) only after verifying the Zenodo webhook is active. Edit Zenodo metadata afterwards to add the Palomar ID, add the all-versions DOI to ORCID manually, and add links to `README.md` in an untagged commit on `main`.
