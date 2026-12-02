"""End-to-end tests for sync.sh against throwaway upstream/instance repos.

Each test builds:
  U  - a stand-in for the public template (a clone of this checkout's HEAD), plus
       one new upstream commit made from the working tree under test;
  D  - a private instance created from U's first commit, with .aikb-config.d/.
The instance's upstream URL stays the real template URL; a repo-local
url.<U>.insteadOf rewrite points it at U, so nothing touches the network.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2]
TEMPLATE_URL = "https://github.com/mcglothi/ai-knowledge-base.git"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@users.noreply.github.com",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@users.noreply.github.com",
       "GIT_CONFIG_GLOBAL": "/dev/null"}
OLD_SYNC_PATHS = ["AGENTS.md", "_agents", "_templates", "_tools", "docs", "sync.sh",
                  "sync-agents.sh", "install.sh", ".gitignore", ".github/copilot-instructions.md"]

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, capture_output=True, text=True, check=True).stdout


def sync(d: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", "./sync.sh", *args], cwd=d, env=ENV, capture_output=True, text=True)


def state(d: Path) -> dict:
    return json.loads((d / ".aikb-config.d" / "template-sync-state.json").read_text())


def write_state(d: Path, sha: str, version: int | None = None) -> None:
    s = {"last_checked_utc": "2026-01-01T00:00:00Z", "last_seen_upstream_sha": sha,
         "last_applied_upstream_sha": sha, "check_interval_days": 7}
    if version is not None:
        s["framework_paths_version"] = version
    (d / ".aikb-config.d" / "template-sync-state.json").write_text(json.dumps(s))


@pytest.fixture()
def repos(tmp_path: Path):
    u, d = tmp_path / "U", tmp_path / "D"
    git(tmp_path, "clone", "-q", "--no-local", str(SRC), str(u))
    git(u, "checkout", "-q", "-B", "main")
    base = git(u, "rev-parse", "HEAD").strip()
    git(tmp_path, "clone", "-q", str(u), str(d))
    git(d, "remote", "remove", "origin")
    cfg = d / ".aikb-config.d"
    cfg.mkdir()
    for k, v in {"GITHUB_USERNAME": "alice", "REPO_NAME": "my-aikb", "OS": "macOS",
                 "SECRETS_MANAGER": "None", "LOCAL_PATH": str(d)}.items():
        (cfg / k).write_text(v + "\n")
    (d / "_pending_approvals.md").write_text("my approvals\n")
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "instance")
    git(d, "config", f"url.{u}.insteadOf", TEMPLATE_URL)
    write_state(d, base)
    # New upstream commit: the tree under test, plus a change that a post-sync note keys on.
    for item in SRC.iterdir():
        if item.name == ".git":
            continue
        dest = u / item.name
        if dest.is_dir() and not dest.is_symlink():
            shutil.rmtree(dest)
        elif dest.exists() or dest.is_symlink():
            dest.unlink()
        if item.is_dir():
            shutil.copytree(item, dest, symlinks=True, ignore=shutil.ignore_patterns(".venv", "__pycache__", "*.db*"))
        else:
            shutil.copy2(item, dest)
    with open(u / "_tools" / "aikb-search" / "README.md", "a") as f:
        f.write("\n<!-- touched by test -->\n")
    with open(u / "install.py", "a") as f:  # a newly managed path that upstream changed
        f.write("\n# touched by test\n")
    git(u, "add", "-A")
    git(u, "commit", "-q", "-m", "upstream change")
    return u, d, base


def install_new_sync(d: Path) -> None:
    shutil.copy2(SRC / "sync.sh", d / "sync.sh")
    if git(d, "status", "--porcelain", "--", "sync.sh").strip():
        git(d, "commit", "-q", "-am", "new sync.sh")


def simulate_old_sync(u: Path, d: Path) -> str:
    """An older sync.sh: applies its own path list and advances the state."""
    git(d, "remote", "add", "upstream", TEMPLATE_URL)
    git(d, "remote", "set-url", "--push", "upstream", "no_push")
    git(d, "fetch", "-q", "upstream")
    git(d, "checkout", "upstream/main", "--", *OLD_SYNC_PATHS)
    git(d, "commit", "-q", "-am", "old sync")
    new = git(u, "rev-parse", "HEAD").strip()
    write_state(d, new)
    return new


def test_apply_syncs_new_paths_and_keeps_instance_state(repos):
    u, d, _ = repos
    install_new_sync(d)
    r = sync(d, "--yes")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Post-sync steps required" in r.stdout and "indexer.py --force" in r.stdout
    assert (d / "_pending_approvals.md").read_text() == "my approvals\n"
    assert git(d, "remote", "get-url", "--push", "upstream").strip() == "no_push"
    for path in ("install.py", "CLAUDE.md", "_runtime/schemas"):
        assert git(d, "diff", "--stat", "upstream/main", "--", path).strip() == "", path
    assert "alice/my-aikb" in (d / "AGENTS.md").read_text()
    assert state(d)["framework_paths_version"] == 2


def test_check_mode_adds_fetch_only_upstream_and_keeps_version(repos):
    u, d, _ = repos
    install_new_sync(d)
    r = sync(d, "--check")
    assert r.returncode == 0, r.stdout + r.stderr
    assert git(d, "remote", "get-url", "--push", "upstream").strip() == "no_push"
    assert "install.py" in r.stdout
    assert state(d).get("framework_paths_version", 1) == 1


def test_bootstrap_replaces_stale_template_copy(repos):
    u, d, _ = repos
    simulate_old_sync(u, d)
    assert git(d, "diff", "--stat", "upstream/main", "--", "install.py").strip()
    r = sync(d, "--yes")
    assert r.returncode == 0, r.stdout + r.stderr
    assert git(d, "diff", "--stat", "upstream/main", "--", "install.py").strip() == ""
    assert state(d)["framework_paths_version"] == 2
    assert "already up to date" in sync(d, "--yes").stdout


def test_bootstrap_refuses_to_discard_local_edit(repos):
    u, d, _ = repos
    with open(d / "install.py", "a") as f:
        f.write("# my local tweak\n")
    git(d, "commit", "-q", "-am", "tweak")
    simulate_old_sync(u, d)
    r = sync(d, "--yes")
    assert r.returncode == 1 and "Refusing to discard local work" in r.stdout + r.stderr
    assert "# my local tweak" in (d / "install.py").read_text()


def test_untracked_file_is_never_overwritten(repos):
    u, d, _ = repos
    simulate_old_sync(u, d)
    git(d, "rm", "-q", "--cached", "install.py")
    git(d, "commit", "-q", "-m", "untrack")
    with open(d / "install.py", "a") as f:
        f.write("# untracked notes\n")
    r = sync(d, "--yes")
    assert r.returncode == 1 and "CANNOT be recovered" in r.stdout + r.stderr
    assert (d / "install.py").read_text().endswith("# untracked notes\n")
