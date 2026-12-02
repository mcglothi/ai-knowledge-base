"""Read local events and GitHub-delivered per-machine exports. Last Updated: 2026-09-08."""
from __future__ import annotations

import json
from pathlib import Path


def paths_for_date(root: Path, date: str) -> list[Path]:
    paths = [root / "_runtime/events" / f"{date}.ndjson"]
    paths.extend(sorted((root / "_runtime/incoming").glob(f"*/{date}.ndjson")))
    return [path for path in paths if path.exists()]


def load_events(root: Path, date: str) -> list[dict]:
    events = {}
    for path in paths_for_date(root, date):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            if not isinstance(event, dict):
                raise ValueError(f"Event must be an object: {path}")
            key = event.get("id") or json.dumps(event, sort_keys=True)
            events[key] = event
    return sorted(events.values(), key=lambda event: (event.get("ts_utc", ""), event.get("id", "")))
