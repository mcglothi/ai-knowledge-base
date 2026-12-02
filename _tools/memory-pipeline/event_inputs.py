"""Read local events and GitHub-delivered per-machine exports. Last Updated: 2026-09-08."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def paths_for_date(root: Path, date: str) -> list[Path]:
    paths = [root / "_runtime/events" / f"{date}.ndjson"]
    paths.extend(sorted((root / "_runtime/incoming").glob(f"*/{date}.ndjson")))
    return [path for path in paths if path.exists()]


def load_events(root: Path, date: str) -> list[dict]:
    events = {}
    for path in paths_for_date(root, date):
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"[event_inputs] skipping malformed line {path}:{lineno}: {exc.msg}", file=sys.stderr)
                continue
            if not isinstance(event, dict):
                print(f"[event_inputs] skipping non-object line {path}:{lineno}", file=sys.stderr)
                continue
            key = event.get("id") or json.dumps(event, sort_keys=True)
            events[key] = event
    return sorted(events.values(), key=lambda event: (event.get("ts_utc", ""), event.get("id", "")))
