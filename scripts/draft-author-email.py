#!/usr/bin/env python3
"""Generate a draft notification email to the original paper's author(s).

Reads project metadata from `formalization.yaml` (via Ruby stdlib YAML to avoid
third-party Python dependencies), `CITATION.cff`, and optional `.arxiv/*/metadata.json`.

Writes ONLY a local draft file (default: /tmp/author-email.txt). NEVER sends email.
In Antigravity with the Gmail plugin, pass the generated body file to
`gmail mutate create-draft` so the human reviews and clicks Send manually.
"""
import argparse
import json
import pathlib
import subprocess
import sys


def load_yaml(path: pathlib.Path) -> dict:
    out = subprocess.check_output(
        [
            "ruby",
            "-ryaml",
            "-rjson",
            "-e",
            "puts JSON.generate(YAML.safe_load(File.read(ARGV[0]), permitted_classes: [], aliases: false))",
            str(path),
        ],
        text=True,
    )
    return json.loads(out)


def fmt_person(p) -> tuple[str, str]:
    if isinstance(p, dict):
        return str(p.get("name", "")).strip(), str(p.get("orcid", "")).strip()
    return str(p).strip(), ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Draft a respectful author notification email (never sends).")
    parser.add_argument("--to", default="", help="Recipient email address (optional; falls back to .arxiv metadata)")
    parser.add_argument("--repo", default="", help="GitHub repository URL (defaults to CITATION.cff repository-code)")
    parser.add_argument("--doi", default="", help="Zenodo DOI (e.g. 10.5281/zenodo.12345678)")
    parser.add_argument("--palomar-id", default="", help="Palomar Registry ID (e.g. PALOMAR-2026-11-29-000033)")
    parser.add_argument("--out", default="/tmp/author-email.txt", help="Output path for draft body")
    args = parser.parse_args()

    root = pathlib.Path(__file__).resolve().parents[1]
    fy_path = root / "formalization.yaml"
    if not fy_path.is_file():
        print("error: formalization.yaml not found", file=sys.stderr)
        return 1

    fy = load_yaml(fy_path)
    project = fy.get("project") or {}
    sources = fy.get("sources") or [{}]
    primary = sources[0] if sources else {}
    status = fy.get("status") or {}
    fidelity = fy.get("fidelity") or {}
    automation = fy.get("automation") or {}

    repo_url = args.repo.strip()
    cff_path = root / "CITATION.cff"
    if not repo_url and cff_path.is_file():
        for line in cff_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("repository-code:"):
                repo_url = line.split(":", 1)[1].strip().strip('"').strip("'")
                break

    recipient_email = args.to.strip()
    if not recipient_email:
        arxiv_metas = sorted((root / ".arxiv").glob("*/metadata.json")) if (root / ".arxiv").is_dir() else []
        for mp in arxiv_metas:
            try:
                cand = json.loads(mp.read_text(encoding="utf-8")).get("candidate_emails") or []
                if cand:
                    recipient_email = cand[0]
                    break
            except Exception:
                pass

    source_title = str(primary.get("title", "<Paper Title>")).strip()
    source_id = str(primary.get("id", "")).strip()
    source_authors = [fmt_person(a)[0] for a in (primary.get("authors") or []) if fmt_person(a)[0]]
    greeting = ", ".join(source_authors) if source_authors else "<Author Name>"

    proj_authors = project.get("authors") or []
    sender_name, sender_orcid = fmt_person(proj_authors[0]) if proj_authors else ("<Your Name>", "")

    models = []
    for m in automation.get("methods") or []:
        if isinstance(m, dict):
            for mod in m.get("models") or []:
                if mod and str(mod) not in models:
                    models.append(str(mod))
    model_str = ", ".join(models) if models else "<AI model/tool>"

    scope = str(status.get("scope", "")).strip() or "[TODO: summarize exactly what is proved]"
    divergences = str(fidelity.get("divergences", "")).strip() or "None known."

    links = []
    if repo_url:
        links.append(f"- Repository: {repo_url}")
    if args.doi.strip():
        doi_clean = args.doi.strip().removeprefix("https://doi.org/")
        links.append(f"- Archive: https://doi.org/{doi_clean}")
    if args.palomar_id.strip():
        links.append(f"- Registry entry: https://palomar-registry.org/entry.html?id={args.palomar_id.strip()}")
    links_block = "\n".join(links) if links else "- Repository: [TODO: add GitHub / Zenodo / Palomar links]"

    id_suffix = f" ({source_id.rsplit('/', 1)[-1]})" if source_id else ""
    subject = f"Lean 4 formalization of {project.get('name', 'your paper')}{id_suffix}"

    sig_lines = ["With best regards,", sender_name]
    if sender_orcid and not sender_orcid.startswith("TEMPLATE"):
        sig_lines.append(f"ORCID: https://orcid.org/{sender_orcid}")

    body = f"""Dear {greeting},

I am an independent researcher working on machine-checked proofs. I wanted to let you know that results from your paper "{source_title}"{id_suffix} now have a formal proof in Lean 4. The results and the method of proof are yours, and they are credited to you throughout.

{links_block}

What is proved:

- {scope}

Where the formalization falls short of the paper, or differs from it:

- {divergences}

The formalization was produced with an AI coding agent ({model_str}) under my direction, and I am responsible for it. No expert has reviewed it yet. If anything misrepresents your results, or if you would like the attribution or the description of your work worded differently, please tell me and I will change it.

I am not asking for anything, and no reply is needed. [TODO: add one specific thank-you line about what in the paper made formalization possible.]

{chr(10).join(sig_lines)}
"""

    out_path = pathlib.Path(args.out)
    out_path.write_text(body, encoding="utf-8")

    print(f"Draft written to: {out_path}")
    print(f"To:               {recipient_email or '[TODO: verify corresponding author email]'}")
    print(f"Subject:          {subject}")
    print()
    print("Next step (DRAFT ONLY — review From alias, recipient, and [TODO] line before sending):")
    to_arg = recipient_email or "author@example.edu"
    print(f'  gmail mutate create-draft --to "{to_arg}" --subject "{subject}" --body-file "{out_path}"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
