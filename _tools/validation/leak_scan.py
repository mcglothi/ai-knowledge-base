#!/usr/bin/env python3
"""Leak scan for the PUBLIC template: keep private-instance content out of it.

This repo is a template people copy into a *private* AIKB. Content flowing the other
way (a private instance's notes, hosts, employer or client data) must never land here.

Checks, over a commit range (default: everything not on origin/main):
  1. Added lines and commit messages against an optional private denylist
     (one regex per line). The denylist is deliberately NOT stored in this repo:
     pass it with --patterns FILE or the PUBLIC_DENYLIST_REGEX env var
     (CI decodes it from a repository secret).
  2. Author/committer emails must be GitHub noreply addresses.
  3. Private-instance paths must not exist in the tree (see FORBIDDEN_PATHS).

Findings print as "<commit> <file>: rule N" and never echo the matched text.
Exit 1 on any finding.

  python3 _tools/validation/leak_scan.py --range origin/main..HEAD --patterns ~/denylist.regex
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

ALLOWED_EMAIL = re.compile(r"(@users\.noreply\.github\.com|^noreply@github\.com|^noreply@anthropic\.com)$")
# Top-level areas that belong only in a private instance, plus local-only config.
FORBIDDEN_PATHS = re.compile(
    r"^(home-lab|side-gigs|personal-projects|ideas|_tools/ingest|\.aikb-config\.d)/"
    r"|^work/(?!README\.md$)"
    r"|^personal/(?!README\.md$|vaults/(README\.md|delinea\.yaml)$)"
    r"|^projects/(?!README\.md$)"
    r"|^_runtime/(events|candidates|im|incoming)/(?!\.gitignore$|README\.md$)"
    r"|\.(bundle|db|sqlite|sqlite3)$"
)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def load_rules(path: str | None) -> list[re.Pattern]:
    text = ""
    if path:
        with open(os.path.expanduser(path), encoding="utf-8") as fh:
            text = fh.read()
    elif os.environ.get("PUBLIC_DENYLIST_REGEX"):
        text = os.environ["PUBLIC_DENYLIST_REGEX"]
    return [re.compile(l.strip(), re.I) for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]


def commits(rev_range: str) -> list[str]:
    if ".." in rev_range:
        return git("rev-list", rev_range).split()
    return git("rev-list", rev_range, "--not", "--remotes=origin/main").split() or [git("rev-parse", rev_range).strip()]


def scan(rev_range: str, rules: list[re.Pattern], tree_ref: str) -> list[str]:
    problems: list[str] = []
    for sha in commits(rev_range):
        short = sha[:8]
        ae, ce, msg = git("show", "-s", "--format=%ae%n%ce%n%B", sha).split("\n", 2)
        for label, email in (("author", ae), ("committer", ce)):
            if not ALLOWED_EMAIL.search(email):
                problems.append(f"{short}: {label} email is not a GitHub noreply address")
        for i, rule in enumerate(rules, 1):
            if rule.search(msg):
                problems.append(f"{short}: commit message matches rule {i}")
        current = None
        for line in git("show", "--format=", "-U0", "--no-color", "--no-renames", sha).splitlines():
            if line.startswith("+++ "):
                current = line[6:] if line.startswith("+++ b/") else None
            elif line.startswith("+") and current:
                for i, rule in enumerate(rules, 1):
                    if rule.search(line):
                        problems.append(f"{short} {current}: added line matches rule {i}")
    for path in git("ls-tree", "-r", "--name-only", tree_ref).splitlines():
        if FORBIDDEN_PATHS.search(path):
            problems.append(f"tree {path}: private-instance path in the public template")
    return sorted(set(problems))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--range", default="HEAD", help="commit range, e.g. BASE..HEAD (default: HEAD not on origin/main)")
    ap.add_argument("--patterns", help="private denylist file (else $PUBLIC_DENYLIST_REGEX)")
    ap.add_argument("--tree", default="HEAD", help="tree to check for forbidden paths (default HEAD)")
    a = ap.parse_args()
    rules = load_rules(a.patterns)
    if not rules:
        print("[leak-scan] no private denylist supplied: running email and path checks only")
    problems = scan(a.range, rules, a.tree)
    if problems:
        print("[leak-scan] FAILED:\n  " + "\n  ".join(problems))
        return 1
    print(f"[leak-scan] clean ({len(rules)} denylist rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
