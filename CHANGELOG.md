# Changelog

## 0.2.0 — 2026-11-29

- Add local gitignored author contact record (`scripts/author-contact.py`, `.palomar/outreach.json`), do-not-contact list checks in `scripts/draft-author-email.py`, non-blocking `release.sh` endorsement warning, and CI guard against committing `outreach.json`.
- Extend read-only `scripts/palomar-monitor.py` with `--wait`, `--ready`, and `--registered`, plus `$PALOMAR_TOKEN` / `getpass` token handling and full secret redaction.
- Add read-only prior-work search helper (`scripts/check-prior-work.py`) and CI + pre-commit enforcement keeping both Palomar read scripts strictly GET-only.
- Add `.template-version` (`0.2.0`) and this changelog.

## 0.1.0 — 2026-11-29

- Initial `palomar-agent-template` built on `PalomarRegistry/PalomarTemplate` (`2891de4`) with vendored checks, cross-harness adapters, `init.sh`, `fetch-arxiv.py`, `draft-author-email.py`, `release.sh`, `palomar-submit.sh`, `lint-claims.py`, and audit hardening (`35cce2e`).
