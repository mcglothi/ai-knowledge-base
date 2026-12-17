"""Exercise the public starter without configuring the developer's machine."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif((ROOT / ".aikb-config.d").exists(), reason="personalized copy")


def test_empty_state():
    state = yaml.safe_load((ROOT / "_state.yaml").read_text())
    for field in ("pending", "ssl_certs", "open_incidents", "recently_changed"):
        assert state[field] == []
    assert not (ROOT / "personal/profile.md").exists()
    assert not (ROOT / "personal/dev-environment").exists()
    assert not list((ROOT / "_runtime/events").glob("*.ndjson"))
    assert not list((ROOT / "_runtime/candidates").glob("*.yaml"))
    assert not yaml.safe_load((ROOT / "personal/vaults/delinea.yaml").read_text())["secrets"]
    assert "*(no open items)*" in (ROOT / "_index.md").read_text()
    approvals = (ROOT / "_pending_approvals.md").read_text().split("## Instructions")[0]
    assert len([line for line in approvals.splitlines() if line.startswith("|")]) == 2


def test_clean_install_and_rerun(tmp_path):
    root = tmp_path / "instance"
    root.mkdir()
    for directory in ("_agents", "example", "_templates"):
        shutil.copytree(ROOT / directory, root / directory)
    for name in ("_index.md", "install.py", "AGENTS.md"):
        shutil.copy(ROOT / name, root)
    config = tmp_path / "config.json"
    config.write_text(json.dumps(dict(github_username="sample-user", repo_name="notes",
                                      hostname="sample-device", tools=["ChatGPT (web)"],
                                      local_path=str(root), commit=False)))
    env = dict(os.environ, HOME=str(tmp_path), GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="file", PIP_NO_INDEX="1", AIKB_ROOT=str(root))
    subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)

    def install():
        subprocess.run([sys.executable, "install.py", "--non-interactive", "--config", str(config)],
                       cwd=root, env=env, check=True, timeout=30, capture_output=True)

    install()
    profile = root / "personal/profile.md"
    assert [x for x in profile.read_text().splitlines() if x and not x.startswith("#")] == [
        "**Last Updated:** YYYY-MM-DD",
        "[TODO: Ask the operator before recording anything here. Leave unanswered fields blank.]",
    ]
    devices = root / "personal/dev-environment"
    assert sorted(x.name for x in devices.iterdir()) == ["README.md", "sample-device.md"]
    rows = [x for x in (devices / "README.md").read_text().splitlines() if x.startswith("|")]
    assert rows[2:] == ["| `sample-device` | | | | |"]
    assert (root / ".aikb-config.d/SECRETS_MANAGER").read_text() == "your secrets manager"
    for file in (profile, devices / "README.md", devices / "sample-device.md"):
        file.write_text("Operator supplied this")
    install()
    for file in (profile, devices / "README.md", devices / "sample-device.md"):
        assert file.read_text() == "Operator supplied this"


def test_public_template_cannot_be_personalized(tmp_path):
    root = tmp_path / "public-copy"
    root.mkdir()
    for name in ("install.py", "install_legacy.sh"):
        shutil.copy(ROOT / name, root)
    env = dict(os.environ, HOME=str(tmp_path), GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="file", PIP_NO_INDEX="1")
    subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/mcglothi/ai-knowledge-base.git"],
                   cwd=root, env=env, check=True)
    for cmd in ([sys.executable, "install.py", "--non-interactive", "--defaults"],
                ["bash", "install_legacy.sh"]):
        proc = subprocess.run(cmd, cwd=root, env=env, input="", text=True, capture_output=True, timeout=30)
        assert proc.returncode != 0
        assert "public template" in (proc.stdout + proc.stderr).lower()
        assert not (root / ".aikb-config.d").exists()
        assert not (root / "personal").exists()
