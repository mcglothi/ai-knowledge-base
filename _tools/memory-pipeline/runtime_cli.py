#!/usr/bin/env python3
"""Operator-facing runtime memory CLI for capture and status."""

from __future__ import annotations

import argparse
import json
import re
import socket
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.dont_write_bytecode = True

import ingest_runtime


ROOT = Path(__file__).resolve().parents[2]
EVENTS_DIR = ROOT / "_runtime" / "events"
CANDIDATES_DIR = ROOT / "_runtime" / "candidates"
QUEUE_FILE = ROOT / "_runtime" / "promotion-queue.md"
ACTIVE_FILE = ROOT / "_agents" / "active.md"
PENDING_APPROVALS_FILE = ROOT / "_pending_approvals.md"
HUD_STATE_DIR = ROOT / "_runtime" / "session-hud"
TEMPLATE_SYNC_STATE_FILE = ROOT / ".aikb-config.d" / "template-sync-state.json"
TEMPLATE_SYNC_SCRIPT = ROOT / "sync.sh"
IM_DIR = ROOT / "_runtime" / "im"
IM_INBOX_DIR = IM_DIR / "inbox"
IM_ARCHIVE_DIR = IM_DIR / "archive"
IM_SENT_DIR = IM_DIR / "sent"
IM_STATE_DIR = IM_DIR / "state"
IDEAS_DIR = ROOT / "ideas"
IDEAS_INBOX_DIR = IDEAS_DIR / "inbox"
IDEAS_FOLLOWUP_DIR = IDEAS_DIR / "follow-up"

STATUS_RE = re.compile(r"\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|")
CANDIDATE_ID_RE = re.compile(r"^\s*-\s+id:\s+(\S+)\s*$")
TABLE_ROW_RE = re.compile(r"^\|")
SEPARATOR_RE = re.compile(r"^\|[-\s|]+\|$")
ALIGNMENT_CELL_RE = re.compile(r"^:?-{3,}:?$")
LAST_WRITE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\s+[A-Z]{2,4}$")
OPEN_APPROVAL_STATUSES = {"pending", "requested", "needs-review", "awaiting-review", "awaiting-approval"}

IM_SEVERITIES = ("info", "warn", "blocker", "review", "request")

AGENT_ALIASES: dict[str, str] = {
    # Keep this intentionally small and stable; add aliases as you standardize names.
    "codex": "Codex CLI",
    "codex cli": "Codex CLI",
    "gpt": "Codex CLI",
    "claude": "Claude Code",
    "claude code": "Claude Code",
    "gemini": "Gemini CLI",
    "gemini cli": "Gemini CLI",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    capture = subparsers.add_parser("capture", help="Capture one runtime event.")
    capture.add_argument("--agent", required=True)
    capture.add_argument("--session-id", required=True)
    capture.add_argument("--type", required=True, choices=sorted(ingest_runtime.EVENT_TYPES))
    capture.add_argument("--project", required=True)
    capture.add_argument("--summary", required=True)
    capture.add_argument("--rejected", help="What was tried or considered and ruled out, and why")
    capture.add_argument("--assumptions", help="Things true right now that won't be obvious from the code")
    capture.add_argument("--invariants", help="Temporary states: things intentionally broken/incomplete until X")
    capture.add_argument("--next-step", help="The exact next action when this work resumes")
    capture.add_argument("--evidence", action="append", default=[])
    capture.add_argument(
        "--sensitivity", default="normal", choices=sorted(ingest_runtime.SENSITIVITY)
    )
    capture.add_argument(
        "--promote-hint", default="candidate", choices=sorted(ingest_runtime.PROMOTE_HINT)
    )
    capture.add_argument("--date", help="Override date for output file (YYYY-MM-DD)")

    status = subparsers.add_parser("status", help="Summarize runtime memory state.")
    status.add_argument("--limit", type=int, default=3, help="How many recent rows to show per section.")

    hud = subparsers.add_parser("hud", help="Show the lightweight session HUD.")
    hud.add_argument("--limit", type=int, default=3, help="How many recent rows to show per section.")

    template_sync = subparsers.add_parser(
        "template-sync",
        help="Show template update state and optionally run a safe check-only sync probe.",
    )
    template_sync.add_argument(
        "--auto-check",
        action="store_true",
        help="Run ./sync.sh --check only when the saved check window is stale or missing.",
    )
    template_sync.add_argument(
        "--force-check",
        action="store_true",
        help="Run ./sync.sh --check immediately, even if the saved check window is still fresh.",
    )
    template_sync.add_argument(
        "--set-interval",
        type=int,
        metavar="DAYS",
        help="Update the saved template-check cadence in days (for example: 3, 7, 14).",
    )

    subparsers.add_parser(
        "doctor",
        help="Validate the AIKB installation and print an integration matrix.",
    )

    check_repo = subparsers.add_parser(
        "check-repo",
        help="Check a git repo for active AIKB claims and crash-recovery signals.",
    )
    check_repo.add_argument("--path", default=".", help="Path inside the repo to inspect.")

    claim_session = subparsers.add_parser(
        "claim-session",
        help="Create or update this agent's active-session repo/scope claim.",
    )
    claim_session.add_argument("--agent", required=True)
    claim_session.add_argument("--repo", required=True, help="Claimed repo name or AIKB.")
    claim_session.add_argument("--scope", required=True, help="Claimed scope/path glob.")
    claim_session.add_argument("--task", required=True, help="Brief task description.")
    claim_session.add_argument("--mode", default="local")
    claim_session.add_argument("--host", default=socket.gethostname())
    claim_session.add_argument("--timestamp", default="")

    release_session = subparsers.add_parser(
        "release-session",
        help="Remove this agent's active-session claim row.",
    )
    release_session.add_argument("--agent", required=True)
    release_session.add_argument("--host", default=socket.gethostname())

    prompt = subparsers.add_parser("prompt", help="Render a compact one-line prompt/status segment.")
    prompt.add_argument("--max-task", type=int, default=24, help="Max task length in prompt output.")

    closeout = subparsers.add_parser("closeout", help="Capture a structured session closeout event.")
    closeout.add_argument("--agent", default="codex")
    closeout.add_argument("--session-id", default="")
    closeout.add_argument("--project", default="", help="Override project label/path for the closeout event.")
    closeout.add_argument("--phrase", default="", help="Optional operator phrase that triggered closeout.")
    closeout.add_argument("--note", default="", help="Optional freeform note for the closeout summary.")
    closeout.add_argument("--limit", type=int, default=3, help="How many recent rows to sample for context.")
    closeout.add_argument("--dry-run", action="store_true", help="Print the event payload without writing it.")

    focus = subparsers.add_parser("focus", help="Set or inspect the HUD focus state.")
    focus_subparsers = focus.add_subparsers(dest="focus_command", required=True)

    focus_set = focus_subparsers.add_parser("set", help="Set the current objective and next verification step.")
    focus_set.add_argument("--task", required=True, help="Short description of the current objective.")
    focus_set.add_argument("--verify", default="", help="Next verification step to surface in the HUD.")
    focus_set.add_argument("--note", default="", help="Optional note to show in the HUD.")
    focus_set.add_argument("--session-key", default="", help="Override HUD state key (defaults to hostname).")

    focus_show = focus_subparsers.add_parser("show", help="Show the current focus state.")
    focus_show.add_argument("--session-key", default="", help="Override HUD state key (defaults to hostname).")

    focus_clear = focus_subparsers.add_parser("clear", help="Clear the current focus state.")
    focus_clear.add_argument("--session-key", default="", help="Override HUD state key (defaults to hostname).")

    wakeup = subparsers.add_parser(
        "wake-up",
        help="Print a compact session-start briefing from _state.yaml + _index.md + recent events.",
    )
    wakeup.add_argument("--max-pending", type=int, default=6, help="Max pending items to show.")
    wakeup.add_argument("--max-inprogress", type=int, default=5, help="Max in-progress index rows to show.")
    wakeup.add_argument("--agent", default="", help="Agent display name — if set, checks IM inbox for unread messages (open ideas are always shown).")

    idea = subparsers.add_parser(
        "idea",
        help="Capture quick ideas into the ideas inbox.",
    )
    idea_subparsers = idea.add_subparsers(dest="idea_command", required=True)

    idea_add = idea_subparsers.add_parser("add", help="Add one quick note to the ideas inbox.")
    idea_add.add_argument("--source", required=True, help="Capture source such as telegram, signal, discord, sms.")
    idea_add.add_argument("--sender", default="", help="Optional sender or account name.")
    idea_add.add_argument("--title", default="", help="Optional short title. Defaults to the first line of text.")
    idea_add.add_argument("--text", required=True, help="Idea text to store.")
    idea_add.add_argument("--tag", action="append", default=[], help="Optional tag. Repeat for multiple tags.")
    idea_add.add_argument("--origin-url", default="", help="Optional source URL or message permalink.")
    idea_add.add_argument("--conversation-id", default="", help="Optional thread, chat, or message identifier.")
    idea_add.add_argument("--date", help="Override date for output file (YYYY-MM-DD).")

    idea_triage = idea_subparsers.add_parser(
        "triage",
        help="Mark an idea note handled so it no longer looks open.",
    )
    idea_triage.add_argument("--path", required=True, help="Path to the idea note markdown file.")
    idea_triage.add_argument(
        "--status",
        required=True,
        choices=("closed", "follow-up", "promoted"),
        help="New idea status to record in the note frontmatter.",
    )
    idea_triage.add_argument("--by", default="", help="Optional triager name for audit context.")
    idea_triage.add_argument("--note", default="", help="Optional note to store in the frontmatter.")

    idea_list = idea_subparsers.add_parser("list", help="List idea notes (open by default). Read-only.")
    idea_list.add_argument("--status", default="open", help="Filter by status: open, closed, follow-up, promoted, or all.")
    idea_list.add_argument("--limit", type=int, default=20, help="Max notes to show (0 = all).")
    idea_list.add_argument("--json", action="store_true", help="Output JSON records.")

    im = subparsers.add_parser(
        "im",
        help="Cross-agent instant message inbox + archive helpers (file-based).",
    )
    im_subparsers = im.add_subparsers(dest="im_command", required=True)

    im_send = im_subparsers.add_parser("send", help="Send a message to an agent inbox.")
    im_send.add_argument("--from", dest="from_agent", required=True, help="Sender display name.")
    im_send.add_argument("--to", dest="to_agent", required=True, help="Recipient display name.")
    im_send.add_argument("--summary", required=True, help="1-line subject/summary.")
    im_send.add_argument("--body", default="", help="Optional freeform body.")
    im_send.add_argument("--severity", default="info", choices=IM_SEVERITIES)
    im_send.add_argument("--repo", default="", help="Optional repo context (e.g. AIKB).")
    im_send.add_argument("--scope", default="", help="Optional scope/path context.")
    im_send.add_argument("--thread-id", default="", help="Optional thread identifier.")
    im_send.add_argument("--reply-to", default="", help="Optional message id being replied to.")
    im_send.add_argument("--cc", action="append", default=[], help="Optional CC recipients (repeatable).")
    im_send.add_argument(
        "--deliver-cc",
        action="store_true",
        help="Also deliver copies of the message to each CC recipient inbox.",
    )
    im_send.add_argument("--link", action="append", default=[], help="Optional related links/paths (repeatable).")
    im_send.add_argument("--id", default="", help="Optional message id override (defaults to UUID).")
    im_send.add_argument(
        "--mirror-sent",
        action="store_true",
        help="Also append a copy to the sender's sent mailbox.",
    )

    im_peek = im_subparsers.add_parser("peek", help="Peek an agent inbox.")
    im_peek.add_argument("--agent", required=True, help="Inbox owner display name.")
    im_peek.add_argument("--limit", type=int, default=20, help="How many messages to show.")
    im_peek.add_argument(
        "--new",
        action="store_true",
        help="Show only unacked messages for this agent (uses state/<agent>.json).",
    )
    im_peek.add_argument(
        "--mark-seen",
        action="store_true",
        help="Update last_seen_ts_utc in state after peeking.",
    )
    im_peek.add_argument(
        "--include-broadcast",
        action="store_true",
        help="Also include messages sent to the shared 'broadcast' inbox.",
    )
    im_peek.add_argument(
        "--json",
        action="store_true",
        help="Print raw NDJSON lines instead of formatted output.",
    )

    im_ack = im_subparsers.add_parser("ack", help="Mark message(s) as read in state (does not archive).")
    im_ack.add_argument("--agent", required=True, help="Inbox owner display name.")
    im_ack.add_argument("--id", action="append", default=[], help="Message id to ack (repeatable).")
    im_ack.add_argument("--all", action="store_true", help="Ack all message ids currently in inbox.")
    im_ack.add_argument(
        "--include-broadcast",
        action="store_true",
        help="With --all, also ack message ids from the shared broadcast inbox.",
    )

    im_archive = im_subparsers.add_parser("archive", help="Move message(s) from inbox to archive.")
    im_archive.add_argument("--agent", required=True, help="Inbox owner display name.")
    im_archive.add_argument("--id", action="append", default=[], help="Message id to archive (repeatable).")
    im_archive.add_argument("--all-acked", action="store_true", help="Archive all acked messages.")

    im_interpret = im_subparsers.add_parser(
        "interpret",
        help="Parse fuzzy operator text into an IM intent payload (does not send).",
    )
    im_interpret.add_argument("--text", required=True, help="Operator text to interpret.")
    im_interpret.add_argument(
        "--default-from",
        default="Codex CLI",
        help="Default sender name when not specified elsewhere.",
    )

    im_route = im_subparsers.add_parser(
        "route",
        help="Parse fuzzy operator text and (optionally) send when intent is confident.",
    )
    im_route.add_argument("--text", required=True, help="Operator text to interpret.")
    im_route.add_argument("--from", dest="from_agent", default="Codex CLI", help="Sender display name.")
    im_route.add_argument("--severity", default="info", choices=IM_SEVERITIES)
    im_route.add_argument("--repo", default="", help="Optional repo context (e.g. AIKB).")
    im_route.add_argument("--scope", default="", help="Optional scope/path context.")
    im_route.add_argument(
        "--send",
        action="store_true",
        help="If a message intent is confident and body exists, deliver to inbox.",
    )
    im_route.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the resolved payload that would be sent (never writes).",
    )

    im_gc = im_subparsers.add_parser(
        "gc",
        help="Apply retention policies: archive old messages and cap inbox sizes.",
    )
    im_gc.add_argument("--agent", default="", help="Only GC this agent inbox (default: all inboxes).")
    im_gc.add_argument(
        "--max-inbox",
        type=int,
        default=50,
        help="Keep at most this many newest messages in each inbox.",
    )
    im_gc.add_argument(
        "--max-age-days",
        type=int,
        default=14,
        help="Archive messages older than this many days.",
    )

    return parser.parse_args()


def latest_matching(directory: Path, pattern: str) -> Path | None:
    matches = sorted(path for path in directory.glob(pattern) if path.is_file())
    return matches[-1] if matches else None


def count_events(path: Path | None) -> int:
    if not path or not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def recent_event_summaries(path: Path | None, limit: int) -> list[str]:
    if not path or not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        rows.append(
            f"{event.get('type', 'event')}: {event.get('summary', '').strip()} [{event.get('project', 'unknown')}]"
        )
    return rows[-limit:]


def count_candidates(path: Path | None) -> int:
    if not path or not path.exists():
        return 0
    return sum(
        1 for line in path.read_text(encoding="utf-8").splitlines() if CANDIDATE_ID_RE.match(line)
    )


def parse_queue() -> tuple[Counter[str], list[str]]:
    if not QUEUE_FILE.exists():
        return Counter(), []

    statuses: Counter[str] = Counter()
    rows: list[str] = []
    for line in QUEUE_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not TABLE_ROW_RE.match(stripped) or SEPARATOR_RE.match(stripped):
            continue
        if "Candidate ID" in stripped or "Reorg ID" in stripped:
            continue
        match = STATUS_RE.match(stripped)
        if not match:
            continue
        candidate_id, target, klass, confidence, status, reviewer, notes = [g.strip() for g in match.groups()]
        if not candidate_id.startswith("cand_"):
            continue
        statuses[status or "unknown"] += 1
        note_suffix = f" reviewer={reviewer}" if reviewer else ""
        rows.append(f"{candidate_id} -> {status} ({klass}, {confidence}) {target}{note_suffix}".strip())
    return statuses, rows


def parse_active_sessions(limit: int) -> list[str]:
    if not ACTIVE_FILE.exists():
        return []
    rows: list[str] = []
    in_comment = False
    for line in ACTIVE_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if "<!--" in stripped:
            in_comment = True
        if in_comment:
            if "-->" in stripped:
                in_comment = False
            continue
        if not stripped.startswith("|") or "Agent" in stripped or SEPARATOR_RE.match(stripped):
            continue
        parts = [part.strip() for part in stripped.strip("|").split("|")]
        if len(parts) == 5:
            agent, host, mode, last_write, task = parts
            repo = ""
            scope = ""
        elif len(parts) >= 7:
            agent, host, mode, last_write, repo, scope, task = parts[:7]
        else:
            continue
        if agent.startswith("*(") or "no active sessions" in agent.lower():
            continue
        location = f" repo={repo}" if repo and repo != "—" else ""
        scope_suffix = f" scope={scope}" if scope and scope != "—" else ""
        rows.append(f"{agent} on {host} [{mode}] @ {last_write}{location}{scope_suffix} :: {task}")
    return rows[-limit:]


def parse_active_session_rows() -> list[dict[str, str]]:
    if not ACTIVE_FILE.exists():
        return []
    rows: list[dict[str, str]] = []
    in_comment = False
    for line in ACTIVE_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if "<!--" in stripped:
            in_comment = True
        if in_comment:
            if "-->" in stripped:
                in_comment = False
            continue
        if not stripped.startswith("|") or "Agent" in stripped or SEPARATOR_RE.match(stripped):
            continue
        parts = [part.strip() for part in stripped.strip("|").split("|")]
        if len(parts) == 5:
            agent, host, mode, last_write, task = parts
            repo = ""
            scope = ""
        elif len(parts) >= 7:
            agent, host, mode, last_write, repo, scope, task = parts[:7]
        else:
            continue
        if agent.startswith("*(") or "no active sessions" in agent.lower():
            continue
        rows.append(
            {
                "agent": agent,
                "host": host,
                "mode": mode,
                "last_write": last_write,
                "repo": repo,
                "scope": scope,
                "task": task,
            }
        )
    return rows


def current_timestamp_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def active_table_header(lines: list[str]) -> tuple[int, str] | None:
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("|") and "Agent" in stripped:
            return idx, stripped
    return None


def active_table_separator_index(lines: list[str], header_index: int) -> int | None:
    for idx in range(header_index + 1, len(lines)):
        stripped = lines[idx].strip()
        if SEPARATOR_RE.match(stripped):
            return idx
    return None


def active_table_column_count(header_line: str) -> int:
    return len([part for part in header_line.strip("|").split("|")])


def active_placeholder_row(column_count: int) -> str:
    if column_count <= 0:
        column_count = 5
    cells = ["*(no active sessions)*"] + ["—"] * (column_count - 1)
    return "| " + " | ".join(cells) + " |"


def update_active_last_updated(lines: list[str]) -> list[str]:
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d")
    updated: list[str] = []
    replaced = False
    for line in lines:
        if line.startswith("**Last Updated:**"):
            updated.append(f"**Last Updated:** {stamp}")
            replaced = True
        else:
            updated.append(line)
    return updated if replaced else lines


def active_row_matches(parts: list[str], agent: str, host: str) -> bool:
    if not parts:
        return False
    return len(parts) >= 2 and parts[0] == agent and parts[1] == host


def upsert_active_session(
    agent: str,
    host: str,
    mode: str,
    timestamp: str,
    repo: str,
    scope: str,
    task: str,
) -> None:
    lines = ACTIVE_FILE.read_text(encoding="utf-8").splitlines()
    header_info = active_table_header(lines)
    if not header_info:
        raise SystemExit(f"Could not find active-session table header in {ACTIVE_FILE}")
    header_index, header_line = header_info
    separator_index = active_table_separator_index(lines, header_index)
    if separator_index is None:
        raise SystemExit(f"Could not find active-session table separator in {ACTIVE_FILE}")
    column_count = active_table_column_count(header_line)
    row = f"| {agent} | {host} | {mode} | {timestamp} | {repo} | {scope} | {task} |"

    start = separator_index + 1
    end = start
    while end < len(lines):
        stripped = lines[end].strip()
        if stripped.startswith("|"):
            end += 1
            continue
        break

    new_rows: list[str] = []
    replaced = False
    for line in lines[start:end]:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        parts = [part.strip() for part in stripped.strip("|").split("|")]
        if parts and (parts[0].startswith("*(") or "no active sessions" in parts[0].lower()):
            continue
        if active_row_matches(parts, agent, host):
            if not replaced:
                new_rows.append(row)
                replaced = True
            continue
        new_rows.append(line)
    if not replaced:
        new_rows.append(row)
    if not new_rows:
        new_rows.append(active_placeholder_row(column_count))

    lines = lines[:start] + new_rows + lines[end:]
    ACTIVE_FILE.write_text("\n".join(update_active_last_updated(lines)).rstrip() + "\n", encoding="utf-8")


def release_active_session(agent: str, host: str) -> bool:
    lines = ACTIVE_FILE.read_text(encoding="utf-8").splitlines()
    header_info = active_table_header(lines)
    if not header_info:
        raise SystemExit(f"Could not find active-session table header in {ACTIVE_FILE}")
    header_index, header_line = header_info
    separator_index = active_table_separator_index(lines, header_index)
    if separator_index is None:
        raise SystemExit(f"Could not find active-session table separator in {ACTIVE_FILE}")
    column_count = active_table_column_count(header_line)

    start = separator_index + 1
    end = start
    while end < len(lines):
        stripped = lines[end].strip()
        if stripped.startswith("|"):
            end += 1
            continue
        break

    new_rows: list[str] = []
    removed = False
    for line in lines[start:end]:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        parts = [part.strip() for part in stripped.strip("|").split("|")]
        if parts and (parts[0].startswith("*(") or "no active sessions" in parts[0].lower()):
            continue
        if active_row_matches(parts, agent, host):
            removed = True
            continue
        new_rows.append(line)
    if not new_rows:
        new_rows.append(active_placeholder_row(column_count))
    lines = lines[:start] + new_rows + lines[end:]
    ACTIVE_FILE.write_text("\n".join(update_active_last_updated(lines)).rstrip() + "\n", encoding="utf-8")
    return removed


def parse_pending_approvals(limit: int) -> tuple[Counter[str], list[str]]:
    if not PENDING_APPROVALS_FILE.exists():
        return Counter(), []

    statuses: Counter[str] = Counter()
    rows: list[str] = []
    for line in PENDING_APPROVALS_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not TABLE_ROW_RE.match(stripped) or SEPARATOR_RE.match(stripped):
            continue
        if "Date" in stripped or "Action/Decision" in stripped:
            continue
        parts = [part.strip() for part in stripped.strip("|").split("|")]
        if len(parts) != 6:
            continue
        if all(ALIGNMENT_CELL_RE.fullmatch(part) for part in parts):
            continue
        date, agent, project, action, status, notes = parts
        normalized = status.lower() or "unknown"
        if normalized not in OPEN_APPROVAL_STATUSES:
            continue
        statuses[normalized] += 1
        rows.append(f"{date} {project}: {action} [{status}]")
    return statuses, rows[-limit:]


def git_state() -> dict[str, object]:
    result = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--short", "--branch"],
        check=True,
        capture_output=True,
        text=True,
    )
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    branch = lines[0] if lines else "## unknown"
    changed = lines[1:]
    return {
        "branch": branch,
        "changed_count": len(changed),
        "clean": len(changed) == 0,
        "changed_lines": changed,
    }


def git_context_for_path(path: Path) -> dict[str, str]:
    resolved = path.resolve()
    repo_root = ""
    branch = ""
    try:
        repo_root = subprocess.run(
            ["git", "-C", str(resolved), "rev-parse", "--show-toplevel"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        branch = subprocess.run(
            ["git", "-C", str(resolved), "branch", "--show-current"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except subprocess.CalledProcessError:
        return {"cwd": str(resolved), "repo_root": "", "branch": ""}

    display_cwd = str(resolved)
    if repo_root and display_cwd.startswith(repo_root):
        suffix = display_cwd[len(repo_root):].lstrip("/")
        display_cwd = f"{Path(repo_root).name}/{suffix}" if suffix else Path(repo_root).name

    return {"cwd": display_cwd, "repo_root": repo_root, "branch": branch}


def relative_age_text(path: Path | None) -> str:
    if not path or not path.exists():
        return "none"
    modified = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    delta = datetime.now(timezone.utc) - modified
    minutes = int(delta.total_seconds() // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    if hours < 48:
        return f"{hours}h ago"
    days = hours // 24
    return f"{days}d ago"


def relative_age_from_dt(value: datetime | None) -> str:
    if value is None:
        return "unknown"
    delta = datetime.now(timezone.utc) - value
    minutes = int(delta.total_seconds() // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    if hours < 48:
        return f"{hours}h"
    days = hours // 24
    return f"{days}d"


def parse_last_write(value: str) -> datetime | None:
    raw = value.strip()
    if not raw:
        return None
    local_tz = datetime.now().astimezone().tzinfo
    for candidate in (raw, re.sub(r"\s+[A-Z]{2,4}$", "", raw)):
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(candidate, fmt).replace(tzinfo=local_tz)
            except ValueError:
                continue
    match = LAST_WRITE_RE.match(raw)
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=local_tz)
    except ValueError:
        return None


def normalize_repo_claim(value: str) -> str:
    return value.strip().rstrip("/").lower()


def parse_git_status_paths(lines: list[str]) -> tuple[list[str], int]:
    paths: list[str] = []
    untracked = 0
    for line in lines:
        if len(line) < 4:
            continue
        status = line[:2]
        path_part = line[3:]
        if status == "??":
            untracked += 1
        if " -> " in path_part:
            path_part = path_part.split(" -> ", 1)[1]
        cleaned = path_part.strip()
        if cleaned:
            paths.append(cleaned)
    return paths, untracked


def latest_repo_change_time(repo_root: Path, rel_paths: list[str]) -> datetime | None:
    latest: datetime | None = None
    for rel_path in rel_paths:
        abs_path = repo_root / rel_path
        if not abs_path.exists():
            continue
        candidate = datetime.fromtimestamp(abs_path.stat().st_mtime, tz=timezone.utc)
        if latest is None or candidate > latest:
            latest = candidate
    return latest


def rows_matching_repo(repo_root: Path, sessions: list[dict[str, str]]) -> list[dict[str, str]]:
    repo_name = normalize_repo_claim(repo_root.name)
    repo_path = normalize_repo_claim(str(repo_root))
    matches: list[dict[str, str]] = []
    for row in sessions:
        claimed = normalize_repo_claim(row.get("repo", ""))
        if not claimed or claimed == "—":
            continue
        if claimed == repo_name or claimed == repo_path or repo_path.endswith("/" + claimed):
            matches.append(row)
    return matches


def current_memory_source(latest_events: Path | None, latest_candidates: Path | None) -> str:
    if latest_events:
        return f"runtime events ({latest_events.name}, {relative_age_text(latest_events)})"
    if latest_candidates:
        return f"candidate bundle ({latest_candidates.name}, {relative_age_text(latest_candidates)})"
    return "canonical docs only"


def load_event_rows(path: Path | None) -> list[dict]:
    if not path or not path.exists():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            rows.append(payload)
    return rows


def summarize_event_breakdown(rows: list[dict]) -> tuple[str, str]:
    if not rows:
        return ("none", "none")
    by_type = Counter(str(row.get("type", "unknown")) for row in rows)
    by_agent = Counter(str(row.get("agent", "unknown")) for row in rows)
    type_summary = ", ".join(f"{key}={value}" for key, value in sorted(by_type.items()))
    agent_summary = ", ".join(f"{key}={value}" for key, value in sorted(by_agent.items()))
    return (type_summary, agent_summary)


def progress_bar(filled: int, total: int, width: int = 10) -> str:
    total = max(total, 1)
    filled = max(0, min(filled, total))
    ticks = round((filled / total) * width)
    return "[" + ("#" * ticks) + ("-" * (width - ticks)) + f"] {filled}/{total}"


def truncate(text: str, max_len: int) -> str:
    value = text.strip()
    if max_len < 4 or len(value) <= max_len:
        return value
    return value[: max_len - 3] + "..."


def default_session_id(agent: str) -> str:
    return f"{agent}-{socket.gethostname()}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"


def parse_utc_timestamp(value: str) -> datetime | None:
    text = value.strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)
        return datetime.fromisoformat(text).astimezone(timezone.utc)
    except ValueError:
        return None


def short_sha(value: str) -> str:
    text = value.strip()
    if not text:
        return ""
    return text[:12]


def load_template_sync_state() -> dict[str, object] | None:
    if not TEMPLATE_SYNC_STATE_FILE.exists():
        return None
    try:
        raw = json.loads(TEMPLATE_SYNC_STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return raw if isinstance(raw, dict) else None


def save_template_sync_state(state: dict[str, object]) -> None:
    TEMPLATE_SYNC_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    TEMPLATE_SYNC_STATE_FILE.write_text(
        json.dumps(state, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def template_update_prompt(status: dict[str, object]) -> str:
    last_seen = short_sha(str(status.get("last_seen_upstream_sha", ""))) or "unknown"
    last_applied = short_sha(str(status.get("last_applied_upstream_sha", ""))) or "unknown"
    interval_days = status.get("check_interval_days", 7)
    return (
        "The AIKB platform has an update available from the public template. "
        "I can apply it for you if you want. "
        "This only updates the shared framework layer, such as agent instructions and helper tools. "
        "It does not touch your personal data, project notes, or customizations under personal/, projects/, work/, _index.md, or _state.yaml. "
        f"The last applied template was {last_applied}, and the latest checked template is {last_seen}. "
        f"Your current check cadence is every {interval_days} day(s). "
        "If you'd like, I can show you the changed framework paths and then run the update with your approval."
    )


def collect_template_sync_status() -> dict[str, object]:
    status: dict[str, object] = {
        "available": TEMPLATE_SYNC_SCRIPT.exists() and TEMPLATE_SYNC_STATE_FILE.exists(),
        "script_exists": TEMPLATE_SYNC_SCRIPT.exists(),
        "state_exists": TEMPLATE_SYNC_STATE_FILE.exists(),
        "stale": False,
        "updates_pending": False,
        "last_checked_utc": "",
        "last_checked_age": "",
        "last_checked_days": None,
        "check_interval_days": None,
        "last_seen_upstream_sha": "",
        "last_applied_upstream_sha": "",
        "summary": "template sync not configured",
        "suggested_command": "python3 _tools/memory-pipeline/runtime_cli.py template-sync --auto-check",
        "operator_prompt": "",
    }

    if not status["script_exists"]:
        status["summary"] = "sync.sh not present"
        return status
    if not status["state_exists"]:
        status["summary"] = "template sync state missing; run install.sh first"
        return status

    raw = load_template_sync_state()
    if raw is None:
        status["summary"] = "template sync state unreadable"
        return status

    last_checked = str(raw.get("last_checked_utc", "") or "").strip()
    last_seen = str(raw.get("last_seen_upstream_sha", "") or "").strip()
    last_applied = str(raw.get("last_applied_upstream_sha", "") or "").strip()

    try:
        interval_days = int(raw.get("check_interval_days", 7) or 7)
    except (TypeError, ValueError):
        interval_days = 7

    checked_dt = parse_utc_timestamp(last_checked)
    now = datetime.now(timezone.utc)
    stale = checked_dt is None or checked_dt <= (now - timedelta(days=interval_days))
    pending = bool(last_seen and last_applied and last_seen != last_applied)

    if checked_dt is None:
        checked_age = "never"
        checked_days: int | None = None
    else:
        delta = now - checked_dt
        checked_days = max(0, delta.days)
        checked_age = relative_age_from_dt(checked_dt)

    if pending:
        summary = f"updates available from last check ({short_sha(last_seen)} vs applied {short_sha(last_applied)})"
    elif stale:
        summary = f"check due ({checked_age}, every {interval_days}d)"
    else:
        summary = f"current ({checked_age}, every {interval_days}d)"

    status.update(
        {
            "available": True,
            "stale": stale,
            "updates_pending": pending,
            "last_checked_utc": last_checked,
            "last_checked_age": checked_age,
            "last_checked_days": checked_days,
            "check_interval_days": interval_days,
            "last_seen_upstream_sha": last_seen,
            "last_applied_upstream_sha": last_applied,
            "summary": summary,
        }
    )
    if pending:
        status["operator_prompt"] = template_update_prompt(status)
    return status


def collect_hud_state() -> dict[str, object]:
    latest_events = latest_matching(EVENTS_DIR, "[0-9][0-9][0-9][0-9]-*.ndjson")
    latest_candidates = latest_matching(CANDIDATES_DIR, "[0-9][0-9][0-9][0-9]-*.yaml")
    latest_event_rows = load_event_rows(latest_events)
    queue_counts, queue_rows = parse_queue()
    approval_counts, approval_rows = parse_pending_approvals(3)
    sessions = parse_active_session_rows()
    git = git_state()
    hostname = socket.gethostname()
    focus = load_hud_state()
    cwd_context = git_context_for_path(Path.cwd())
    event_types, event_agents = summarize_event_breakdown(latest_event_rows)
    template_sync = collect_template_sync_status()

    current = next((row for row in reversed(sessions) if row["host"] == hostname), None)
    others = [row for row in sessions if row is not current]
    current_age = relative_age_from_dt(parse_last_write(current["last_write"])) if current else "unknown"

    context_points = 1
    if current:
        context_points += 1
    if focus.get("task"):
        context_points += 1
    if latest_events:
        context_points += 1
    if latest_candidates:
        context_points += 1

    return {
        "latest_events": latest_events,
        "latest_candidates": latest_candidates,
        "latest_event_rows": latest_event_rows,
        "queue_counts": queue_counts,
        "queue_rows": queue_rows,
        "approval_counts": approval_counts,
        "approval_rows": approval_rows,
        "sessions": sessions,
        "current": current,
        "others": others,
        "git": git,
        "hostname": hostname,
        "focus": focus,
        "cwd_context": cwd_context,
        "event_types": event_types,
        "event_agents": event_agents,
        "current_age": current_age,
        "context_points": context_points,
        "template_sync": template_sync,
    }


def session_key(explicit: str = "") -> str:
    key = explicit.strip() or socket.gethostname()
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", key)


def hud_state_path(explicit: str = "") -> Path:
    return HUD_STATE_DIR / f"{session_key(explicit)}.json"


def load_hud_state(explicit: str = "") -> dict[str, str]:
    path = hud_state_path(explicit)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items()}


def save_hud_state(task: str, verify: str, note: str, explicit: str = "") -> Path:
    path = hud_state_path(explicit)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "task": task.strip(),
        "verify": verify.strip(),
        "note": note.strip(),
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "host": socket.gethostname(),
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def clear_hud_state(explicit: str = "") -> Path | None:
    path = hud_state_path(explicit)
    if not path.exists():
        return None
    path.unlink()
    return path


def print_status(limit: int) -> int:
    latest_events = latest_matching(EVENTS_DIR, "[0-9][0-9][0-9][0-9]-*.ndjson")
    latest_candidates = latest_matching(CANDIDATES_DIR, "[0-9][0-9][0-9][0-9]-*.yaml")
    queue_counts, queue_rows = parse_queue()
    active_rows = parse_active_sessions(limit)

    print("[runtime] Active Sessions")
    if active_rows:
        for row in active_rows:
            print(f"  - {row}")
    else:
        print("  - none")

    print("[runtime] Event Capture")
    if latest_events:
        print(f"  - latest_file: {latest_events.relative_to(ROOT)}")
        print(f"  - event_count: {count_events(latest_events)}")
        for row in recent_event_summaries(latest_events, limit):
            print(f"  - recent: {row}")
    else:
        print("  - no runtime events captured yet")

    print("[runtime] Candidate Bundles")
    if latest_candidates:
        print(f"  - latest_file: {latest_candidates.relative_to(ROOT)}")
        print(f"  - candidate_count: {count_candidates(latest_candidates)}")
    else:
        print("  - no candidate bundles yet")

    print("[runtime] Promotion Queue")
    if queue_counts:
        summary = ", ".join(f"{status}={count}" for status, count in sorted(queue_counts.items()))
        print(f"  - statuses: {summary}")
        for row in queue_rows[-limit:]:
            print(f"  - recent: {row}")
    else:
        print("  - no queue entries found")
    return 0


def print_hud(limit: int) -> int:
    state = collect_hud_state()
    latest_events = state["latest_events"]
    latest_candidates = state["latest_candidates"]
    latest_event_rows = state["latest_event_rows"]
    queue_counts = state["queue_counts"]
    queue_rows = state["queue_rows"]
    approval_counts = state["approval_counts"]
    approval_rows = state["approval_rows"]
    current = state["current"]
    others = state["others"]
    git = state["git"]
    focus = state["focus"]
    cwd_context = state["cwd_context"]
    event_types = state["event_types"]
    event_agents = state["event_agents"]
    current_age = state["current_age"]
    context_points = state["context_points"]
    template_sync = state["template_sync"]

    print("[hud] Session")
    if focus.get("task"):
        print(f"  - task: {focus['task']}")
    elif current:
        print(f"  - task: {current['task']}")
    else:
        print("  - task: no active session registered")
    if focus.get("verify"):
        print(f"  - next_verify: {focus['verify']}")
    if focus.get("note"):
        print(f"  - note: {focus['note']}")
    if focus.get("updated_utc"):
        print(f"  - focus_updated: {focus['updated_utc']}")
    if current:
        print(f"  - active_agent: {current['agent']} on {current['host']} [{current['mode']}]")
        print(f"  - last_write: {current['last_write']}")
        print(f"  - session_age_est: {current_age}")
    print(f"  - cwd: {cwd_context['cwd']}")
    print(f"  - pwd_branch: {cwd_context['branch'] or '(no git branch)'}")
    print(f"  - collaborators: {len(others)} other active session(s)")
    for row in others[:limit]:
        print(f"  - collaborator: {row['agent']} on {row['host']} :: {row['task']}")

    print("[hud] Memory")
    print(f"  - context_meter: {progress_bar(context_points, 5)}")
    print(f"  - source: {current_memory_source(latest_events, latest_candidates)}")
    print(
        f"  - memory_breakdown: events={len(latest_event_rows)}, "
        f"candidates={count_candidates(latest_candidates)}, approvals={sum(approval_counts.values())}"
    )
    if latest_events:
        print(f"  - event_count: {count_events(latest_events)}")
        print(f"  - event_types: {event_types}")
        print(f"  - agent_activity: {event_agents}")
    if latest_candidates:
        print(f"  - candidate_count: {count_candidates(latest_candidates)}")
    else:
        print("  - candidate_count: 0")
    if queue_counts:
        summary = ", ".join(f"{status}={count}" for status, count in sorted(queue_counts.items()))
        print(f"  - promotion_queue: {summary}")
        for row in queue_rows[-limit:]:
            print(f"  - queue_recent: {row}")
    else:
        print("  - promotion_queue: empty")

    print("[hud] Verify")
    print(f"  - git: {git['branch']}")
    print(f"  - repo_clean_bar: {progress_bar(1 if git['clean'] else 0, 1, width=8)}")
    if git["clean"]:
        print("  - verification_state: repo clean")
    else:
        print(f"  - verification_state: repo dirty ({git['changed_count']} file(s))")
        for line in git["changed_lines"][:limit]:
            print(f"  - changed: {line}")
    if approval_counts:
        summary = ", ".join(f"{status}={count}" for status, count in sorted(approval_counts.items()))
        print(f"  - approvals: {summary}")
        for row in approval_rows:
            print(f"  - approval_recent: {row}")
    else:
        print("  - approvals: none logged")
    if template_sync["available"]:
        print(f"  - template_sync: {template_sync['summary']}")
        print(
            f"  - template_last_checked: {template_sync['last_checked_utc'] or 'never'}"
        )
        if template_sync["updates_pending"]:
            print(
                "  - template_action: review update check and apply with operator approval"
            )
        elif template_sync["stale"]:
            print(
                f"  - template_action: run {template_sync['suggested_command']}"
            )
    return 0


def run_check_repo(args: argparse.Namespace) -> int:
    context = git_context_for_path(Path(args.path))
    repo_root_value = context.get("repo_root", "")
    if not repo_root_value:
        print(f"[runtime] not a git repo: {Path(args.path).resolve()}")
        return 1

    repo_root = Path(repo_root_value)
    result = subprocess.run(
        ["git", "-C", str(repo_root), "status", "--porcelain"],
        check=True,
        capture_output=True,
        text=True,
    )
    status_lines = [line for line in result.stdout.splitlines() if line.strip()]
    changed_paths, untracked_count = parse_git_status_paths(status_lines)
    latest_change = latest_repo_change_time(repo_root, changed_paths)
    sessions = parse_active_session_rows()
    matching = rows_matching_repo(repo_root, sessions)

    print(f"[runtime] Repo Check: {repo_root.name}")
    print(f"  - path: {repo_root}")
    print(f"  - branch: {context.get('branch') or 'unknown'}")
    print(f"  - changed_files: {len(changed_paths)}")
    print(f"  - untracked_files: {untracked_count}")
    if latest_change:
        print(f"  - latest_change_utc: {latest_change.strftime('%Y-%m-%d %H:%M:%SZ')}")

    if matching:
        print("  - matching_claims:")
        for row in matching:
            claim_age = parse_last_write(row.get("last_write", ""))
            newer = latest_change and claim_age and latest_change > claim_age.astimezone(timezone.utc)
            status = "possible recovery/in-flight work" if newer else "claimed"
            print(
                "    - "
                f"{row.get('agent')} on {row.get('host')} @ {row.get('last_write')} "
                f"[scope={row.get('scope') or 'n/a'}] :: {row.get('task')} ({status})"
            )
    else:
        print("  - matching_claims: none")

    if changed_paths and not matching:
        print("  - heuristic: dirty repo without active claim; re-check _agents/active.md and treat as possible crash-recovery work before editing.")
    elif changed_paths and matching:
        print("  - heuristic: dirty repo with active claim(s); coordinate before editing files in the claimed scope.")
    else:
        print("  - heuristic: no local repo dirt detected.")
    return 0


def run_claim_session(args: argparse.Namespace) -> int:
    upsert_active_session(
        agent=args.agent.strip(),
        host=args.host.strip(),
        mode=args.mode.strip(),
        timestamp=args.timestamp.strip() or current_timestamp_text(),
        repo=args.repo.strip(),
        scope=args.scope.strip(),
        task=args.task.strip(),
    )
    print(f"[runtime] claimed session: {args.agent} -> {args.repo} :: {args.scope}")
    return 0


def run_release_session(args: argparse.Namespace) -> int:
    removed = release_active_session(args.agent.strip(), args.host.strip())
    status = "released" if removed else "no matching row"
    print(f"[runtime] release-session: {status}")
    return 0


def print_prompt(max_task: int) -> int:
    state = collect_hud_state()
    git = state["git"]
    focus = state["focus"]
    current = state["current"]
    queue_counts = state["queue_counts"]
    approval_counts = state["approval_counts"]
    latest_event_rows = state["latest_event_rows"]
    cwd_context = state["cwd_context"]
    current_age = state["current_age"]
    context_points = int(state["context_points"])

    task = focus.get("task") or (current["task"] if current else "idle")
    dirty = "dirty" if not git["clean"] else "clean"
    branch = cwd_context["branch"] or "-"
    approvals_total = sum(approval_counts.values())
    queue_total = sum(queue_counts.values())
    event_total = len(latest_event_rows)
    meter = f"{context_points}/5"
    age = current_age
    template_sync = state["template_sync"]
    template_state = "n/a"
    if template_sync["available"]:
        if template_sync["updates_pending"]:
            template_state = "pending"
        elif template_sync["stale"]:
            template_state = "stale"
        else:
            template_state = "current"

    segments = [
        f"task={truncate(task, max_task)}",
        f"ctx={meter}",
        f"events={event_total}",
        f"queue={queue_total}",
        f"approvals={approvals_total}",
        f"tpl={template_state}",
        f"branch={branch}",
        f"state={dirty}",
        f"age={age}",
        f"cwd={cwd_context['cwd']}",
    ]
    print(" | ".join(segments))
    return 0


def default_closeout_project(state: dict[str, object]) -> str:
    cwd_context = state["cwd_context"]
    current = state["current"]
    focus = state["focus"]
    cwd_value = str(cwd_context.get("cwd", "")).strip()
    if cwd_value:
        return cwd_value
    if focus.get("task"):
        return str(focus["task"]).strip()
    if current:
        return str(current.get("task", "")).strip()
    return "session-closeout"


def build_closeout_event(args: argparse.Namespace) -> dict:
    state = collect_hud_state()
    git = state["git"]
    focus = state["focus"]
    current = state["current"]
    queue_counts = state["queue_counts"]
    approval_counts = state["approval_counts"]
    latest_event_rows = state["latest_event_rows"]
    latest_candidates = state["latest_candidates"]
    cwd_context = state["cwd_context"]
    current_age = state["current_age"]
    queue_total = sum(queue_counts.values())
    approvals_total = sum(approval_counts.values())
    candidate_total = count_candidates(latest_candidates)
    event_total = len(latest_event_rows)

    default_task = f"work in {cwd_context.get('cwd') or 'current repo'}"
    task = str(focus.get("task") or (current["task"] if current else default_task)).strip()
    verify = str(focus.get("verify", "")).strip()
    note = args.note.strip()
    trigger = args.phrase.strip()
    repo_state = "clean" if git["clean"] else f"dirty:{git['changed_count']}"
    project = args.project.strip() or default_closeout_project(state)

    summary_parts = [
        f"Closeout captured for task '{task}'",
        f"repo={repo_state}",
        f"branch={cwd_context.get('branch') or '-'}",
        f"cwd={cwd_context.get('cwd') or '-'}",
        f"events={event_total}",
        f"candidates={candidate_total}",
        f"queue={queue_total}",
        f"approvals={approvals_total}",
        f"session_age={current_age}",
    ]
    if verify:
        summary_parts.append(f"next_verify={verify}")
    if trigger:
        summary_parts.append(f"trigger='{trigger}'")
    if note:
        summary_parts.append(f"note='{note}'")
    summary = "; ".join(summary_parts)

    promote_hint = "candidate" if (note or trigger or not git["clean"] or queue_total or approvals_total) else "ignore"
    evidence = [
        f"git:{cwd_context.get('branch') or git['branch']}",
        f"cwd:{cwd_context.get('cwd') or '-'}",
    ]
    if trigger:
        evidence.append(f"trigger:{trigger}")
    if verify:
        evidence.append(f"verify:{verify}")
    if current:
        evidence.append(f"active-task:{current.get('task', '')}")

    closeout_args = argparse.Namespace(
        agent=args.agent,
        session_id=args.session_id.strip() or default_session_id(args.agent),
        type="observation",
        project=project,
        summary=summary,
        evidence=evidence,
        sensitivity="normal",
        promote_hint=promote_hint,
    )
    redactions, _hints = ingest_runtime.apply_redaction(closeout_args)
    event = ingest_runtime.build_event(closeout_args)
    if redactions:
        event["redactions"] = redactions
    return event


def run_closeout(args: argparse.Namespace) -> int:
    event = build_closeout_event(args)
    if args.dry_run:
        print(json.dumps(event, indent=2, ensure_ascii=True))
        return 0

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_file = EVENTS_DIR / f"{date_str}.ndjson"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with out_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=True) + "\n")

    print(f"[closeout] captured {event['id']} -> {out_file.relative_to(ROOT)}")
    print(f"[closeout] summary: {event['summary']}")
    return 0


def run_focus_set(args: argparse.Namespace) -> int:
    path = save_hud_state(args.task, args.verify, args.note, args.session_key)
    print(f"[focus] saved -> {path.relative_to(ROOT)}")
    return 0


def run_focus_show(args: argparse.Namespace) -> int:
    state = load_hud_state(args.session_key)
    if not state:
        print("[focus] no focus state set")
        return 0
    print(f"[focus] task: {state.get('task', '')}")
    if state.get("verify"):
        print(f"[focus] next_verify: {state['verify']}")
    if state.get("note"):
        print(f"[focus] note: {state['note']}")
    if state.get("updated_utc"):
        print(f"[focus] updated_utc: {state['updated_utc']}")
    return 0


def run_focus_clear(args: argparse.Namespace) -> int:
    path = clear_hud_state(args.session_key)
    if path is None:
        print("[focus] no focus state to clear")
        return 0
    print(f"[focus] cleared -> {path.relative_to(ROOT)}")
    return 0


def run_template_sync(args: argparse.Namespace) -> int:
    status = collect_template_sync_status()
    print("[template-sync] Status")
    print(f"  - summary: {status['summary']}")
    if not status["script_exists"]:
        print("  - detail: sync.sh is not present in this repo")
        return 1
    if not status["state_exists"]:
        print("  - detail: .aikb-config.d/template-sync-state.json is missing")
        print("  - next: run install.sh to initialize personalization and sync state")
        return 1

    if args.set_interval is not None:
        if args.set_interval < 1:
            print("  - error: check interval must be at least 1 day")
            return 1
        state = load_template_sync_state()
        if state is None:
            print("  - error: template sync state is unreadable")
            return 1
        state["check_interval_days"] = int(args.set_interval)
        save_template_sync_state(state)
        status = collect_template_sync_status()
        print(f"  - action: saved check interval = {status['check_interval_days']} day(s)")

    print(f"  - last_checked_utc: {status['last_checked_utc'] or 'never'}")
    print(f"  - check_interval_days: {status['check_interval_days']}")
    print(
        f"  - last_applied_upstream_sha: {short_sha(str(status['last_applied_upstream_sha'])) or 'unknown'}"
    )
    print(
        f"  - last_seen_upstream_sha: {short_sha(str(status['last_seen_upstream_sha'])) or 'unknown'}"
    )
    if status["updates_pending"] and status["operator_prompt"]:
        print("  - operator_prompt:")
        print(f"    {status['operator_prompt']}")

    should_run = args.force_check or (args.auto_check and bool(status["stale"]))
    if args.auto_check and not should_run:
        print("  - action: skipped check; saved window is still fresh")
        return 0
    if not args.auto_check and not args.force_check:
        print(f"  - next: {status['suggested_command']}")
        return 0

    cmd = [str(TEMPLATE_SYNC_SCRIPT), "--check"]
    print("[template-sync] Running: ./sync.sh --check")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode == 0:
        refreshed = collect_template_sync_status()
        print(f"[template-sync] Updated status: {refreshed['summary']}")
    return result.returncode


def run_capture(args: argparse.Namespace) -> int:
    redactions, hints = ingest_runtime.apply_redaction(args)
    if redactions:
        print(
            f"[runtime] warning: redacted credential-shaped content ({', '.join(redactions)}). "
            "Store the secret in the password manager and reference it by name.",
            file=sys.stderr,
        )
    elif hints:
        print(
            f"[runtime] note: summary mentions {', '.join(hints)} — fine as prose; "
            "never log actual credential values.",
            file=sys.stderr,
        )

    date_str = args.date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_file = EVENTS_DIR / f"{date_str}.ndjson"
    out_file.parent.mkdir(parents=True, exist_ok=True)

    event = ingest_runtime.build_event(args)
    if redactions:
        event["redactions"] = redactions
    with out_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=True) + "\n")

    print(f"[runtime] captured {event['id']} -> {out_file.relative_to(ROOT)}")
    return 0


def _parse_state_yaml(path: Path) -> dict:
    """Minimal YAML parser for _state.yaml — no PyYAML dependency."""
    try:
        import yaml  # type: ignore
        with path.open(encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        pass
    result: dict = {"ssl_certs": [], "pending": [], "open_incidents": []}
    if not path.exists():
        return result
    text = path.read_text(encoding="utf-8")
    in_pending = False
    current: dict = {}
    for line in text.splitlines():
        if line.startswith("pending:"):
            in_pending = True
            continue
        if in_pending:
            if line.startswith("  - item:"):
                if current:
                    result["pending"].append(current)
                current = {"item": line.split("item:", 1)[-1].strip().strip('"')}
            elif line.startswith("    blocked_by:") and current:
                current["blocked_by"] = line.split("blocked_by:", 1)[-1].strip().strip('"')
            elif line.startswith("    priority:") and current:
                current["priority"] = line.split("priority:", 1)[-1].strip().strip('"')
            elif line and not line.startswith(" ") and not line.startswith("#"):
                if current:
                    result["pending"].append(current)
                    current = {}
                in_pending = False
    if current:
        result["pending"].append(current)
    return result


def _parse_index_inprogress(path: Path, max_rows: int) -> list[str]:
    """Extract in-progress rows from _index.md table."""
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        if "---" in line:
            continue
        lower = line.lower()
        if any(m in lower for m in ["🔨 in progress", "⚠️", "🔨 building", "🔨 designing"]):
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if parts:
                import re as _re
                topic = _re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", parts[0].replace("**", ""))
                status = parts[1] if len(parts) > 1 else ""
                rows.append(f"{topic} — {status}")
        if len(rows) >= max_rows:
            break
    return rows


def run_wakeup(args: argparse.Namespace) -> int:
    """Print a compact session-start briefing."""
    today = datetime.now(timezone.utc).date()
    host = socket.gethostname()
    width = 60

    print(f"AIKB Wake-Up — {today} ({host})")
    print("═" * width)

    state = _parse_state_yaml(ROOT / "_state.yaml")
    ssl_warnings = []
    for cert in state.get("ssl_certs", []) or []:
        expires_str = str(cert.get("expires", ""))
        warn_str = str(cert.get("warn_after", ""))
        if not expires_str:
            continue
        try:
            from datetime import date as _date
            exp = _date.fromisoformat(expires_str)
            warn = _date.fromisoformat(warn_str) if warn_str else exp
            if today >= warn:
                ssl_warnings.append(
                    f"⚠️  SSL: {cert.get('name', '?')} expires {expires_str} ({(exp - today).days}d)"
                )
        except ValueError:
            pass
    if ssl_warnings:
        for w in ssl_warnings:
            print(w)
        print()

    incidents = state.get("open_incidents", []) or []
    if incidents:
        print(f"OPEN INCIDENTS ({len(incidents)}):")
        for inc in incidents[:3]:
            print(f"  🔴 {inc.get('name') or inc.get('item') or str(inc)}")
        print()

    pending = state.get("pending", []) or []
    high = [p for p in pending if str(p.get("priority", "")).lower() == "high"]
    others = [p for p in pending if p not in high]
    shown = (high + others)[: args.max_pending]
    if shown:
        print(f"PENDING ({len(pending)} total, showing {len(shown)}):")
        for item in shown:
            label = item.get("item", str(item))
            blocked = item.get("blocked_by", "")
            flag = "🔴" if str(item.get("priority", "")).lower() == "high" else "⬜"
            line = f"  {flag} {truncate(label, 52)}"
            if blocked and blocked not in ("none", "None", "—"):
                line += f" [{truncate(blocked, 30)}]"
            print(line)
        print()

    inprogress = _parse_index_inprogress(ROOT / "_index.md", args.max_inprogress)
    if inprogress:
        print(f"IN PROGRESS ({len(inprogress)} shown):")
        for row in inprogress:
            print(f"  🔨 {truncate(row, 56)}")
        print()

    latest_events = latest_matching(EVENTS_DIR, "[0-9][0-9][0-9][0-9]-*.ndjson")
    event_count = count_events(latest_events)
    if event_count:
        summaries = recent_event_summaries(latest_events, 3)
        print(f"RECENT EVENTS ({event_count} total, last {relative_age_text(latest_events)}):")
        for s in summaries:
            print(f"  · {truncate(s, 56)}")
        print()

    focus = load_hud_state()
    if focus.get("task"):
        print(f"FOCUS: {focus['task']}")
        if focus.get("verify"):
            print(f"VERIFY: {focus['verify']}")
        print()

    queue_counts, _ = parse_queue()
    queued = queue_counts.get("queued", 0)
    if queued:
        print(f"REVIEW QUEUE: {queued} candidate(s) awaiting review")
        print("  → python3 _tools/memory-pipeline/review_candidates.py")
        print()

    open_notes = _list_all_open_idea_notes()
    if open_notes:
        print(f"OPEN IDEAS — {len(open_notes)} note(s) awaiting triage:")
        for note in open_notes[:5]:
            try:
                mtime = datetime.fromtimestamp(note.stat().st_mtime, tz=timezone.utc)
                stamp = mtime.strftime("%Y-%m-%d %H:%M")
            except OSError:
                stamp = "unknown"
            print(f"  💡 {stamp}  {truncate(_idea_note_title(note), 48)}")
            print(f"     {note.relative_to(ROOT)}")
        if len(open_notes) > 5:
            print(f"  … and {len(open_notes) - 5} more")
        print('  → runtime_cli.py idea triage --path <path> --status closed')
        print()

    agent_name = (getattr(args, "agent", "") or "").strip()
    if agent_name:
        _ensure_im_dirs()
        im_state = _load_state(agent_name)
        acked: set[str] = set(x for x in im_state.get("acked_ids", []) if isinstance(x, str))

        inbox_rows = _read_ndjson(_inbox_path(agent_name))
        broadcast_rows = _read_ndjson(_inbox_path("broadcast"))
        for raw, msg in broadcast_rows:
            if isinstance(msg, dict) and "_invalid_json" not in msg:
                msg = dict(msg)
                msg["_mailbox"] = "broadcast"
            inbox_rows.append((raw, msg))

        new_rows = [
            (raw, msg) for raw, msg in inbox_rows
            if not (isinstance(msg, dict) and isinstance(msg.get("id"), str) and msg["id"] in acked)
        ]

        if new_rows:
            print(f"INBOX — {len(new_rows)} unread message(s):")
            for raw, msg in new_rows[-5:]:
                if not isinstance(msg, dict) or msg.get("_invalid_json"):
                    continue
                frm = msg.get("from", "?")
                sev = msg.get("severity", "info")
                summary = msg.get("summary", "").strip()
                ts = msg.get("ts_utc", "")[:16]
                mailbox = msg.get("_mailbox", "")
                tag = " [broadcast]" if mailbox == "broadcast" else ""
                icon = "🔴" if sev in ("urgent", "critical") else "📨"
                print(f"  {icon} {ts}  {frm}{tag}: {truncate(summary, 48)}")
            if len(new_rows) > 5:
                print(f"  … and {len(new_rows) - 5} more")
            print(f'  → runtime_cli.py im peek --agent "{agent_name}" --new --include-broadcast --mark-seen')
            print()
            im_state["last_seen_ts_utc"] = _ts_utc_now()
            _save_state(agent_name, im_state)

    print("─" * width)
    print("Load _index.md / _state.yaml for full detail. Use aikb_search for freeform queries.")
    return 0


def _ts_utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _agent_key(agent_name: str) -> str:
    key = re.sub(r"[^a-zA-Z0-9]+", "-", (agent_name or "").strip().lower()).strip("-")
    return key or "unknown-agent"


def _ensure_im_dirs() -> None:
    IM_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    IM_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    IM_SENT_DIR.mkdir(parents=True, exist_ok=True)
    IM_STATE_DIR.mkdir(parents=True, exist_ok=True)


def _inbox_path(agent_name: str) -> Path:
    return IM_INBOX_DIR / f"{_agent_key(agent_name)}.ndjson"


def _sent_path(agent_name: str) -> Path:
    return IM_SENT_DIR / f"{_agent_key(agent_name)}.ndjson"


def _state_path(agent_name: str) -> Path:
    return IM_STATE_DIR / f"{_agent_key(agent_name)}.json"


def _parse_ts_year_month(ts_utc: str) -> tuple[int, int]:
    ts = ts_utc.replace("Z", "+00:00")
    dt = datetime.fromisoformat(ts)
    dt = dt.astimezone(timezone.utc)
    return dt.year, dt.month


def _archive_path_by_key(agent_key: str, ts_utc: str) -> Path:
    year, month = _parse_ts_year_month(ts_utc)
    safe = re.sub(r"[^a-zA-Z0-9-]+", "-", (agent_key or "").strip().lower()).strip("-") or "unknown-agent"
    base = IM_ARCHIVE_DIR / safe / f"{year:04d}" / f"{month:02d}.ndjson"
    base.parent.mkdir(parents=True, exist_ok=True)
    return base


def _archive_path(agent_name: str, ts_utc: str) -> Path:
    return _archive_path_by_key(_agent_key(agent_name), ts_utc)


def _read_ndjson(path: Path) -> list[tuple[str, dict]]:
    if not path.exists():
        return []
    rows: list[tuple[str, dict]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw:
            continue
        try:
            rows.append((raw, json.loads(raw)))
        except json.JSONDecodeError:
            rows.append((raw, {"_invalid_json": True, "raw": raw}))
    return rows


def _append_line(path: Path, line: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line.rstrip("\n") + "\n")


def _ensure_idea_dirs() -> None:
    IDEAS_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    IDEAS_FOLLOWUP_DIR.mkdir(parents=True, exist_ok=True)


def _list_all_open_idea_notes() -> list[Path]:
    """Return all open idea notes from the inbox, newest first."""
    if not IDEAS_INBOX_DIR.exists():
        return []
    notes: list[tuple[float, Path]] = []
    for path in IDEAS_INBOX_DIR.rglob("*.md"):
        if path.name.lower() == "readme.md":
            continue
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if _idea_note_status(path) == "open":
            notes.append((mtime, path))
    notes.sort(key=lambda item: item[0], reverse=True)
    return [path for _, path in notes]


def _is_top_level_key(line: str) -> bool:
    """True only for a line that opens a new top-level key in _state.yaml.

    Top-level list items are written flush-left (``- item:``), so "starts at
    column 0" is not sufficient to mark the end of a block — the previous
    version of this check treated the first entry of a block as the start of
    the next one, which silently dropped the block's key line.
    """
    if not line or line[0].isspace():
        return False
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or stripped.startswith("-"):
        return False
    return re.match(r"^[A-Za-z_][A-Za-z0-9_-]*\s*:", stripped) is not None


def _sync_open_ideas_to_state() -> None:
    """Rewrite the open_ideas block in _state.yaml to reflect current inbox."""
    state_path = ROOT / "_state.yaml"
    if not state_path.exists():
        return
    open_notes = _list_all_open_idea_notes()
    lines = state_path.read_text(encoding="utf-8").splitlines(keepends=True)
    new_lines: list[str] = []
    in_block = False
    for line in lines:
        if not in_block and line.startswith("open_ideas:"):
            in_block = True
            continue
        if in_block:
            if _is_top_level_key(line):
                in_block = False
                new_lines.append(line)
            # otherwise this line belongs to the old block — drop it
        else:
            new_lines.append(line)
    if open_notes:
        if new_lines and not new_lines[-1].endswith("\n"):
            new_lines.append("\n")
        new_lines.append("open_ideas:\n")
        for note in open_notes[:10]:
            title = _idea_note_title(note).replace('"', "'")
            try:
                stamp = datetime.fromtimestamp(note.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d")
            except OSError:
                stamp = "unknown"
            new_lines.append(f'- date: "{stamp}"\n')
            new_lines.append(f'  title: "{title}"\n')
            new_lines.append(f'  path: "{note.relative_to(ROOT)}"\n')
    state_path.write_text("".join(new_lines), encoding="utf-8")


def _idea_note_status(path: Path) -> str:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return "open"
    if not lines or lines[0].strip() != "---":
        return "open"
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line.startswith("status:"):
            value = line.split(":", 1)[1].strip().strip('"').strip("'")
            return value or "open"
    return "open"


def _idea_note_title(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return path.stem
    for line in text:
        if line.startswith("# "):
            return line[2:].strip() or path.stem
    return path.stem


def _slugify_note(text: str, max_len: int = 48) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").strip().lower()).strip("-")
    if not slug:
        return "idea"
    return slug[:max_len].strip("-") or "idea"


def _idea_note_path(source: str, title: str, day_key: str, captured_at: str) -> Path:
    source_key = re.sub(r"[^a-zA-Z0-9]+", "-", (source or "").strip().lower()).strip("-") or "source"
    stamp = captured_at.replace(":", "").replace("-", "").replace("Z", "")
    note_dir = IDEAS_INBOX_DIR / day_key
    note_dir.mkdir(parents=True, exist_ok=True)
    return note_dir / f"{stamp}-{source_key}-{_slugify_note(title)}-{uuid.uuid4().hex[:6]}.md"


def _render_idea_note(*, source: str, sender: str, title: str, text: str, captured_at: str, tags: list[str], origin_url: str, conversation_id: str) -> str:
    lines = ["---"]
    lines.append(f"source: {json.dumps(source, ensure_ascii=False)}")
    if sender:
        lines.append(f"sender: {json.dumps(sender, ensure_ascii=False)}")
    lines.append(f"captured_at: {json.dumps(captured_at, ensure_ascii=False)}")
    lines.append('status: "open"')
    if tags:
        lines.append(f"tags: {json.dumps(tags, ensure_ascii=False)}")
    if origin_url:
        lines.append(f"origin_url: {json.dumps(origin_url, ensure_ascii=False)}")
    if conversation_id:
        lines.append(f"conversation_id: {json.dumps(conversation_id, ensure_ascii=False)}")
    lines.append("---")
    lines.append("")
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"Captured from {source}.")
    if sender:
        lines[-1] += f" Sender: {sender}."
    lines.append("")
    lines.append("## Note")
    lines.append("")
    lines.append(text.strip())
    lines.append("")
    lines.append("## Follow-up")
    lines.append("")
    lines.append("- [ ] Triage and either promote this note or close it out.")
    return "\n".join(lines).rstrip() + "\n"


def run_idea_add(args: argparse.Namespace) -> int:
    _ensure_idea_dirs()
    now = datetime.now(timezone.utc)
    captured_at = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    day_key = args.date or now.strftime("%Y-%m-%d")
    text = (args.text or "").strip()
    if not text:
        raise SystemExit("No idea text provided.")

    title = (args.title or "").strip()
    if not title:
        title = text.splitlines()[0].strip()
    if len(title) > 80:
        title = title[:77].rstrip() + "..."

    note_path = _idea_note_path(
        source=args.source.strip(),
        title=title,
        day_key=day_key,
        captured_at=captured_at,
    )
    payload = _render_idea_note(
        source=args.source.strip(),
        sender=(args.sender or "").strip(),
        title=title,
        text=text,
        captured_at=captured_at,
        tags=[tag.strip() for tag in (args.tag or []) if tag and tag.strip()],
        origin_url=(args.origin_url or "").strip(),
        conversation_id=(args.conversation_id or "").strip(),
    )
    note_path.write_text(payload, encoding="utf-8")
    _sync_open_ideas_to_state()
    print(f"OK: idea captured at {note_path}")
    return 0


def _replace_frontmatter_value(lines: list[str], key: str, value: str) -> list[str]:
    prefix = f"{key}:"
    for idx, line in enumerate(lines):
        if line.startswith(prefix):
            lines[idx] = f"{key}: {value}"
            return lines
    lines.append(f"{key}: {value}")
    return lines


def run_idea_triage(args: argparse.Namespace) -> int:
    note_path = Path(args.path).expanduser()
    if not note_path.is_absolute():
        note_path = (ROOT / note_path).resolve()
    if not note_path.exists():
        raise SystemExit(f"Idea note not found: {note_path}")

    text = note_path.read_text(encoding="utf-8").splitlines()
    if not text or text[0].strip() != "---":
        raise SystemExit(f"Idea note is missing frontmatter: {note_path}")

    try:
        end = next(idx for idx, line in enumerate(text[1:], start=1) if line.strip() == "---")
    except StopIteration:
        raise SystemExit(f"Idea note frontmatter is not terminated: {note_path}")

    frontmatter = text[1:end]
    body = text[end + 1 :]

    triaged_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    frontmatter = _replace_frontmatter_value(frontmatter, "status", json.dumps(args.status, ensure_ascii=False))
    frontmatter = _replace_frontmatter_value(frontmatter, "triaged_at", json.dumps(triaged_at, ensure_ascii=False))
    if args.by:
        frontmatter = _replace_frontmatter_value(frontmatter, "triaged_by", json.dumps(args.by, ensure_ascii=False))
    if args.note:
        frontmatter = _replace_frontmatter_value(frontmatter, "triage_note", json.dumps(args.note, ensure_ascii=False))

    note_path.write_text("\n".join(["---", *frontmatter, "---", *body]).rstrip() + "\n", encoding="utf-8")
    _sync_open_ideas_to_state()
    print(f"OK: idea triaged as {args.status} at {note_path}")
    return 0


def run_idea_list(args: argparse.Namespace) -> int:
    """List idea notes in the inbox (open by default), newest first. Read-only."""
    if not IDEAS_INBOX_DIR.exists():
        print("No ideas inbox found.")
        return 0
    wanted = (args.status or "open").strip().lower()
    notes: list[tuple[float, Path]] = []
    for path in IDEAS_INBOX_DIR.rglob("*.md"):
        if path.name.lower() == "readme.md":
            continue
        if wanted != "all" and _idea_note_status(path).lower() != wanted:
            continue
        try:
            notes.append((path.stat().st_mtime, path))
        except OSError:
            continue
    notes.sort(key=lambda item: item[0], reverse=True)
    rows = notes[: max(args.limit, 0)] if args.limit else notes
    if args.json:
        print(json.dumps([
            {"path": str(p.relative_to(ROOT)), "title": _idea_note_title(p), "status": _idea_note_status(p),
             "mtime_utc": datetime.fromtimestamp(m, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            for m, p in rows
        ], indent=2))
        return 0
    print(f"IDEAS ({wanted}) — {len(notes)} note(s)" + (f", showing {len(rows)}" if len(rows) < len(notes) else ""))
    for mtime, path in rows:
        stamp = datetime.fromtimestamp(mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
        print(f"  💡 {stamp}  [{_idea_note_status(path)}] {truncate(_idea_note_title(path), 60)}")
        print(f"     {path.relative_to(ROOT)}")
    return 0


def _load_state(agent_name: str) -> dict:
    path = _state_path(agent_name)
    if not path.exists():
        return {"agent": agent_name, "last_seen_ts_utc": "", "acked_ids": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("agent", agent_name)
    data.setdefault("last_seen_ts_utc", "")
    data.setdefault("acked_ids", [])
    if not isinstance(data["acked_ids"], list):
        data["acked_ids"] = []
    return data


def _save_state(agent_name: str, state: dict) -> None:
    path = _state_path(agent_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run_im_send(args: argparse.Namespace) -> int:
    _ensure_im_dirs()

    msg_id = args.id.strip() or str(uuid.uuid4())
    ts_utc = _ts_utc_now()
    to_agent = args.to_agent.strip()
    cc_list = [c.strip() for c in (args.cc or []) if c.strip()]
    payload = {
        "id": msg_id,
        "ts_utc": ts_utc,
        "from": args.from_agent.strip(),
        "to": to_agent,
        "cc": cc_list,
        "severity": args.severity,
        "repo": (args.repo or "").strip(),
        "scope": (args.scope or "").strip(),
        "summary": args.summary.strip(),
        "body": (args.body or "").rstrip(),
        "thread_id": (args.thread_id or "").strip(),
        "reply_to": (args.reply_to or "").strip(),
        "links": [l.strip() for l in (args.link or []) if l.strip()],
    }
    line = json.dumps(payload, ensure_ascii=False)

    if _agent_key(to_agent) == "broadcast":
        _append_line(_inbox_path("broadcast"), line)
    else:
        _append_line(_inbox_path(to_agent), line)

    if args.deliver_cc:
        for cc_agent in cc_list:
            if _agent_key(cc_agent) == "broadcast":
                _append_line(_inbox_path("broadcast"), line)
            else:
                _append_line(_inbox_path(cc_agent), line)

    if args.mirror_sent:
        _append_line(_sent_path(args.from_agent), line)

    print(f"OK: sent {msg_id} -> {to_agent}")
    return 0


def run_im_peek(args: argparse.Namespace) -> int:
    _ensure_im_dirs()

    state = _load_state(args.agent)
    acked: set[str] = set(x for x in state.get("acked_ids", []) if isinstance(x, str))

    rows = _read_ndjson(_inbox_path(args.agent))
    if args.include_broadcast and _agent_key(args.agent) != "broadcast":
        broadcast_rows = _read_ndjson(_inbox_path("broadcast"))
        tagged: list[tuple[str, dict]] = []
        for raw, msg in broadcast_rows:
            if isinstance(msg, dict) and "_invalid_json" not in msg:
                msg = dict(msg)
                msg["_mailbox"] = "broadcast"
            tagged.append((raw, msg))
        rows += tagged

    if args.new:
        filtered: list[tuple[str, dict]] = []
        for raw, msg in rows:
            mid = msg.get("id") if isinstance(msg, dict) else None
            if isinstance(mid, str) and mid and mid in acked:
                continue
            filtered.append((raw, msg))
        rows = filtered

    tail = rows[-args.limit :] if args.limit > 0 else rows
    if args.json:
        for raw, _ in tail:
            print(raw)
        if args.mark_seen:
            state["last_seen_ts_utc"] = _ts_utc_now()
            _save_state(args.agent, state)
        return 0

    if not tail:
        print("(empty)")
        if args.mark_seen:
            state["last_seen_ts_utc"] = _ts_utc_now()
            _save_state(args.agent, state)
        return 0

    for raw, msg in tail:
        if msg.get("_invalid_json"):
            print(f"[invalid] {raw}")
            continue
        ts = msg.get("ts_utc", "")
        frm = msg.get("from", "")
        sev = msg.get("severity", "info")
        summary = msg.get("summary", "").strip()
        msg_id = msg.get("id", "")
        mailbox = msg.get("_mailbox", "")
        mailbox_tag = f" ({mailbox})" if mailbox else ""
        print(f"{ts}  [{sev}]  {frm} -> {args.agent}{mailbox_tag}  {summary}  ({msg_id})")

    if args.mark_seen:
        state["last_seen_ts_utc"] = _ts_utc_now()
        _save_state(args.agent, state)
    return 0


def run_im_ack(args: argparse.Namespace) -> int:
    _ensure_im_dirs()

    state = _load_state(args.agent)
    acked: set[str] = set(x for x in state.get("acked_ids", []) if isinstance(x, str))

    ids: list[str] = [i.strip() for i in (args.id or []) if i.strip()]
    if args.all:
        for _, msg in _read_ndjson(_inbox_path(args.agent)):
            mid = msg.get("id")
            if isinstance(mid, str) and mid:
                ids.append(mid)
        if args.include_broadcast and _agent_key(args.agent) != "broadcast":
            for _, msg in _read_ndjson(_inbox_path("broadcast")):
                mid = msg.get("id")
                if isinstance(mid, str) and mid:
                    ids.append(mid)

    for mid in ids:
        acked.add(mid)

    state["acked_ids"] = sorted(acked)
    state["last_seen_ts_utc"] = _ts_utc_now()
    _save_state(args.agent, state)

    print(f"OK: acked {len(ids)} for {args.agent}")
    return 0


def run_im_archive(args: argparse.Namespace) -> int:
    _ensure_im_dirs()

    inbox_path = _inbox_path(args.agent)
    rows = _read_ndjson(inbox_path)
    if not rows:
        print("(empty)")
        return 0

    state = _load_state(args.agent)
    acked: set[str] = set(x for x in state.get("acked_ids", []) if isinstance(x, str))

    targets: set[str] = set(i.strip() for i in (args.id or []) if i.strip())
    if args.all_acked:
        targets |= acked
    if not targets:
        raise SystemExit("Nothing to archive: pass --id ... (repeatable) or --all-acked")

    keep_lines: list[str] = []
    archived: list[tuple[str, dict]] = []
    for raw, msg in rows:
        mid = msg.get("id") if isinstance(msg, dict) else None
        if isinstance(mid, str) and mid in targets:
            archived.append((raw, msg))
        else:
            keep_lines.append(raw)

    if not archived:
        print("No matching messages found to archive.")
        return 0

    for raw, msg in archived:
        ts = msg.get("ts_utc") if isinstance(msg, dict) else ""
        if not isinstance(ts, str) or not ts:
            ts = _ts_utc_now()
        _append_line(_archive_path(args.agent, ts), raw)

    inbox_path.parent.mkdir(parents=True, exist_ok=True)
    inbox_path.write_text("\n".join(keep_lines).rstrip() + ("\n" if keep_lines else ""), encoding="utf-8")

    state["acked_ids"] = sorted(mid for mid in acked if mid not in targets)
    state["last_seen_ts_utc"] = _ts_utc_now()
    _save_state(args.agent, state)

    print(f"OK: archived {len(archived)} for {args.agent}")
    return 0


def _normalize_text(text: str) -> str:
    lowered = (text or "").lower()
    lowered = re.sub(r"[“”]", '"', lowered)
    lowered = re.sub(r"[’]", "'", lowered)
    lowered = re.sub(r"\s+", " ", lowered).strip()
    return lowered


def _find_agent_mentions(text: str) -> list[tuple[int, str, str]]:
    normalized = _normalize_text(text)
    hits: list[tuple[int, str, str]] = []
    for alias, canonical in AGENT_ALIASES.items():
        pattern = r"\b" + re.escape(alias) + r"\b"
        match = re.search(pattern, normalized)
        if match:
            hits.append((match.start(), alias, canonical))
    hits.sort(key=lambda x: x[0])
    return hits


def _extract_message_body(text: str, to_agent: str | None) -> str:
    raw = (text or "").strip()
    if not raw:
        return ""

    quote_match = re.search(r"\"([^\"]+)\"", raw)
    if quote_match:
        return quote_match.group(1).strip()

    if ":" in raw:
        after = raw.split(":", 1)[1].strip()
        if after:
            return after

    normalized = _normalize_text(raw)
    for marker in ("let", "tell", "message", "ping", "dm", "im", "notify", "send a note", "send a message", "ask"):
        if marker in normalized:
            if marker == "let" and " know" in normalized:
                idx = normalized.find(" know")
                after = normalized[idx + len(" know") :].lstrip()
                after = re.sub(r"^(that|about)\s+", "", after).strip()
                return after
            if " to " in normalized and to_agent:
                after_to = normalized.split(" to ", 1)[1].strip()
                agent_key = _normalize_text(to_agent)
                if after_to.startswith(agent_key):
                    after_to = after_to[len(agent_key) :].strip()
                return after_to
    return ""


def run_im_interpret(args: argparse.Namespace) -> int:
    text = (args.text or "").strip()
    normalized = _normalize_text(text)
    mentions = _find_agent_mentions(normalized)
    to_agent = mentions[0][2] if mentions else ""

    is_compound = (
        ("check" in normalized or "peek" in normalized or "look" in normalized)
        and "working on" in normalized
        and ("let" in normalized or "tell" in normalized)
        and ("know" in normalized or "notify" in normalized)
    )

    send_verbs = ("send", "message", "ping", "dm", "im", "notify", "tell", "let", "ask")
    is_send = any(v in normalized for v in send_verbs) and bool(to_agent)

    action = ""
    if is_compound:
        action = "mindmeld_then_message"
    elif is_send:
        action = "message"
    else:
        action = "unknown"

    body = _extract_message_body(text, to_agent or None)
    summary = ""
    if body:
        summary = body.splitlines()[0].strip()
        if len(summary) > 120:
            summary = summary[:117].rstrip() + "..."

    payload = {
        "action": action,
        "from": args.default_from,
        "to": to_agent,
        "as_of_ts_utc": _ts_utc_now(),
        "needs_body": not bool(body),
        "summary_suggestion": summary,
        "body_suggestion": body,
        "mentions": [{"alias": a, "canonical": c, "pos": p} for (p, a, c) in mentions],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def _tokenize(text: str) -> list[str]:
    return [t for t in re.split(r"[^\w]+", _normalize_text(text)) if t]


def _alias_token_sequences() -> list[tuple[list[str], str]]:
    sequences: list[tuple[list[str], str]] = []
    for alias, canonical in AGENT_ALIASES.items():
        tokens = [t for t in alias.split(" ") if t]
        if tokens:
            sequences.append((tokens, canonical))
    sequences.sort(key=lambda x: len(x[0]), reverse=True)
    return sequences


def _find_first_recipient_with_latch(text: str) -> tuple[str, bool]:
    tokens = _tokenize(text)
    if not tokens:
        return "", False

    verbs = {"send", "message", "ping", "dm", "im", "notify", "tell", "let", "ask"}
    sequences = _alias_token_sequences()

    for idx in range(len(tokens)):
        for alias_tokens, canonical in sequences:
            if tokens[idx : idx + len(alias_tokens)] != alias_tokens:
                continue

            window_start = max(0, idx - 6)
            window_end = min(len(tokens), idx + len(alias_tokens) + 6)
            window = tokens[window_start:window_end]

            if idx > 0 and tokens[idx - 1] == "to":
                if any(v in window for v in verbs):
                    return canonical, True
                return canonical, False

            if idx > 0 and tokens[idx - 1] in {"let", "tell", "message", "ping", "notify", "ask"}:
                return canonical, True
            if "let" in window and "know" in window:
                return canonical, True

            if any(v in window for v in verbs):
                return canonical, True

            return canonical, False

    return "", False


def run_im_route(args: argparse.Namespace) -> int:
    text = (args.text or "").strip()
    to_agent, confident = _find_first_recipient_with_latch(text)
    body = _extract_message_body(text, to_agent or None)

    summary = ""
    if body:
        summary = body.splitlines()[0].strip()
        if len(summary) > 120:
            summary = summary[:117].rstrip() + "..."

    payload = {
        "action": "message" if to_agent else "unknown",
        "confident": confident,
        "from": args.from_agent,
        "to": to_agent,
        "severity": args.severity,
        "repo": (args.repo or "").strip(),
        "scope": (args.scope or "").strip(),
        "summary": summary,
        "body": body,
        "as_of_ts_utc": _ts_utc_now(),
        "needs_body": not bool(body),
    }

    if args.dry_run or not args.send:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        if not (to_agent and confident and body):
            return 2
        return 0

    if not to_agent:
        raise SystemExit("No recipient detected; use --dry-run to inspect parsing.")
    if not confident:
        raise SystemExit("Recipient mentioned but intent not confident; refine phrasing or use `im send`.")
    if not body:
        raise SystemExit("No message body detected; add ':' or quotes, or use `im send`.")

    send_args = argparse.Namespace(
        from_agent=args.from_agent,
        to_agent=to_agent,
        summary=summary or "(no subject)",
        body=body,
        severity=args.severity,
        repo=args.repo,
        scope=args.scope,
        thread_id="",
        reply_to="",
        cc=[],
        deliver_cc=False,
        link=[],
        id="",
        mirror_sent=False,
    )
    return run_im_send(send_args)


def _parse_ts_utc(ts_utc: str) -> datetime | None:
    if not ts_utc:
        return None
    try:
        return datetime.fromisoformat(ts_utc.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def run_im_gc(args: argparse.Namespace) -> int:
    _ensure_im_dirs()

    max_inbox = max(0, args.max_inbox)
    max_age_days = max(0, args.max_age_days)
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days) if max_age_days else None

    inbox_files = sorted(IM_INBOX_DIR.glob("*.ndjson"))
    if args.agent.strip():
        inbox_files = [_inbox_path(args.agent)]

    total_archived = 0
    total_trimmed = 0

    for inbox_path in inbox_files:
        rows = _read_ndjson(inbox_path)
        if not rows:
            continue
        owner_key = inbox_path.stem

        keep: list[tuple[str, dict]] = []
        for raw, msg in rows:
            ts = msg.get("ts_utc") if isinstance(msg, dict) else ""
            dt = _parse_ts_utc(ts) or datetime.now(timezone.utc)
            if cutoff and dt < cutoff:
                _append_line(_archive_path_by_key(owner_key, ts or _ts_utc_now()), raw)
                total_archived += 1
            else:
                keep.append((raw, msg))

        if max_inbox and len(keep) > max_inbox:
            overflow = keep[: len(keep) - max_inbox]
            remainder = keep[len(keep) - max_inbox :]
            for raw, msg in overflow:
                ts = msg.get("ts_utc") if isinstance(msg, dict) else ""
                _append_line(_archive_path_by_key(owner_key, ts or _ts_utc_now()), raw)
                total_trimmed += 1
            keep = remainder

        inbox_path.write_text(
            "\n".join(raw for (raw, _) in keep).rstrip() + ("\n" if keep else ""),
            encoding="utf-8",
        )

    print(f"OK: gc archived={total_archived} trimmed={total_trimmed}")
    return 0


def main() -> int:
    args = parse_args()
    if args.command == "capture":
        return run_capture(args)
    if args.command == "doctor":
        import doctor

        return doctor.main()
    if args.command == "check-repo":
        return run_check_repo(args)
    if args.command == "claim-session":
        return run_claim_session(args)
    if args.command == "closeout":
        return run_closeout(args)
    if args.command == "focus":
        if args.focus_command == "set":
            return run_focus_set(args)
        if args.focus_command == "show":
            return run_focus_show(args)
        if args.focus_command == "clear":
            return run_focus_clear(args)
        raise SystemExit(f"Unknown focus command: {args.focus_command}")
    if args.command == "hud":
        return print_hud(args.limit)
    if args.command == "template-sync":
        return run_template_sync(args)
    if args.command == "prompt":
        return print_prompt(args.max_task)
    if args.command == "release-session":
        return run_release_session(args)
    if args.command == "status":
        return print_status(args.limit)
    if args.command == "wake-up":
        return run_wakeup(args)
    if args.command == "idea":
        if args.idea_command == "add":
            return run_idea_add(args)
        if args.idea_command == "triage":
            return run_idea_triage(args)
        if args.idea_command == "list":
            return run_idea_list(args)
        raise SystemExit(f"Unknown idea command: {args.idea_command}")
    if args.command == "im":
        if args.im_command == "send":
            return run_im_send(args)
        if args.im_command == "peek":
            return run_im_peek(args)
        if args.im_command == "ack":
            return run_im_ack(args)
        if args.im_command == "archive":
            return run_im_archive(args)
        if args.im_command == "interpret":
            return run_im_interpret(args)
        if args.im_command == "route":
            return run_im_route(args)
        if args.im_command == "gc":
            return run_im_gc(args)
        raise SystemExit(f"Unknown im command: {args.im_command}")
    raise SystemExit(f"Unknown command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
