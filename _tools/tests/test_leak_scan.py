"""Contract tests for _tools/validation/leak_scan.py, run against throwaway repos."""
from __future__ import annotations

import base64
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCANNER = Path(__file__).resolve().parents[2] / "_tools" / "validation" / "leak_scan.py"
NOREPLY = "1+someone@users.noreply.github.com"
DENY = "secret-host-[0-9]+\ncorp\\.example\\.org\n"


def sh(repo: Path, *args: str, email: str = NOREPLY) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": email,
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": email}
    return subprocess.run(["git", *args], cwd=repo, env=env, capture_output=True, text=True, check=True).stdout


def commit(repo: Path, files: dict[str, bytes | str | None], msg: str = "change", email: str = NOREPLY) -> str:
    for name, body in files.items():
        p = repo / name
        if body is None:
            sh(repo, "rm", "-q", name)
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body if isinstance(body, bytes) else body.encode())
        sh(repo, "add", name)
    sh(repo, "commit", "-q", "-m", msg, email=email)
    return sh(repo, "rev-parse", "HEAD").strip()


def scan(repo: Path, *args: str, deny: str | None = DENY) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("PUBLIC_DENYLIST")}
    if deny is not None:
        env["PUBLIC_DENYLIST_B64"] = base64.b64encode(deny.encode()).decode()
    return subprocess.run([sys.executable, str(SCANNER), *args], cwd=repo, env=env, capture_output=True, text=True)


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    sh(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, {"README.md": "template\n"}, "init")
    return tmp_path


def test_clean_range_passes(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"docs/guide.md": "nothing private here\n"})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert r.returncode == 0, r.stdout


def test_denylisted_content_added_then_deleted_is_caught(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"docs/notes.md": "ssh to secret-host-42\n"})
    commit(repo, {"docs/notes.md": None})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert r.returncode == 1 and "docs/notes.md: content matches rule 1" in r.stdout
    assert "secret-host" not in r.stdout  # never echo the match


def test_private_path_added_then_deleted_is_caught(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"clients/acme/servers.md": "x\n"})
    commit(repo, {"clients/acme/servers.md": None})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert "clients/acme/servers.md: private-instance path" in r.stdout


@pytest.mark.parametrize("path,bad", [
    ("_runtime/dreams/2026-01-01.md", True),
    ("_runtime/telemetry/search.jsonl", True),
    ("work/acme-infra.md", True),
    ("work/README.md", False),
    ("_runtime/schemas/runtime-event.schema.json", False),
    ("_runtime/events/.gitignore", False),
])
def test_runtime_and_private_areas_are_allowlisted(repo, path, bad):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {path: "x\n"})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert (r.returncode == 1) == bad, r.stdout


def test_quoted_filename_is_still_scanned(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"docs/café notes.md": "corp.example.org\n"})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert "content matches rule 2" in r.stdout


def test_merge_commit_content_is_scanned(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    sh(repo, "checkout", "-q", "-b", "side")
    commit(repo, {"a.md": "a\n"})
    sh(repo, "checkout", "-q", "main")
    commit(repo, {"b.md": "b\n"})
    sh(repo, "merge", "-q", "--no-ff", "--no-commit", "side")
    (repo / "evil.md").write_text("secret-host-7\n")
    sh(repo, "add", "evil.md")
    sh(repo, "commit", "-q", "-m", "merge")
    r = scan(repo, "--range", f"{base}..HEAD")
    assert "evil.md: content matches rule 1" in r.stdout


def test_personal_email_is_caught(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"x.md": "x\n"}, email="someone@gmail.com")
    r = scan(repo, "--range", f"{base}..HEAD")
    assert "author email is not a GitHub noreply address" in r.stdout


def test_unapproved_binary_is_caught(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"img/shot.png": b"\x89PNG\r\n\x1a\n\0\0\0data"})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert "img/shot.png: binary blob" in r.stdout


def test_nul_free_binary_needs_approval(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"docs/report.pdf": b"%PDF-1.4\n" + bytes(range(0x80, 0x100)) * 4})
    commit(repo, {"docs/notes.txt": b"caf\xe9 latin-1 text\n"})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert "docs/report.pdf: binary blob" in r.stdout
    assert "docs/notes.txt: binary blob" in r.stdout


def test_same_bytes_as_binary_extension_need_approval(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"a.txt": "%PDF-1.4 ascii only\n", "z.pdf": "%PDF-1.4 ascii only\n"})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert "z.pdf: binary blob" in r.stdout


def test_denylisted_path_is_redacted(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"docs/secret-host-9.md": "x\n"})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert "path matches rule 1" in r.stdout and "<path redacted" in r.stdout
    assert "secret-host" not in r.stdout


@pytest.mark.parametrize("path", ["_index.md", "_state.yaml", "_pending_approvals.md"])
def test_instance_state_files_need_approval(repo, path):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {path: "my private status\n"})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert f"{path}: instance-state file version" in r.stdout


def test_infra_folder_is_private(repo):
    base = sh(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"infra/internal-host.md": "x\n"})
    r = scan(repo, "--range", f"{base}..HEAD")
    assert "infra/internal-host.md: private-instance path" in r.stdout


def test_zero_base_scans_everything(repo):
    commit(repo, {"docs/x.md": "secret-host-1\n"})
    r = scan(repo, "--range", f"{'0' * 40}..HEAD")
    assert r.returncode == 1


def test_bad_regex_never_prints_the_pattern(repo):
    r = scan(repo, "--all", "HEAD", deny="ok\nprivate-(unclosed\n")
    assert r.returncode != 0 and "rule 2" in (r.stdout + r.stderr) and "unclosed" not in (r.stdout + r.stderr)


def test_require_denylist(repo):
    assert scan(repo, "--all", "HEAD", "--require-denylist", deny=None).returncode == 2
    assert scan(repo, "--all", "HEAD", deny=None).returncode == 0
