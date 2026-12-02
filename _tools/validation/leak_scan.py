#!/usr/bin/env python3
"""Leak scan for the PUBLIC template: keep private-instance content out of it.

This repo is a template people copy into a *private* AIKB. Content flowing the other
way (a private instance's notes, hosts, employer or client data) must never land here.

For every commit in scope, and for every file version those commits introduce
(including merges, and files later deleted in the same push), it checks:
  1. File content and paths against an optional private denylist, one regex per line.
     The denylist is deliberately NOT in this repo: pass --patterns FILE, or set
     PUBLIC_DENYLIST_B64 (base64, as CI stores it) or PUBLIC_DENYLIST_REGEX.
  2. Author/committer emails: GitHub noreply addresses only.
  3. Paths that belong only in a private instance (see is_forbidden_path).
  4. Binary files (NUL bytes, non-UTF-8 content, or a binary extension) and the
     instance-state files a template ships (_index.md, _state.yaml, ...): each
     version must be listed by blob hash in _tools/validation/approved-blobs.txt
     after a human has looked at it. Those files hold the most private content in
     an instance, and a denylist only knows the names it was given.

Findings print as "<commit> <path>: <reason>" and never echo matched text or
patterns; a path that itself matches the denylist is redacted. Exit 1 on any finding, 2 on a configuration error.

  python3 _tools/validation/leak_scan.py --range origin/main..HEAD --patterns ~/denylist.regex
  python3 _tools/validation/leak_scan.py --all HEAD      # whole reachable history
"""
from __future__ import annotations

import argparse
import base64
import binascii
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
APPROVED_BLOBS = REPO_ROOT / "_tools" / "validation" / "approved-blobs.txt"
ALLOWED_EMAIL = re.compile(r"(@users\.noreply\.github\.com|^noreply@github\.com|^noreply@anthropic\.com)$")
ZERO = "0" * 40

# Template files allowed under directories that otherwise hold private-instance data.
_ALLOWED_PRIVATE_AREA_FILES = re.compile(
    r"^(work|projects|personal|runbooks)/README\.md$"
    r"|^personal/vaults/(README\.md|delinea\.yaml)$"
    r"|^runbooks/operator-intents\.md$"
    r"|^_runtime/README\.md$"
    r"|^_runtime/schemas/[^/]+$"
    r"|^_runtime/[^/]+/(\.gitignore|README\.md)$"
)
_PRIVATE_AREAS = re.compile(r"^(work|projects|personal|runbooks|_runtime)/")
_ALWAYS_FORBIDDEN = re.compile(
    r"^(home-lab|infra|side-gigs|clients|personal-projects|ideas|_tools/ingest|\.aikb-config\.d)/"
    r"|(^|/)\.env(\..*)?$"
    r"|\.(bundle|db|sqlite|sqlite3|db-wal|db-shm|ndjson)$"
)


# Template files whose every version needs approval by blob hash (see docstring).
_PROTECTED = re.compile(r"^(_index\.md|_state\.yaml|_pending_approvals\.md|infra/README\.md|infra/runbooks/operator-intents\.md)$")
_BINARY_EXT = re.compile(
    r"\.(png|jpe?g|gif|webp|bmp|ico|tiff?|heic|pdf|zip|gz|tgz|bz2|xz|7z|rar|tar|jar|"
    r"docx?|xlsx?|pptx?|odt|ods|key|numbers|pages|mp[34]|mov|m4a|wav|webm|woff2?|ttf|otf|"
    r"pyc|so|dylib|dll|exe|bin|pkl|npy|parquet)$", re.I)


def is_binary(path: str, body: bytes) -> bool:
    if _BINARY_EXT.search(path) or b"\0" in body[:8192]:
        return True
    try:
        body.decode("utf-8")
    except UnicodeDecodeError:
        return True  # e.g. a PDF or archive whose first 8 KB happen to have no NUL
    return False


def is_forbidden_path(path: str) -> bool:
    if _PROTECTED.search(path):
        return False
    if _ALWAYS_FORBIDDEN.search(path):
        return True
    return bool(_PRIVATE_AREAS.search(path)) and not _ALLOWED_PRIVATE_AREA_FILES.search(path)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def load_rules(path: str | None) -> list[re.Pattern]:
    if path:
        text = Path(os.path.expanduser(path)).read_text(encoding="utf-8")
    elif os.environ.get("PUBLIC_DENYLIST_B64"):
        try:
            text = base64.b64decode(os.environ["PUBLIC_DENYLIST_B64"], validate=False).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            raise SystemExit("[leak-scan] PUBLIC_DENYLIST_B64 is not valid base64 UTF-8 (value not shown)") from None
    else:
        text = os.environ.get("PUBLIC_DENYLIST_REGEX", "")
    rules = []
    for n, line in enumerate((l.strip() for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")), 1):
        try:
            rules.append(re.compile(line, re.I))
        except re.error:
            raise SystemExit(f"[leak-scan] denylist rule {n} is not a valid regex (pattern not shown)") from None
    return rules


def load_approved() -> set[str]:
    if not APPROVED_BLOBS.exists():
        return set()
    return {l.split()[0] for l in APPROVED_BLOBS.read_text().splitlines() if l.strip() and not l.startswith("#")}


def select_commits(rev_range: str | None, all_from: str | None) -> list[str]:
    if all_from:
        return git("rev-list", all_from).split()
    base, _, head = rev_range.partition("..")
    if base in ("", ZERO):
        return git("rev-list", head).split()
    return git("rev-list", f"{base}..{head}").split()


def changed_blobs(sha: str) -> list[tuple[str, str]]:
    """(blob, path) for every file version this commit adds or modifies, vs every parent."""
    out = subprocess.run(
        ["git", "diff-tree", "-r", "-m", "--root", "--no-renames", "--no-commit-id", "-z", sha],
        capture_output=True, check=True,
    ).stdout.decode("utf-8", "replace").split("\0")
    blobs = []
    i = 0
    while i + 1 < len(out):
        meta, path = out[i], out[i + 1]
        i += 2
        fields = meta.lstrip(":").split()
        if len(fields) >= 5 and fields[4][0] in "AMT" and fields[3] != ZERO and fields[1] != "160000":
            blobs.append((fields[3], path))
    return blobs


def read_blobs(hashes: list[str]) -> dict[str, bytes]:
    if not hashes:
        return {}
    proc = subprocess.run(["git", "cat-file", "--batch"], input="\n".join(hashes).encode() + b"\n",
                          capture_output=True, check=True)
    data, out, pos = proc.stdout, {}, 0
    for h in hashes:
        nl = data.index(b"\n", pos)
        header = data[pos:nl].split()
        size = int(header[2])
        out[h] = data[nl + 1: nl + 1 + size]
        pos = nl + 1 + size + 1
    return out


def scan(commits: list[str], rules: list[re.Pattern]) -> list[str]:
    problems: list[str] = []
    approved = load_approved()
    per_commit = {sha: changed_blobs(sha) for sha in commits}
    contents = read_blobs(sorted({b for blobs in per_commit.values() for b, _ in blobs}))
    seen: set[str] = set()
    for sha in commits:
        short = sha[:8]
        ae, ce, msg = git("show", "-s", "--format=%ae%n%ce%n%B", sha).split("\n", 2)
        for label, email in (("author", ae), ("committer", ce)):
            if not ALLOWED_EMAIL.search(email):
                problems.append(f"{short}: {label} email is not a GitHub noreply address")
        problems += [f"{short}: commit message matches rule {i}" for i, r in enumerate(rules, 1) if r.search(msg)]
        for blob, path in per_commit[sha]:
            path_hits = [i for i, r in enumerate(rules, 1) if r.search(path)]
            # Never print a path that is itself private: the log is public.
            shown = f"<path redacted, blob {blob[:12]}>" if path_hits else path
            problems += [f"{short} {shown}: path matches rule {i}" for i in path_hits]
            if is_forbidden_path(path):
                problems.append(f"{short} {shown}: private-instance path in the public template")
            if _PROTECTED.search(path) and blob not in approved:
                problems.append(f"{short} {shown}: instance-state file version {blob[:12]} not in approved-blobs.txt")
            body = contents[blob]
            # Binary status depends on the path (extension), so check it for every
            # (blob, path) pair: the same bytes may arrive first as .txt, then as .pdf.
            if is_binary(path, body):
                if blob not in approved:
                    problems.append(f"{short} {shown}: binary blob {blob[:12]} not in approved-blobs.txt")
                continue
            if blob in seen:
                continue  # content already scanned under another path
            seen.add(blob)
            text = body.decode("utf-8", "replace")
            problems += [f"{short} {shown}: content matches rule {i}" for i, r in enumerate(rules, 1) if r.search(text)]
    return sorted(set(problems))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--range", help="BASE..HEAD (BASE may be empty or all zeros for 'everything reachable')")
    g.add_argument("--all", dest="all_from", metavar="REF", help="scan every commit reachable from REF")
    ap.add_argument("--patterns", help="private denylist file (else $PUBLIC_DENYLIST_B64 / $PUBLIC_DENYLIST_REGEX)")
    ap.add_argument("--require-denylist", action="store_true", help="fail if no denylist is supplied")
    a = ap.parse_args()
    rules = load_rules(a.patterns)
    if not rules:
        if a.require_denylist:
            print("[leak-scan] no private denylist supplied, and this run requires one")
            return 2
        print("[leak-scan] no private denylist supplied: running email, path and binary checks only")
    commits = select_commits(a.range, a.all_from)
    problems = scan(commits, rules)
    if problems:
        print("[leak-scan] FAILED:\n  " + "\n  ".join(problems))
        return 1
    print(f"[leak-scan] clean: {len(commits)} commits, {len(rules)} denylist rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
