# Agent Instructions (`palomar-agent-template`)

Canonical rules for **any** coding agent harness (Claude Code, Codex, Antigravity, Grok Build, GitHub Copilot, or another). For the full 6-stage runbook and checklists, read `docs/PROTOCOL.md` on demand (do not preload it at session start).

- **Portable role briefs:** Any harness spawning subagents should reuse the plain-Markdown role prompts in `.claude/agents/` (`statement-auditor.md`, `mathlib-scout.md`, `computational-skeptic.md`, `lean-prover.md`).
- **Cross-harness local guard:** Run `./scripts/install-git-hooks.sh` once after cloning so Git enforces `.audit-pin`, Lean module headers, and claim linting regardless of which harness commits.

## Template Updates (Start of Every Stage)

Guidance improves after a repository is created from this template, so check for updates before starting each stage. The owner should never have to ask.

1. Find the template this repository was created from: `gh repo view --json templateRepository -q '.templateRepository | "\(.owner.login)/\(.name)"'`. If that prints nothing (this is the template itself, or a fork), skip this section.
2. Read the template's version: `gh api repos/<template>/contents/.template-version -q .content | base64 -d`. If it is not newer than the local `.template-version`, stop here.
3. Replace these guidance files with the template's `main` versions, adding any new file under these paths and removing any the template removed: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `docs/PROTOCOL.md`, `.claude/agents/*.md`, `.claude/rules/*.md`, `.agents/skills/*/SKILL.md`, `CHANGELOG.md`, `.template-version`. Never touch anything else: no scripts, workflows, settings, hooks, Lean files, metadata, or vendored files.
4. If one of those files was edited in this repository after it was created (beyond earlier template updates), show the owner the difference instead of overwriting it.
5. Commit the update on its own (`Update template guidance to <version>`), read the new `CHANGELOG.md` entries, and tell the owner in one line which rules changed. Then follow the updated guidance; if a new rule applies to work already done, say what has to be redone.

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
8. **No unproved results as hypotheses:** Never state a result the paper proves, in particular one established by computation, as a hypothesis of the main theorem. If part of the paper is out of reach, narrow the claim and say so in `status.scope` and `fidelity.divergences`.
9. **Computational proofs:** When a proof checks a large computation in the kernel:
   - State `Challenge.lean` in Mathlib's own terms (`Matrix`, `Submodule`, `Module.finrank`, `Matrix.rank`, `ZMod`). Fast encodings such as bitmasks appear only in proofs, each with a proved lemma linking it to the Mathlib meaning.
   - Prove every pruning step sound: whatever it discards provably cannot satisfy the claim. Agreeing with the paper's counts is a sanity check, not a proof.
   - Derive in Lean every piece of data the checked statements are about (cases, clause sets, subspaces, representatives), or prove supplied data equal to its definition. Certificates such as search traces may be supplied, because the kernel checks them.
   - Prove each certificate checker sound, and commit a tamper test as a theorem: the checker rejects a certificate with one changed bit. A theorem stays true on every run, unlike a note that a test once passed.
   - Commit the generators to `tools/` with the exact command that regenerates every data file, and pin their inputs.

## Swarm Coordination Protocol

Right-size parallelism to the theorem:
- **Tier 1 (1–3 lemmas):** Single Orchestrator + independent `Statement Auditor`.
- **Tier 2 (4–10+ lemmas):** Orchestrator + `Mathlib Scout` + `Computational Skeptic` + 2–3 parallel `Lean Prover` workers.

Each extra agent multiplies usage, so fan out parallel provers only at Tier 2.

**Model tiers (any harness).** Choose models by what checks the work. Lean's kernel checks every proof, so a weaker model on proofs costs time, never correctness; nothing but the Statement Audit checks a statement.
- **Strongest** (the harness's most capable model): the Orchestrator, which writes the Gate 1 plan, runs the feasibility test and authors `Challenge.lean`, `<Name>/Defs.lean` and `formalization.yaml`; the Statement Auditor; and Lean Provers on hard lemmas.
- **Standard** (the harness's default model): Lean Provers on routine lemmas, the Mathlib Scout and the Computational Skeptic.
- Record each lemma's tier on `.swarm/BOARD.md`. A lemma that reaches `DEAD END` is retried once on the strongest model before its approach changes.
- Each role brief in `.claude/agents/` states its tier. Claude Code reads the brief's `model:` line; in other harnesses, pick the model by tier when starting the role.

Five mandatory rules:
1. **Gate 1 — Prior-work and computation check:** Before writing Lean, check GitHub, the paper's own repo, `formal-conjectures`, and Palomar's `recent.json` so we do not duplicate an existing formalization. Flag any proof step that rests on computation the kernel may not be able to check, and give the owner one recommendation with a fallback (`docs/PROTOCOL.md`, Stage 1).
2. **Cross-family Statement Audit:** Prefer cross-model auditing using two **different model families** (e.g. Claude ↔ Gemini ↔ OpenAI ↔ Grok). The auditor is **read-only** and returns its report; the Orchestrator records it in `formalization.yaml`. When the owner has to run the auditor in another agent, hand them a ready-to-paste prompt and say how to bring the reply back (`docs/PROTOCOL.md`, Stage 2).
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
