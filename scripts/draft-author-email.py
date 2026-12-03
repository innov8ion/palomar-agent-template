#!/usr/bin/env python3
"""Generate a draft notification email to the original paper's author(s).

Reads project metadata from `formalization.yaml` (via Ruby stdlib YAML to avoid
third-party Python dependencies), `CITATION.cff`, and optional `.arxiv/*/metadata.json`.

Writes ONLY a local draft file (default: .palomar/author-email.txt). NEVER sends email.
Always requires an explicit human-confirmed `--to` address, except with `--preview`, which
writes the body before any address is confirmed and addresses nothing.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys

PRIMARY_RELATIONSHIPS = {"formalizes", "adapts", "independently-proves"}
DOI_RE = re.compile(r"^(?:https?://doi\.org/)?10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
PALOMAR_ID_RE = re.compile(r"^PALOMAR-\d{4}-\d{2}-\d{2}-\d{6}$")
EMAIL_BASIC_RE = re.compile(r"^[^\s<>\"'`;]+@[^\s<>\"'`;]+\.[^\s<>\"'`;]+$")


def load_yaml(path: pathlib.Path) -> dict:
    out = subprocess.check_output(
        [
            "ruby",
            "-rdate",
            "-ryaml",
            "-rjson",
            "-e",
            "puts JSON.generate(YAML.safe_load(File.read(ARGV[0]), permitted_classes: [Date], aliases: false))",
            str(path),
        ],
        text=True,
    )
    return json.loads(out)


def fmt_person(p) -> tuple[str, str]:
    if isinstance(p, dict):
        return str(p.get("name", "")).strip(), str(p.get("orcid", "")).strip()
    return str(p).strip(), ""


def fmt_name_list(names: list[str]) -> str:
    if not names:
        return "[TODO: Author Name]"
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f" and {names[-1]}"


def find_template_values(obj, prefix: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            sub = f"{prefix}.{k}" if prefix else str(k)
            hits.extend(find_template_values(v, sub))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(find_template_values(v, f"{prefix}[{i}]"))
    elif isinstance(obj, str) and obj.strip().startswith("TEMPLATE"):
        hits.append(f"{prefix}: {obj.strip()!r}")
    return hits


def format_source_id(raw_id: str) -> str:
    raw_id = raw_id.strip()
    if not raw_id:
        return ""
    for prefix in ("https://doi.org/", "http://doi.org/"):
        if raw_id.startswith(prefix):
            return f"doi:{raw_id[len(prefix):]}"
    if raw_id.lower().startswith("doi:"):
        return f"doi:{raw_id[4:]}"
    for prefix in ("https://arxiv.org/abs/", "http://arxiv.org/abs/"):
        if raw_id.startswith(prefix):
            return f"arXiv:{raw_id[len(prefix):]}"
    return raw_id


def format_text_block(text: str) -> str:
    """Lay a metadata field out for a plain-text email.

    Prose stays prose: lines with no list marker are joined into one paragraph,
    whatever way the YAML wrapped them. Lines that start with "- " or "* " become
    a list, and an unmarked line after an item continues that item. A marker with
    nothing after it is dropped. Blank lines separate paragraphs.
    """
    blocks: list[str] = []
    for para in re.split(r"\n\s*\n", text.strip()):
        lines = [ln.strip() for ln in para.splitlines() if ln.strip() not in ("", "-", "*")]
        if not lines:
            continue
        if not any(ln.startswith(("- ", "* ")) for ln in lines):
            blocks.append(" ".join(lines))
            continue
        lead: list[str] = []
        items: list[str] = []
        for ln in lines:
            if ln.startswith(("- ", "* ")):
                items.append(ln[2:].strip())
            elif items:
                items[-1] += " " + ln
            else:
                lead.append(ln)
        out = [" ".join(lead)] if lead else []
        out.extend(f"- {item}" for item in items)
        blocks.append("\n".join(out))
    return "\n\n".join(blocks) if blocks else "[TODO]"


def clean_points(values: list[str]) -> list[str]:
    """One point to a line: join wrapped text, and drop a list marker typed by habit."""
    points: list[str] = []
    for raw in values or []:
        text = re.sub(r"^[-*\u2022](\s+|$)", "", " ".join(str(raw).split()))
        if text:
            points.append(text)
    return points


def end_sentence(text: str) -> str:
    """A sentence that is followed by another needs its full stop."""
    text = text.strip()
    # "… called "Example."" and "… (see Section 2.)" already end their sentence.
    if not text or re.search(r"[.!?][\"'\u201d\u2019)\]]*$", text):
        return text
    return text + "."


def print_unverified_candidates(root: pathlib.Path, stream=None, next_step: bool = True) -> None:
    # On an error the list goes to stderr with the error. In a preview that succeeded it is part of
    # the result, and goes to stdout with the rest, in order; the preview says what comes next itself.
    stream = stream or sys.stderr
    arxiv_dir = root / ".arxiv"
    metas = sorted(arxiv_dir.glob("*/metadata.json")) if arxiv_dir.is_dir() else []
    found_any = False
    for mp in metas:
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        arxiv_id = data.get("arxiv_id", mp.parent.name)
        matches = data.get("unverified_email_matches")
        if matches is None:
            legacy = data.get("candidate_emails") or []
            matches = [{"email": e, "file": "(legacy metadata)", "line": "?"} for e in legacy]
        if matches:
            found_any = True
            print(f"Unverified email matches in .arxiv/{arxiv_id}:", file=stream)
            for m in matches:
                print(f"  {m['email']}  ({m['file']}:{m['line']})", file=stream)
    if not found_any:
        print("No unverified email matches found under .arxiv/*/metadata.json.", file=stream)
    print(
        "The owner confirms the address themselves: as printed on the paper's first page, or through "
        "arXiv's 'view email' link on the abstract page." + (" Then run with --to <confirmed-email>." if next_step else ""),
        file=stream,
    )


def load_do_not_contact() -> list[str]:
    env_path = os.environ.get("PALOMAR_DO_NOT_CONTACT", "").strip()
    path = pathlib.Path(env_path).expanduser() if env_path else pathlib.Path.home() / ".config" / "palomar" / "do-not-contact.txt"
    if not path.is_file():
        return []
    entries: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        cleaned = raw_line.split("#", 1)[0].strip().lower()
        if cleaned:
            entries.append(cleaned)
    return entries


def matches_do_not_contact(addr: str, dnc_entries: list[str]) -> str | None:
    low = addr.strip().lower()
    host = low.rsplit("@", 1)[1] if "@" in low else ""
    for entry in dnc_entries:
        if entry.startswith("@"):
            blocked_domain = entry[1:]
            if host and (host == blocked_domain or host.endswith("." + blocked_domain)):
                return entry
        elif low == entry:
            return entry
    return None


def has_outreach_record(root: pathlib.Path, source_id: str) -> bool:
    path = root / ".palomar" / "outreach.json"
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"could not parse {path}: {exc}") from exc
    records = data if isinstance(data, list) else ([data] if isinstance(data, dict) else [])
    return any(isinstance(r, dict) and r.get("source_id") == source_id for r in records)


def main() -> int:
    parser = argparse.ArgumentParser(description="Draft a respectful author notification email (never sends).")
    parser.add_argument("--to", default="", help="Human-confirmed recipient email address (required, except with --preview)")
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Write the draft body before any address is confirmed; addresses nothing. Run again with --to afterwards.",
    )
    parser.add_argument("--repo", default="", help="GitHub repository URL (defaults to CITATION.cff repository-code)")
    parser.add_argument("--doi", default="", help="Zenodo DOI (e.g. 10.5281/zenodo.12345678)")
    parser.add_argument("--palomar-id", default="", help="Palomar Registry ID (e.g. PALOMAR-2026-11-29-000033)")
    parser.add_argument(
        "--intro",
        "--affiliation",
        dest="affiliation",
        default="",
        help="The owner's one-sentence self-introduction (otherwise leaves a [TODO] placeholder)",
    )
    parser.add_argument(
        "--thanks",
        default="",
        help="The owner's one line of thanks for what in the paper made the formalization possible "
        "(otherwise leaves a [TODO] placeholder)",
    )
    parser.add_argument(
        "--proved",
        action="append",
        default=[],
        metavar="POINT",
        help="One point of 'What is proved', in the paper's own terms. Give it once for each point "
        "(otherwise status.scope is copied as it stands)",
    )
    parser.add_argument(
        "--not-formalized",
        action="append",
        default=[],
        metavar="POINT",
        help="One part of the paper that is not formalized. Give it once for each part",
    )
    parser.add_argument(
        "--differs",
        action="append",
        default=[],
        metavar="POINT",
        help="One difference from the paper that changes what a statement means or how the proof goes. "
        "Give it once for each (otherwise fidelity.divergences is copied as it stands)",
    )
    parser.add_argument(
        "--signature",
        action="append",
        default=[],
        metavar="LINE",
        help="A line the owner wants under their name, such as a website. May be given more than once",
    )
    parser.add_argument(
        "--out",
        default=".palomar/author-email.txt",
        help="Output path for draft body (default: .palomar/author-email.txt)",
    )
    args = parser.parse_args()

    root = pathlib.Path(__file__).resolve().parents[1]

    recipient_raw = args.to.strip()
    preview = args.preview
    if preview and recipient_raw:
        print("error: --preview writes the draft before an address is confirmed. Leave --to out, or drop --preview.", file=sys.stderr)
        return 2
    if not recipient_raw and not preview:
        print(
            "error: --to <confirmed-email> is required (this script never picks a recipient automatically). "
            "To write the draft before the address is confirmed, use --preview.",
            file=sys.stderr,
        )
        print_unverified_candidates(root)
        return 2
    recipients = [addr.strip() for addr in recipient_raw.split(",") if addr.strip()]
    if not preview:
        if not recipients or any(not EMAIL_BASIC_RE.match(addr) for addr in recipients):
            print(f"error: invalid --to email address(es): {recipient_raw!r}", file=sys.stderr)
            return 2
        dnc_entries = load_do_not_contact()
        for addr in recipients:
            matched = matches_do_not_contact(addr, dnc_entries)
            if matched is not None:
                print(f"error: refused recipient {addr!r} (matches do-not-contact entry {matched!r}).", file=sys.stderr)
                return 1
    recipient_email = ", ".join(recipients)
    recipient_cli = ",".join(recipients)

    doi_arg = args.doi.strip()
    if doi_arg and not DOI_RE.match(doi_arg):
        print(f"error: invalid --doi {doi_arg!r} (expected e.g. 10.5281/zenodo.12345678)", file=sys.stderr)
        return 2

    palomar_id = args.palomar_id.strip()
    if palomar_id and not PALOMAR_ID_RE.match(palomar_id):
        print(f"error: invalid --palomar-id {palomar_id!r} (expected PALOMAR-YYYY-MM-DD-NNNNNN)", file=sys.stderr)
        return 2

    fy_path = root / "formalization.yaml"
    if not fy_path.is_file():
        print("error: formalization.yaml not found", file=sys.stderr)
        return 1

    fy = load_yaml(fy_path)
    project = fy.get("project") or {}
    sources = fy.get("sources") or []
    status = fy.get("status") or {}
    fidelity = fy.get("fidelity") or {}
    review = fy.get("review") or {}
    automation = fy.get("automation") or {}

    repo_url = args.repo.strip()
    cff_path = root / "CITATION.cff"
    if not repo_url and cff_path.is_file():
        for line in cff_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("repository-code:"):
                repo_url = line.split(":", 1)[1].strip().strip('"').strip("'")
                break

    template_hits = find_template_values(
        {
            "project": project,
            "sources": sources,
            "status": status,
            "fidelity": fidelity,
            "review": review,
            "automation": automation,
            "repository-code": repo_url,
        }
    )
    if template_hits:
        print("error: refused to draft email because TEMPLATE placeholder values remain:", file=sys.stderr)
        for h in template_hits:
            print(f"  {h}", file=sys.stderr)
        return 1

    primary_candidates = [
        s for s in sources if isinstance(s, dict) and str(s.get("relationship", "")).strip() in PRIMARY_RELATIONSHIPS
    ]
    if len(primary_candidates) != 1:
        print(
            f"error: expected exactly 1 source with relationship in {sorted(PRIMARY_RELATIONSHIPS)}, "
            f"found {len(primary_candidates)}.",
            file=sys.stderr,
        )
        return 1
    primary = primary_candidates[0]
    relationship = str(primary.get("relationship", "")).strip()

    source_title = str(primary.get("title", "")).strip()
    if not source_title:
        print("error: primary source has no title in formalization.yaml", file=sys.stderr)
        return 1
    source_id_fmt = format_source_id(str(primary.get("id", "")))
    if source_id_fmt:
        try:
            already_sent = has_outreach_record(root, source_id_fmt)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if already_sent:
            print(
                f"error: .palomar/outreach.json already has a record for {source_id_fmt} "
                "(policy: one email per paper, no follow-up nudges).",
                file=sys.stderr,
            )
            return 1
    id_suffix = f" ({source_id_fmt})" if source_id_fmt else ""

    source_authors = [fmt_person(a)[0] for a in (primary.get("authors") or []) if fmt_person(a)[0]]
    greeting = fmt_name_list(source_authors)

    proj_authors = project.get("authors") or []
    sender_name, sender_orcid = fmt_person(proj_authors[0]) if proj_authors else ("[TODO: Your Name]", "")

    models = []
    for m in automation.get("methods") or []:
        if isinstance(m, dict):
            for mod in m.get("models") or []:
                if mod and str(mod) not in models:
                    models.append(str(mod))
    model_str = ", ".join(models) if models else "[TODO: AI model/tool]"

    # The middle of the note: three lists, one point to a line, written for the paper's authors.
    # A list that was not given is copied from the metadata, which is written for readers of Lean.
    proved = clean_points(args.proved)
    not_formalized = clean_points(args.not_formalized)
    differs = clean_points(args.differs)
    copied: list[str] = []
    if proved:
        scope_block = "\n".join(f"- {point}" for point in proved)
    else:
        scope_block = format_text_block(str(status.get("scope", "")).strip() or "[TODO: summarize exactly what is proved]")
        copied.append("status.scope")
    if differs:
        divergences_block = "\n".join(f"- {point}" for point in differs)
    else:
        divergences_block = format_text_block(str(fidelity.get("divergences", "")).strip() or "None known.")
        copied.append("fidelity.divergences")
    sections = [f"What is proved:\n{scope_block}"]
    if not_formalized:
        sections.append("Not formalized:\n" + "\n".join(f"- {point}" for point in not_formalized))
        sections.append(f"Where it differs from the paper:\n{divergences_block}")
    else:
        sections.append(f"Where the formalization falls short of the paper, or differs from it:\n{divergences_block}")
    middle = "\n\n".join(sections)

    if relationship == "formalizes":
        credit_sentence = "The results and the method of proof are yours, and they are credited to you throughout."
    elif relationship == "adapts":
        credit_sentence = "The results are yours and the proof adapts your approach, and you are credited throughout."
    else:
        credit_sentence = (
            "The results are yours (this formalization gives an independent proof), and your work is credited throughout."
        )

    review_status = str(review.get("status", "")).strip()
    reviewers = [
        name
        for r in (review.get("reviewers") or [])
        for name in [fmt_person(r)[0]]
        if name and name.lower() not in {"none", "n/a", "na"}
    ]

    def status_begins(word: str) -> bool:
        # The field is free text: "self-assessed; statement audit passed" is
        # still self-assessed, and "self-assessed-by-two" is something else.
        return re.match(rf"{re.escape(word)}(?![\w-])", review_status, re.IGNORECASE) is not None

    if status_begins("unreviewed"):
        review_sentence = "No expert has reviewed it yet."
    elif status_begins("self-assessed"):
        review_sentence = "No independent expert has reviewed it yet."
    elif review_status in ("expert-reviewed", "peer-reviewed"):
        if reviewers:
            review_sentence = f"It has been reviewed by {fmt_name_list(reviewers)}."
        else:
            review_sentence = "It has undergone expert review."
    elif review_status == "reviewed" and reviewers:
        review_sentence = f"It has been reviewed by {fmt_name_list(reviewers)}."
    else:
        review_sentence = "[TODO: describe current review status]"

    intro_sentence = end_sentence(args.affiliation) or "[TODO: brief one-sentence self-introduction]"
    thanks_sentence = end_sentence(args.thanks) or (
        "[TODO: add one specific thank-you line about what in the paper made formalization possible.]"
    )

    links = []
    if repo_url:
        links.append(f"- Repository: {repo_url}")
    if doi_arg:
        doi_clean = doi_arg.removeprefix("https://doi.org/").removeprefix("http://doi.org/")
        links.append(f"- Archive: https://doi.org/{doi_clean}")
    if palomar_id:
        links.append(f"- Registry entry: https://palomar-registry.org/entry.html?id={palomar_id}")
    links_block = "\n".join(links) if links else "- Repository: [TODO: add GitHub / Zenodo / Palomar links]"

    subject = f'Lean 4 formalization of "{source_title}"{id_suffix}'

    sig_lines = ["With best regards,", sender_name]
    sig_lines.extend(" ".join(line.split()) for line in args.signature if line.strip())
    if sender_orcid:
        sig_lines.append(f"ORCID: https://orcid.org/{sender_orcid}")

    body = f"""Dear {greeting},

{intro_sentence} I wanted to let you know that results from your paper "{source_title}"{id_suffix} now have a formal proof in Lean 4. {credit_sentence}

{links_block}

{middle}

The formalization was produced with an AI coding agent ({model_str}) under my direction, and I am responsible for it. {review_sentence} If anything misrepresents your results, or if you would like the attribution or the description of your work worded differently, please tell me and I will change it.

I am not asking for anything, and no reply is needed. {thanks_sentence}

{chr(10).join(sig_lines)}
"""

    out_path = pathlib.Path(args.out)
    if not out_path.is_absolute():
        out_path = root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.parent.name == ".palomar":
        out_path.parent.chmod(0o700)
    out_path.write_text(body, encoding="utf-8")

    todo_count = body.count("[TODO")
    print(f"Draft written to: {out_path}")
    print(f"To:               {recipient_email if recipients else '(not confirmed yet)'}")
    print(f"Subject:          {subject}")
    if todo_count:
        print(f"Still to fill in: {todo_count} [TODO] item(s) in the body (see --intro and --thanks).")
    if copied:
        print(
            f"Copied as it stands: {' and '.join(copied)}, written for readers of Lean. For the paper's authors, "
            "give --proved, --not-formalized and --differs, once for each point (docs/PROTOCOL.md, Stage 6, step 4)."
        )
    print()
    if preview:
        print("Preview only: no address is confirmed, and nothing is addressed or sent.")
        print_unverified_candidates(root, sys.stdout, next_step=False)
        print("Once the owner has confirmed the address, run this again with --to <confirmed-email> in place of --preview.")
        return 0
    print("Next step (DRAFT ONLY, never sent from here):")
    print("  The owner creates the draft by hand in their mail client from the draft file, checks the From")
    print("  address, and sends it. An agent creates the draft with a mail tool only if the owner asks.")
    sent_parts = ["python3", "scripts/author-contact.py", "sent", "--to", shlex.quote(recipient_cli)]
    if palomar_id:
        sent_parts.extend(["--palomar-id", shlex.quote(palomar_id)])
    print()
    print("After you have actually sent the email, record it locally (gitignored):")
    print(f"  {' '.join(sent_parts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
