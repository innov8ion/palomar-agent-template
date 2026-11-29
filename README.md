# palomar-agent-template

A harness-agnostic (**Claude Code**, **OpenAI Codex**, **Antigravity / Gemini CLI**, **Grok / GrokBot**, **Cursor**, etc.) GitHub Template Repository for formalizing mathematical and ML/AI theorems from arXiv in **Lean 4**, verifying them for the **[Palomar Registry](https://palomar-registry.org/)**, and archiving releases on **Zenodo** (with DOI and ORCID citation metadata).

Built directly on upstream [`PalomarRegistry/PalomarTemplate`](https://github.com/PalomarRegistry/PalomarTemplate) with vendored verification scripts, cross-harness orchestration adapters (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.agents/skills/`, `.claude/`), macOS-compatible local checks, and release tooling.

## Quickstart (creating a new formalization)

1. Create a new public GitHub repository from this template, clone it locally, and install the local pre-commit guard:
   ```bash
   ./scripts/install-git-hooks.sh
   ```
2. Rename the placeholder library namespace immediately:
   ```bash
   ./scripts/init.sh MyTheoremName
   ```
3. Check for prior formalizations before writing code (GitHub, the paper's repo, `formal-conjectures`, and Palomar's `recent.json`).
4. Fetch the pinned arXiv version's LaTeX source into `.arxiv/` (gitignored):
   ```bash
   python3 scripts/fetch-arxiv.py 2601.12345v1
   ```
5. Author `Challenge.lean`, `MyTheoremName/Defs.lean` (all Challenge-restated definitions in identical order), and `formalization.yaml`, then run an independent (ideally cross-model) Statement Audit and record the audit pin:
   ```bash
   python3 scripts/check-audit-pin.py --record --auditor "Claude / Gemini cross-audit"
   ```
6. Prove the theorem across `MyTheoremName/Basic.lean`, `MyTheoremName/Lemmas/*.lean`, and `Solution.lean`.
7. Run the full local verification suite before pushing:
   ```bash
   python3 scripts/check-lean-sources.py
   ruby scripts/validate-formalization.rb
   python3 scripts/validate-zenodo.py
   python3 scripts/check-audit-pin.py --require
   python3 scripts/lint-claims.py
   ./scripts/check-toolchain-sync.sh
   ./scripts/check-lemma.sh Solution
   ./scripts/check-statements.sh
   ./scripts/kernels-local.sh
   ```
8. Push commit `A` to `main`, wait for green `CI`, and dispatch **Palomar Preflight** (`palomar-preflight.yml`) on exact commit `A`.
9. Submit commit `A` at **https://submit.palomar-registry.org/** via browser sign-in (primary route). Monitor status with `python3 scripts/palomar-monitor.py --review`.
10. After Palomar registers commit `A`, enable the repo in Zenodo and run:
    ```bash
    ./scripts/release.sh innov8ion/<repo-name> v1.0.0 <40-char-commit-A>
    ```
    Then add the Palomar URL to the Zenodo record's metadata (no new version), add the all-versions DOI to ORCID, and add the Palomar + Zenodo links to `README.md` in an untagged commit on `main`.

## Documentation

- [`AGENTS.md`](AGENTS.md) — Canonical agent rules and swarm coordination protocol (shared by Antigravity and Claude Code).
- [`docs/PROTOCOL.md`](docs/PROTOCOL.md) — Detailed 6-stage runbook, Statement Audit rubric, and release checklist.
- [Palomar Submission Policy](https://github.com/PalomarRegistry/PalomarPolicy/blob/main/CONTRIBUTING.md) — Binding rules for Palomar Registry submissions.
