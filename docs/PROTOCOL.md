# 6-Stage Formalization & Publishing Protocol

Detailed operational runbook for `palomar-agent-template`. Agents should read only the stage they are currently executing, after the template-update check below.

---

## Before Every Stage — Template Update

Guidance improves after a repository is created from this template. Check before starting each stage; the owner should never have to ask.

Run `./scripts/update-guidance.sh`. It finds the template this repository was created from, takes its latest `vX.Y.Z` tag (never the tip of `main`), and replaces only the guidance files: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `docs/PROTOCOL.md`, `.claude/agents/*.md`, `.claude/rules/*.md`, `.agents/rules/*.md`, `.agents/skills/*/SKILL.md`, `CHANGELOG.md`, `.template-version`. It never touches scripts, workflows, settings, hooks, Lean files, metadata, or vendored files.

- **Exit 0:** up to date, or updated and committed on its own. Tell the owner in one line which rules changed, from the changelog entries it prints. If a new rule applies to work already done, say what has to be redone.
- **Exit 3:** nothing was written. The update changes something the owner must see first: how updates are run (`Template Updates` in `AGENTS.md`, or this section), the `Hard Repository Invariants`, `Submission & Release Guardrails` and anything after them in `AGENTS.md`, Stage 5 or 6 below, or the statement auditor's instructions; or it would overwrite, or bring back, guidance edited or deleted in this repository. Show the owner the difference it printed. Only after their yes, run the exact command it printed, which names the version they saw (`--owner-approved --tag <tag>`).
- **Exit 1:** it could not run or could not finish: no network, a sandbox blocking it, `gh` not signed in, or a commit refused by a Git hook, in which case the update is undone and nothing is left half-applied. Read the message. This is never "up to date": fix the cause, or tell the owner the update check could not run. In a sandboxed harness, allow this one command the network access it needs.

A guidance file that exists only in this repository is never deleted or overwritten. These stops keep a rule from changing without the owner's knowledge; they are not a defence against a hostile template, since any guidance file can steer an agent. That defence is the template protecting its version tags.

If the script is missing (the repository predates it), do the same by hand, in a `bash` script file in `/tmp` rather than at an interactive prompt, where a list of paths may not split: find the template with `gh repo view --json templateRepository`, take its latest `vX.Y.Z` tag, compare the files listed above at that tag, stop for the owner in the cases under exit 3, then replace those files and commit them alone as `Update template guidance to <tag>`.

---

## Before Every Stage — Model Check

The owner chooses the main session's model, and staying on it is always fine: Lean's kernel checks every proof and an independent audit checks the statement, so a weaker model costs attempts, not correctness. Recommend a change only when it is likely to pay for itself.

1. **Record.** At the start of each stage, note on `.swarm/BOARD.md` the stage, harness, model (as your harness reports them; say so if you cannot tell), setting if known, and date. Before Stage 4's checks, make `automation` in `formalization.yaml` (`methods[].models`, `tool_setup`) agree with that record.
2. **Profile and plan, once, at Gate 1.** From the foundations check, state the paper's profile: the kind of main claim (exhibit an object; rule every object out; an analytic argument), the computation (none, small, or a large search that needs certificates), and the theory Mathlib lacks. Then say in one or two lines where a stronger model would help most, or that the current model is fine throughout. A claim settled by exhibiting an object, with little computation, rarely needs more. Ruling everything out, or building new theory, has design steps that benefit.
3. **Recommend a stronger model only on a trigger,** and only if the main session is not already on the strongest: a design step the plan named is about to start; a lemma has failed twice (with helpers, after its one retry on a stronger helper; without helpers, after two different approaches); or the Statement Audit returned `FAIL` on fidelity. Say before the work, never after: what comes next, that staying is fine, that a stronger model uses more of the owner's plan, and the exact model and setting from the table below if their plan includes it. Ask it as an owner decision (`AGENTS.md`), with staying first: stay, or switch in the harness's model picker and say so. You cannot switch yourself.
4. **Say when they can switch back,** without asking: one line as soon as the design work the stronger model was recommended for is committed and what remains for the main session is assigning lemmas to helpers and checking their results, or running scripted checks. Helpers on hard lemmas keep their stronger model either way.
5. **Each trigger at most once.** After the owner chooses to stay, do not raise that trigger again, and never suggest a model the owner has said their plan lacks.

Helpers you start yourself (provers, scout, skeptic, auditor) are yours to assign, with no question to the owner: choose each one's model by its role brief's tier and the lemma's difficulty.

| Harness | Strongest | Standard | Choosing a helper's model |
|---|---|---|---|
| Claude Code | Fable 5.2 (`claude-fable-5-2`), high effort | Opus 5.5 (`claude-opus-5-5`), high effort | by model, per helper |
| Antigravity | `Gemini 4 Neon (High)` in the model picker | not yet confirmed; use the picker's default | by tier only: `pro`, `flash`, `flash_lite` or `inherit`. `pro` may be the same model as a main session already on the strongest |
| Any other | the harness's most capable model, at its highest reasoning setting | the harness's default model | as the harness allows |

Table last checked 2026-11-30; the Antigravity row was reported from inside that harness. Model names age: when your harness lists newer models, prefer what it reports, and tell the owner the table is out of date. Some harnesses do not tell a fresh session which model it is on; then record "not reported".

---

## Stage 1 — Paper Selection & Prior-Work Check (Human Gate 1)

1. Identify a compelling, self-contained mathematical result from a recent arXiv paper (bounds, convergence, impossibility, structural theorem) whose core mathematical objects exist in Mathlib.
2. **Prior-formalization check (mandatory):**
   - Run `python3 scripts/check-prior-work.py <arXiv-id> [title words...]` to query Palomar's public registry, then run the printed `gh search repos` and `google-deepmind/formal-conjectures` searches, and look at the paper's own repository if it has one.
   - Confirm the result is not already formalized or registered.
3. **Foundations check:** List what the proof rests on besides its own argument, and what each would cost here:
   - **Computation** (a computer search, a SAT or ILP solver, numerical work, a long case analysis): can Lean's kernel check it under this template's rules, meaning proofs and ordinary `decide` (including `decide +kernel`) only, with no `native_decide`, no `bv_decide`, no external solver and no extra axioms? Where that is doubtful, plan a time-boxed feasibility test as the first step of Stage 2.
   - **Results cited from other work:** find each in Mathlib and name the declaration. One that Mathlib lacks must be proved here, at an estimated cost, or, if it is a standard published theorem, proposed to the owner as an explicit hypothesis of a theorem advertised as conditional.
   - **Definitions and theory Mathlib lacks:** estimate what must be built before the statement can be written.
4. **Human Gate 1:** Give the owner one recommendation they can accept with a yes:
   - the exact theorem(s) to formalize, and anything left as a stretch goal;
   - what step 3 found: any feasibility test with its time box, and any cited result proposed as a hypothesis;
   - the paper's profile and the model plan that follows from it (Model Check, item 2);
   - the author identity. When it is already on record (your harness's memory of this owner, or an earlier formalization the owner points to), one line: the name, and whether an ORCID is on file. Otherwise, take the name from `git config user.name`, ask for an ORCID and an affiliation (both optional), and show the exact lines that will go into the three metadata files (their forms are in Stage 2, step 3), because splitting a name into given and family names is a guess the owner should see once;
   - the fallback if the plan fails. A narrower result is a fallback only if it would still meet Palomar's suitability tests on its own (PalomarPolicy `CONTRIBUTING.md`, "Decide whether the result is suitable"; read it, do not rely on memory) and its `formalization.yaml` (`status.scope`, `fidelity.divergences`) says plainly what it does not prove. A supporting lemma presented as the main theorem does not meet them; then the only fallback is to release the claim.

   Never offer a version that states a result the paper itself proves, such as the outcome of its computer search, as a hypothesis of the main theorem. Once the owner confirms, install the local pre-commit guard, initialize the repo, and fetch the Mathlib cache and pinned arXiv source (skip any of these already done):
   ```bash
   ./scripts/install-git-hooks.sh
   ./scripts/init.sh <PascalCaseName>
   lake exe cache get
   python3 scripts/fetch-arxiv.py <YYYY.NNNNNvN>   # always pin version vN!
   ```
   Keep `.arxiv/` strictly gitignored; never commit paper PDFs or LaTeX sources.

---

## Stage 2 — Statement Authoring & Independent Audit

1. **Feasibility test (if agreed at Gate 1):** Run it before writing `Challenge.lean`, within its time box, on a representative slice of the computation. Probe with `lake env lean --stdin` or a file outside the repository, never a scratch `.lean` file inside it.
   - **Measure** time and peak memory for the heaviest slice in Lean's kernel **and** in NanoDa (the toolchain's `leanexport` and `nanoda_bin`, as in `scripts/kernels-local.sh`). An external kernel can be much slower on large `decide` proofs. NanoDa replays the whole export in one process and its memory grows across theorems, so splitting theorems bounds Lean's memory but not NanoDa's: measure its peak on as much of the export as exists, and say what share of the whole proof that is. If the replay needs a temporary module inside the repository, delete it before the next commit.
   - **Estimate** the whole CI job: Lean's kernel twice (once in `lake build`, once inside `lake comparator`) plus the NanoDa replay. Multiply the time by 3 for a hosted runner unless you have a measurement from one. A measurement is better. CI runs only on a push to `main`, on a pull request, or when started by hand on a pushed branch (`gh workflow run ci.yml --ref <branch>`), so pushing a branch alone times nothing; ask the owner before any of these.
   - **Read the limits; do not remember them.** Palomar's are the `limits` in `verification-profile.json`, at the root of `PalomarRegistry/PalomarSubmission`, at the `pipeline_commit` pinned in `.github/workflows/palomar-preflight.yml` (`gh api "repos/PalomarRegistry/PalomarSubmission/contents/verification-profile.json?ref=<pipeline_commit>" -q .content | base64 -d`): `execution_budget_seconds` for time, and `memory_max_percent` of the runner's memory, which the same file gives as `minimum_host_memory_bytes`. If you cannot reach it, say so; do not substitute numbers from memory. This repository's own is `timeout-minutes` of the job `build-and-nanoda` in `.github/workflows/ci.yml`, a setting the owner can raise.
   - **Fits:** the estimate uses at most half of this repository's CI limit and half of Palomar's memory limit. Report the numbers to the owner and continue to the next step without waiting.
   - **Fits Palomar but not this repository's CI limit:** the estimate uses at most half of Palomar's time and memory limits. The paper is still feasible. Stop and ask the owner one question: whether to raise the CI job's `timeout-minutes` to a number you propose. Never change it without their yes.
   - **Otherwise:** stop and report the numbers. If you can name specific reductions (a symmetry argument, a smaller certificate, a faster checker proved correct once), recommend one time-boxed optimization pass followed by a new measurement. Offer the fallback agreed at Gate 1 when no such reduction exists, or when the pass does not bring the proof within the limits.
2. **Mathlib Scout:** Use `lake env lean --stdin` (`#check`, `exact?`, `#print`) to locate canonical Mathlib definitions. Avoid inventing custom definitions in `Challenge.lean` when Mathlib already defines the concept.
3. **Author `Challenge.lean`, `<Name>/Defs.lean`, `<Name>/Basic.lean`, `comparator.json` and the metadata** (`formalization.yaml`, `CITATION.cff`, `.zenodo.json`):
   - Keep `Challenge.lean` under **300 lines / 32 KiB** (Palomar hard limit: 1,000 lines / 100 KiB), starting with `module`, importing **only** Lean core / allowlisted Mathlib / Tau Ceti / CSLib.
   - Place every custom definition needed by `Challenge.lean` in `<Name>/Defs.lean` in the **exact same declaration order** as `Challenge.lean`.
   - State conditional hypotheses explicitly per theorem (or bundled typeclass), never via `axiom` or section `variable`s. A class, structure or definition in `<Name>/Defs.lean` must not carry a result the paper proves.
   - Write a hypothesis-satisfiability sanity theorem in `<Name>/Basic.lean` proving the hypotheses are non-vacuous.
   - Fill `formalization.yaml` completely (pinned arXiv version URL in `sources`, honest `automation`, `fidelity.divergences`, `status.scope`).
   - **Author identity: three files, three forms.** Write the lines the owner confirmed at Gate 1:
     - `formalization.yaml`, in `project.authors` and `project.responsible_maintainers`: the full name as one string, `"<Given names> <Family name>"`.
     - `CITATION.cff`: `family-names: "<Family name>"`, `given-names: "<Given names>"`, and the ORCID as a full link, `orcid: "https://orcid.org/0000-0000-0000-0000"`.
     - `.zenodo.json`, in `creators`: `"name": "<Family name>, <Given names>"`, the ORCID as the bare number, `"orcid": "0000-0000-0000-0000"`, and `"affiliation"`.

     Delete the `orcid` or `affiliation` line where the owner gave none; never leave a placeholder or invent a value. Do not ask again. Ask only if the identity was new and its lines were not confirmed at Gate 1. For several authors, repeat each form per author. `python3 scripts/validate-zenodo.py` checks the ORCID's form and check digit.
4. **Independent Statement Audit:**
   - Nothing checks a statement but this audit, so the auditor must be independent of the drafting: a fresh context that sees only the files and the paper's source, a specific rubric (the `statement-auditor` role, read-only), and a different model. Pass the **explicit `.tex` file paths** printed by `scripts/fetch-arxiv.py` (since `Grep`/`Glob` skip hidden gitignored `.arxiv/`, whereas `Read` works on explicit paths).
   - Write the auditor's prompt to `.swarm/audit-prompt.md` (gitignored). It gives the repository's absolute path; tells the auditor to read and follow `.claude/agents/statement-auditor.md`, edit nothing and run nothing that writes; lists the absolute paths of `Challenge.lean`, `<Name>/Defs.lean`, `<Name>/Basic.lean`, `comparator.json`, `formalization.yaml`, `CITATION.cff`, `.zenodo.json` and every `.tex` file; and asks for the verdict in that role's output format. Put nothing from this conversation in it, and no opinion on the verdict.
   - **Default: run it in your own harness, with no question to the owner.** Start the `statement-auditor` role as a read-only helper that receives the prompt file and nothing else (pass the file's text if your harness cannot attach an ignored file). Put it on a different model from the one that wrote the statement: the strongest the owner's plan offers, or the next strongest if the statement was written on that one. Never below the standard tier.
   - **Never fall back silently.** If the harness refuses the model, or cannot tell you that the helper's model differs from yours, run the audit anyway, call it a **same-model audit**, and say so to the owner in the line that reports the verdict.
   - **A different model family** is a further check, because models from one family can share blind spots. Do not raise it at Gate 1. Ask the owner about it once, here, only when it is likely to matter: the in-harness audit was a same-model audit, or the statement brings its own definitions or a conditional hypothesis. Say that it uses their plan for that tool and sends the repository's files and the paper's source to that provider. A tool being installed (`command -v`) does not mean it is signed in: if the run fails, report that and carry on. Run it read-only from the repository root and save its reply to `.swarm/audit-reply.md`. Checked on 2026-11-30, from the tool's own help and not by running it: Codex, `codex exec --sandbox read-only -C "$PWD" -o .swarm/audit-reply.md - < .swarm/audit-prompt.md`. Use any other tool only if its own help shows both a single-prompt mode and a read-only mode, and never pass a flag that skips permission checks. An owner who prefers to run the audit by hand in another agent gets the prompt in full and pastes the whole reply back.
   - Record in `review.notes` the model that drafted the statement, the model that audited it, and which kind of audit it was: same model, a different model of the same family, or a different family. Keep `review.status` honest: an audit by a model is never peer review.
   - On `FAIL`, fix the blocking issues, write a new prompt and run the audit again the same way.
   - Auditor compares `Challenge.lean`, `<Name>/Defs.lean`, `<Name>/Basic.lean`, `comparator.json` and the three metadata files line-by-line against those `.tex` files, checking for: vacuous hypotheses, weakened domains (`Fin n` vs Banach/Hilbert), hidden `Nat` truncation/subtraction, missing regularity assumptions, or fidelity gaps.
   - Once the auditor returns `PASS`, the Orchestrator records the audit summary in `formalization.yaml` (`review.notes`, `fidelity.divergences`) and pins `Challenge.lean` + `comparator.json`:
     ```bash
     python3 scripts/check-audit-pin.py --record --auditor "<auditor model/person>" --drafter "<model/person that wrote the statement>"
     ```
     Both names are required. The script records a same-model audit when they look like the same model, and says so.

---

## Stage 3 — Proof Mini-Swarm

**Models:** give each helper its model by lemma difficulty: a stronger one for reductions that need a soundness argument and for hard lemmas, the standard one for routine lemmas. For the main session, follow the model check: its triggers, and the line telling the owner when they can switch back.

1. **Interface Freeze:** Orchestrator builds a compiling skeleton (`<Name>/Defs.lean`, `<Name>/Basic.lean`, `<Name>/Lemmas/*.lean`, `Solution.lean`) with `sorry`d proofs and runs `./scripts/check-statements.sh` to confirm `Challenge` and `Solution` elaborated types match identically. Do **not** modify `Defs.lean` during fan-out.
2. **Skeptic Gate:** Run `computational-skeptic` (Python `fractions` exact arithmetic in `/tmp`) on non-trivial intermediate claims — including the paper's own intermediate lemmas — to catch typos, missing constants, or false steps before formalizing.
3. **Computational proofs** (when the kernel checks a large computation):
   - Keep `Challenge.lean` in Mathlib's own notions for the objects involved. Encodings chosen for speed (bitmasks, lists, arrays) appear only in proofs, each with a proved lemma linking it to the Mathlib meaning.
   - Prove every reduction sound: whatever a pruning or symmetry step discards provably cannot satisfy the claim. Agreeing with the paper's counts is a sanity check, not a proof.
   - Derive in Lean every piece of data the checked statements are about, or prove supplied data equal to its definition. Certificates, such as search traces, may be supplied, because the kernel checks them.
   - Prove each certificate checker sound, and commit a tamper test as a theorem: the checker rejects a certificate with one changed entry.
   - Split large `decide +kernel` checks across theorems so Lean's memory stays bounded. This does not bound NanoDa's memory; for that, reduce the total work (symmetry, shared lemmas, smaller certificates).
   - Commit the generators to `tools/` with the exact command that regenerates every data file, and pin their inputs.
4. **Per-Lemma Fan-Out (Tier 2):**
   - Orchestrator initializes `.swarm/BOARD.md` (gitignored) with `OPEN` lemmas, each with its model tier, and gives every prover a time or token budget, not a number of rounds.
   - Each `lean-prover` owns exactly one `<Name>/Lemmas/<lemma>.lean` file in the shared checkout (no worktrees).
   - For heavy modules that risk 16 GB RAM OOM on CI if built in parallel, chain imports so Lake builds them sequentially.
   - When a prover finishes, the **Orchestrator** runs `./scripts/check-lemma.sh <Name>.Lemmas.<lemma> <Decl...>` and updates `.swarm/BOARD.md` to `DONE` only on exit 0. Always give the declaration names, since the axiom check runs on them; `--build-only` shows that a skeleton compiles, placeholders included, and is never `DONE`. Check `git status` after every helper, whatever its role.
   - On timeout/budget exhaustion, the prover reports the exact Lean goal state and obstruction; the Orchestrator records `DEAD END` in `.swarm/BOARD.md` and splits or pivots.
   - If the statement turns out to be wrong, or a step of the paper is false or needs a hypothesis it does not state, stop and tell the owner: this changes what is being proved. `Challenge.lean` changes only with a new audit and a new pin, and lemmas marked `DONE` against the old statement are checked again.

---

## Stage 4 — Local Verification & CI Preflight

Run every local check before pushing commit `A`:
```bash
python3 scripts/check-lean-sources.py
ruby scripts/validate-formalization.rb
python3 scripts/validate-zenodo.py
python3 scripts/check-audit-pin.py --require
python3 scripts/lint-claims.py
./scripts/bump-palomar-submission.sh --check
./scripts/check-toolchain-sync.sh
./scripts/check-lemma.sh Solution
./scripts/check-lemma.sh <Name>.Basic <the non-vacuity theorem>
./scripts/check-statements.sh
./scripts/kernels-local.sh
```
If the proof uses generated data, run each generator's check from `tools/` as well, so the committed files match what the generators produce.

Ask the owner before pushing: this is the first time the proofs become public. Then push commit `A` to `main`, confirm `CI` (`ci.yml`) is green (including required NanoDa and advisory `con-ron`), then manually dispatch `.github/workflows/palomar-preflight.yml` with:
- `commit`: exact 40-char SHA of commit `A`,
- `request_id`: 12 lowercase hex characters (e.g. `a1b2c3d4e5f6`).

Wait until **both** `palomar-submission-preflight` (`status: pass`) and `palomar-render-preflight` succeed.

---

## Stage 5 — Palomar Submission & Review (Human Gates 2 & 3)

1. **Human Gate 2 (Primary route — browser sign-in):** Submit commit `A` at `https://submit.palomar-registry.org/` with GitHub sign-in. Save the status page link (Palomar does not send emails).
   - *(Fallback only, if browser sign-in is unavailable)*: run `./scripts/palomar-submit.sh <owner/repo> <commit-A>` after explicit user confirmation.
2. Monitor verification and editorial review (read-only):
   ```bash
   python3 scripts/palomar-monitor.py --review
   ```
3. If Palomar requests changes, fix them on a new commit (re-auditing and updating `.audit-pin` if `Challenge.lean` changed), re-run preflight, and submit the new SHA.
4. **Human Gate 3 (Permanent Registration):** Inspect the private review; when satisfied, click **Register** on your Palomar status page. Record the issued `PALOMAR-YYYY-MM-DD-NNNNNN v1` ID.

---

## Stage 6 — Zenodo Release & Manual ORCID Entry

1. Toggle the repository **ON** at `https://zenodo.org/account/settings/github/` so GitHub installs the Zenodo webhook.
2. Run the release script targeting the **exact Palomar-registered commit `A`**:
   ```bash
   ./scripts/release.sh <owner>/<repo> v1.0.0 <40-char-commit-A>
   ```
   The script verifies `.zenodo.json` ↔ `CITATION.cff` consistency, checks the Zenodo webhook exists, asks for interactive confirmation, creates release `v1.0.0` at `--target <commit-A>`, and polls for the DOI.
3. **Post-release manual steps:**
   - Edit the Zenodo record metadata (without creating a new version) to add the Palomar registry URL (`https://palomar-registry.org/...`).
   - Add the **all-versions DOI** (concept DOI) to your ORCID record manually; double-check visibility (`Everyone`), contributor role, and citation formatting.
   - Commit the Palomar ID + Zenodo DOI badges/links to `README.md` in an untagged follow-up commit `B` on `main`.
4. **Optional Author Notification (Draft Only — Never Auto-Send):**
   - Keep `sources[].author_endorsement: not-contacted` in commit `A` if emailing after registration.
   - **Human-confirmed recipient required:** Never trust raw email regex matches from TeX source automatically. Confirm the submitter/corresponding author's address yourself — arXiv's **"view email"** link on the paper's abstract page (`https://arxiv.org/abs/<id>`) is the authoritative source for the submitter's address. (Running `draft-author-email.py` without `--to` prints unverified TeX matches with file and line numbers and stops.)
   - Generate a respectful, zero-pressure notification draft (crediting the authors, stating exact scope, divergences, and review status, disclosing AI use and personal responsibility) from `formalization.yaml`:
     ```bash
     python3 scripts/draft-author-email.py \
       --palomar-id PALOMAR-YYYY-MM-DD-NNNNNN \
       --doi 10.5281/zenodo.XXXXXXXX \
       --to <confirmed-author-email>
     ```
   - Review `.palomar/author-email.txt`, fill in any `[TODO]` lines (self-introduction and specific thank-you sentence), save it in your mail client's Drafts folder (or, if using Antigravity with the Gmail plugin, run the printed `gmail mutate create-draft` command — **never auto-send**), verify your From address/alias, and click Send manually.
   - **After sending:** Record outreach locally in `.palomar/outreach.json` (gitignored) and check/update outcomes with:
     ```bash
     python3 scripts/author-contact.py sent --to <confirmed-author-email> --release v1.0.0 --palomar-id PALOMAR-YYYY-MM-DD-NNNNNN
     python3 scripts/author-contact.py outcome --status <acknowledged|correction-requested|endorsed|declined|bounced>
     python3 scripts/author-contact.py status
     ```
   - **Outreach rules:**
     - One email per paper and no follow-up nudges.
     - Replies stay in your mailbox (never store reply text or author addresses in tracked repository files).
     - Quote an author only with written permission.
     - Never cut a release only to change `author_endorsement`; update `sources[].author_endorsement` on the next real release using the value suggested by `author-contact.py status` (and only record `endorsed` with explicit written confirmation).
