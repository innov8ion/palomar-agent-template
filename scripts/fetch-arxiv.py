#!/usr/bin/env python3
"""Fetch a pinned arXiv paper's metadata and LaTeX source into .arxiv/ (gitignored).

Requires an explicit version suffix (e.g. 2601.12345v1) so formalization.yaml
and .zenodo.json always pin the exact arXiv version audited.
"""
import io
import json
import pathlib
import re
import sys
import tarfile
import urllib.request
import xml.etree.ElementTree as ET

ARXIV_ID_RE = re.compile(r"^\d{4}\.\d{4,5}v\d+$")
NS = {"atom": "http://www.w3.org/2005/Atom"}


def main() -> int:
    if len(sys.argv) != 2 or not ARXIV_ID_RE.match(sys.argv[1]):
        print("Usage: scripts/fetch-arxiv.py <arXiv-ID-with-version>  (e.g. 2601.12345v1)", file=sys.stderr)
        return 2

    arxiv_id = sys.argv[1]
    root = pathlib.Path(__file__).resolve().parents[1]
    out_dir = root / ".arxiv" / arxiv_id
    src_dir = out_dir / "source"
    src_dir.mkdir(parents=True, exist_ok=True)

    api_url = f"https://export.arxiv.org/api/query?id_list={arxiv_id}"
    req = urllib.request.Request(api_url, headers={"User-Agent": "palomar-agent-template/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        xml_bytes = resp.read()

    tree = ET.fromstring(xml_bytes)
    entry = tree.find("atom:entry", NS)
    if entry is None:
        print(f"FAIL: no arXiv entry found for {arxiv_id}", file=sys.stderr)
        return 1

    meta = {
        "arxiv_id": arxiv_id,
        "url": f"https://arxiv.org/abs/{arxiv_id}",
        "title": " ".join((entry.findtext("atom:title", "", NS) or "").split()),
        "authors": [a.findtext("atom:name", "", NS) for a in entry.findall("atom:author", NS)],
        "published": entry.findtext("atom:published", "", NS),
        "updated": entry.findtext("atom:updated", "", NS),
        "categories": [c.attrib.get("term", "") for c in entry.findall("atom:category", NS)],
        "summary": " ".join((entry.findtext("atom:summary", "", NS) or "").split()),
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    src_url = f"https://arxiv.org/e-print/{arxiv_id}"
    src_req = urllib.request.Request(src_url, headers={"User-Agent": "palomar-agent-template/1.0"})
    with urllib.request.urlopen(src_req, timeout=60) as resp:
        raw = resp.read()

    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as tf:
            for member in tf.getmembers():
                # Guard against path traversal and symlinks
                if member.issym() or member.islnk():
                    continue
                target = (src_dir / member.name).resolve()
                if not str(target).startswith(str(src_dir.resolve())):
                    continue
                if member.isfile():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    extracted = tf.extractfile(member)
                    if extracted is not None:
                        target.write_bytes(extracted.read())
    except tarfile.TarError:
        (src_dir / f"{arxiv_id}.tex").write_bytes(raw)

    tex_files = sorted(src_dir.rglob("*.tex"))
    print(f"Fetched {arxiv_id} -> {out_dir}")
    print(f"Title:   {meta['title']}")
    print(f"Authors: {', '.join(meta['authors'])}")
    print(f"Cats:    {', '.join(meta['categories'])}")
    print("TeX files (pass these explicit paths to statement-auditor; Grep/Glob skip hidden .arxiv/):")
    for tf_path in tex_files:
        print(f"  {tf_path.relative_to(root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
