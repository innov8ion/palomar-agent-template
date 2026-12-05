#!/usr/bin/env python3
"""Tests for `scripts/palomar-monitor.py --save-link` and for what the monitor says when no link is saved.

Nothing here reaches the network: Palomar's answer is a stand-in passed to the function, and the
two runs of the script itself end before any request. Every link below is made up.
Usage: python3 test/palomar_save_link_test.py
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import urllib.error

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "palomar-monitor.py"
spec = importlib.util.spec_from_file_location("palomar_monitor", SCRIPT)
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)

TOKEN = "madeup0123456789abcdef0123456789"
LINK = f"https://submit.palomar-registry.org/s#{TOKEN}"
ANSWER = {"status": "awaiting-review", "source": {"repository": "someone/a-paper", "commit": "c" * 40}}


def refused(code):
    def fetch(url, token=""):
        raise urllib.error.HTTPError(url, code, "refused", {}, io.BytesIO(b""))
    return fetch


def unreachable(url, token=""):
    raise urllib.error.URLError("no route to host")


class SaveLink(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="save-link-test."))
        self.addCleanup(shutil.rmtree, self.root, True)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        (self.root / ".gitignore").write_text("/.palomar/\n", encoding="utf-8")
        self.file = self.root / ".palomar" / "token"
        self.asked = []

    def save(self, pasted, fetch=None):
        def stand_in(url, token=""):
            self.asked.append((url, token))
            return ANSWER
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = monitor.cmd_save_link(self.root, read=lambda: pasted, fetch=fetch or stand_in)
        self.out = out.getvalue()
        self.assertNotIn(TOKEN, self.out, "the link is never printed")
        return code

    def first_line(self):
        return self.out.splitlines()[0]

    def test_a_status_link_is_saved_and_said_to_be(self):
        self.assertEqual(self.save(LINK + "\n"), 0)
        self.assertTrue(self.first_line().startswith("Saved correctly:"))
        self.assertEqual(self.file.read_text(encoding="utf-8"), LINK + "\n")
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)
        self.assertEqual(self.asked, [("https://submit.palomar-registry.org/api/submission", TOKEN)])
        for expected in ("Repository: someone/a-paper", "Commit:     " + "c" * 40, "Status:     awaiting-review"):
            self.assertIn(expected, self.out)
        self.assertNotIn("Palomar ID", self.out)

    def test_the_part_after_the_hash_is_accepted_alone(self):
        self.assertEqual(self.save(f"  {TOKEN}  \n"), 0)
        self.assertEqual(self.file.read_text(encoding="utf-8"), TOKEN + "\n")
        self.assertEqual(self.asked[0][1], TOKEN)

    def test_the_monitor_reads_back_what_was_saved(self):
        self.save(LINK)
        token, _ = monitor.resolve_token(self.root, "")
        self.assertEqual(token, TOKEN)

    def test_an_existing_entry_is_named_when_the_answer_carries_it(self):
        answer = {**ANSWER, "registration": {"existing_palomar_id": "PALOMAR-2026-01-02-000003"}}
        self.assertEqual(self.save(LINK, fetch=lambda url, token="": answer), 0)
        self.assertIn("Palomar ID: PALOMAR-2026-01-02-000003", self.out)

    def test_other_text_is_refused_and_nothing_is_kept(self):
        for pasted in ("", "\n", "hello there", "https://example.org/s#" + TOKEN, "short", LINK + " and more",
                       "python3 scripts/palomar-monitor.py --review"):
            with self.subTest(pasted=pasted):
                self.assertEqual(self.save(pasted), 1)
                self.assertTrue(self.first_line().startswith("NOT saved:"))
                self.assertFalse(self.file.exists())
                self.assertEqual(self.asked, [], "Palomar is not asked about other text")

    def test_a_link_palomar_refuses_is_not_kept(self):
        for code in (401, 403, 404):
            with self.subTest(code=code):
                self.assertEqual(self.save(LINK, fetch=refused(code)), 1)
                self.assertTrue(self.first_line().startswith(f"NOT saved: Palomar does not accept this link (HTTP {code})"))
                self.assertFalse(self.file.exists())

    def test_a_refused_link_leaves_an_earlier_one_as_it_was(self):
        earlier = "earlier0123456789abcdef0123456789"
        self.save(earlier)
        self.assertEqual(self.save(LINK, fetch=refused(401)), 1)
        self.assertEqual(self.file.read_text(encoding="utf-8"), earlier + "\n")

    def test_a_new_link_replaces_an_earlier_one_and_says_so(self):
        self.save("earlier0123456789abcdef0123456789")
        self.assertNotIn("replaces", self.out)
        self.assertEqual(self.save(LINK), 0)
        self.assertIn("It replaces the link saved here earlier.", self.first_line())
        self.assertEqual(self.file.read_text(encoding="utf-8"), LINK + "\n")

    def test_when_palomar_cannot_be_asked_the_link_is_kept_and_that_is_said(self):
        for fetch in (unreachable, refused(503)):
            with self.subTest(fetch=fetch):
                self.assertEqual(self.save(LINK, fetch=fetch), 0)
                self.assertTrue(self.first_line().startswith("Saved, but not checked:"), self.out)
                self.assertEqual(self.file.read_text(encoding="utf-8"), LINK + "\n")

    def test_it_refuses_where_git_would_not_ignore_the_file(self):
        (self.root / ".gitignore").write_text("", encoding="utf-8")
        self.assertEqual(self.save(LINK), 1)
        self.assertTrue(self.first_line().startswith("NOT saved: Git does not ignore .palomar/token"))
        self.assertFalse(self.file.exists())
        self.assertEqual(self.asked, [])

    def test_a_folder_that_is_no_repository_is_no_obstacle(self):
        shutil.rmtree(self.root / ".git")
        self.assertEqual(self.save(LINK), 0)

    def test_it_does_not_write_through_a_symbolic_link(self):
        elsewhere = self.root / "elsewhere.txt"
        elsewhere.write_text("kept\n", encoding="utf-8")
        self.file.parent.mkdir()
        self.file.symlink_to(elsewhere)
        self.assertEqual(self.save(LINK), 1)
        self.assertTrue(self.first_line().startswith("NOT saved: .palomar/token could not be written"))
        self.assertEqual(elsewhere.read_text(encoding="utf-8"), "kept\n")

    def test_what_palomar_answers_is_printed_without_the_link_or_control_characters(self):
        answer = {"status": f"odd\x1b[31m {LINK}", "source": {"repository": "r" * 500, "commit": f"see {TOKEN}"}}
        self.assertEqual(self.save(LINK, fetch=lambda url, token="": answer), 0)
        self.assertNotIn("\x1b", self.out)
        self.assertIn("<REDACTED>", self.out)
        self.assertLess(max(len(line) for line in self.out.splitlines()), 200)


class FromAnotherFolder(unittest.TestCase):
    """The script itself, started from a folder that is not the repository."""

    def setUp(self):
        self.parent = pathlib.Path(tempfile.mkdtemp(prefix="save-link-test."))
        self.addCleanup(shutil.rmtree, self.parent, True)
        self.root = self.parent / "a-repository"
        (self.root / "scripts").mkdir(parents=True)
        self.script = self.root / "scripts" / "palomar-monitor.py"
        shutil.copy(SCRIPT, self.script)
        self.env = {key: value for key, value in os.environ.items() if key != "PALOMAR_TOKEN"}

    def run_script(self, *arguments, pasted=""):
        return subprocess.run([sys.executable, str(self.script), *arguments], input=pasted, capture_output=True,
                              text=True, cwd="/", env=self.env)

    def test_other_text_piped_in_is_refused_wherever_it_is_run_from(self):
        result = self.run_script("--save-link", pasted="not a link at all\n")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stdout.startswith("NOT saved:"))
        self.assertFalse((self.root / ".palomar").exists())

    def test_no_link_saved_says_how_to_save_one(self):
        result = self.run_script("--wait")
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stderr.startswith("error: set $PALOMAR_TOKEN"))
        self.assertIn(f"{self.script.resolve()} --save-link", result.stderr)
        self.assertNotIn("is here and is empty", result.stderr)
        self.assertNotIn("folder above", result.stderr)

    def test_an_empty_file_and_a_file_in_the_folder_above_are_said_and_never_read(self):
        (self.root / ".palomar").mkdir()
        (self.root / ".palomar" / "token").write_text("", encoding="utf-8")
        (self.parent / ".palomar").mkdir()
        (self.parent / ".palomar" / "token").write_text(LINK + "\n", encoding="utf-8")
        result = self.run_script("--wait")
        self.assertEqual(result.returncode, 2)
        self.assertIn(".palomar/token is here and is empty", result.stderr)
        self.assertIn("A .palomar/token is in the folder above this repository", result.stderr)
        self.assertIn(f"{len(LINK) + 1} bytes", result.stderr)
        self.assertNotIn(TOKEN, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)
