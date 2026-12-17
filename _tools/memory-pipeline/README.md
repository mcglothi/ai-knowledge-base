# Memory Pipeline CLI

**Last Updated:** 2026-12-17
**Summary:** Runtime memory tooling for candidate generation, autonomous reorg, temporal graphing, retrieval evaluation, metadata validation, chunk-aware write previews, scratchpads, and nightly maintenance.

## Python environment

From the repository root, use an isolated Python environment for the pipeline.

```bash
python3 -m venv _tools/memory-pipeline/.venv
source _tools/memory-pipeline/.venv/bin/activate
python -m pip install -r _tools/memory-pipeline/requirements.txt
python _tools/memory-pipeline/doctor.py
```

Candidate files require PyYAML. For optional semantic search, install
`requirements-semantic.txt` from the same directory in that environment.
The first semantic run downloads an encoder. Use `--no-semantic` for keyword
search. An explicit hybrid or semantic request fails if its backend is missing.
The MCP search server has a separate environment.

## Core Commands

```bash
python3 _tools/memory-pipeline/runtime_cli.py hud
python3 _tools/memory-pipeline/runtime_cli.py prompt
python3 _tools/memory-pipeline/runtime_cli.py status
python3 _tools/memory-pipeline/runtime_cli.py im send --from "Codex CLI" --to "Gemini CLI" --summary "FYI: failing test" --body "Details + repro" --severity warn
python3 _tools/memory-pipeline/runtime_cli.py im peek --agent "Gemini CLI" --limit 10
python3 _tools/memory-pipeline/runtime_cli.py im peek --agent "Gemini CLI" --new --include-broadcast --mark-seen
python3 _tools/memory-pipeline/runtime_cli.py im ack --agent "Gemini CLI" --all --include-broadcast
python3 _tools/memory-pipeline/runtime_cli.py im archive --agent "Gemini CLI" --all-acked
python3 _tools/memory-pipeline/runtime_cli.py im gc --max-inbox 50 --max-age-days 14
python3 _tools/memory-pipeline/runtime_cli.py im interpret --text "check out what gemini is working on and if you see problems let him know"
python3 _tools/memory-pipeline/runtime_cli.py im route --dry-run --text "let claude know: CI is red"
python3 _tools/memory-pipeline/runtime_cli.py claim-session --agent "Codex CLI" --repo AIKB --scope 'docs/*' --task "Refine onboarding"
python3 _tools/memory-pipeline/runtime_cli.py release-session --agent "Codex CLI"
python3 _tools/memory-pipeline/runtime_cli.py check-repo --path ~/code/ai-knowledge-base
python3 _tools/memory-pipeline/runtime_cli.py closeout --phrase "lets wrap up for now" --note "Paused after review"
python3 _tools/memory-pipeline/runtime_cli.py focus set --task "Tighten retrieval policy" --verify "Run runtime_cli.py hud and confirm focus state appears"
python3 _tools/memory-pipeline/runtime_cli.py focus show
python3 _tools/memory-pipeline/runtime_cli.py idea add --source cli --text "Quick thought to triage later"   # -> ideas/inbox/YYYY-MM-DD/*.md
python3 _tools/memory-pipeline/runtime_cli.py idea list            # open ideas (--status all|closed|follow-up|promoted, --json)
python3 _tools/memory-pipeline/runtime_cli.py idea triage --path ideas/inbox/<date>/<note>.md --status closed
python3 _tools/memory-pipeline/runtime_cli.py focus clear
python3 _tools/memory-pipeline/runtime_cli.py capture --agent codex --session-id demo --type decision --project projects/my-project.md --summary "example"
python3 _tools/memory-pipeline/approvals_cli.py add --agent "Codex CLI" --project "AIKB" --action "Adopt new retrieval policy" --notes "Needs operator sign-off"
python3 _tools/memory-pipeline/approvals_cli.py list
python3 _tools/memory-pipeline/approvals_cli.py resolve --index 1 --status Approved --notes "Approved by operator"
bash _tools/memory-pipeline/install_zsh_hooks.sh
python3 _tools/memory-pipeline/ingest_runtime.py --agent codex --session-id demo --type decision --project projects/my-project.md --summary "example"
python3 _tools/memory-pipeline/build_candidates.py --date 2026-03-06
python3 _tools/memory-pipeline/review_candidates.py --id cand_20260306_001 --status approved --reviewer operator --notes "validated"
python3 _tools/memory-pipeline/memory_search.py --query "promotion policy" --as-of 2026-03-01 --limit 8
python3 _tools/memory-pipeline/eval_memory_search.py --k 5
python3 _tools/memory-pipeline/validate_memory_metadata.py
python3 _tools/memory-pipeline/write_gateway.py --path projects/my-project.md --chunk-id projects/my-project.md#my-project --mode append-to-section --text "## Example" 
python3 _tools/memory-pipeline/conflict_scan.py --scope all
```

## New Intelligence Features

```bash
# Autonomous memory reorg suggestions + queue sync
python3 _tools/memory-pipeline/autonomous_reorg.py --min-similarity 0.65 --stale-days 180
python3 _tools/memory-pipeline/queue_reorg_suggestions.py

# Virtual RAM blocks (scratchpads)
python3 _tools/memory-pipeline/scratchpad.py --action create --session-id codex-abc --title "Mid-session notes"
python3 _tools/memory-pipeline/scratchpad.py --action append --session-id codex-abc --text "Need to recheck DNS path"
python3 _tools/memory-pipeline/scratchpad.py --action close --session-id codex-abc

# Temporal knowledge graph
python3 _tools/memory-pipeline/build_temporal_graph.py
python3 _tools/memory-pipeline/query_temporal_graph.py --node example-host --after 2026-01-01 --limit 10

# Context compaction for older event logs
python3 _tools/memory-pipeline/compact_events.py --older-than-days 21
python3 _tools/memory-pipeline/compact_events.py --older-than-days 21 --archive-raw

# Nightly dream-cycle consolidation
python3 _tools/memory-pipeline/dream_cycle.py --date 2026-03-21

# Nightly orchestrator (runs candidates, dream cycle, reorg, queue sync, graph build, compaction)
python3 _tools/memory-pipeline/nightly_maintenance.py
```

## Session Hooks

Claude Code hooks: `Stop` -> `aikb-session-stop.sh --turn` (every reply; keeps the claim). `SessionEnd` -> full closeout plus release.

## Scheduler Hook (macOS launchd)

> **Run nightly maintenance on one machine only.** It writes derived artifacts (graph, dreams, queue). If two machines both run it, their commits conflict and block the session-stop push. Pick one always-on host; other machines just sync.

```bash
bash _tools/memory-pipeline/install_nightly_launchd.sh
# Manual trigger after install:
launchctl start net.aikb.nightly-maintenance
```

## Cron Hook (Linux/macOS)

```bash
bash _tools/memory-pipeline/install_nightly_cron.sh
# override schedule if needed:
SCHEDULE_HOUR=3 SCHEDULE_MINUTE=10 bash _tools/memory-pipeline/install_nightly_cron.sh
```

## Shutdown Hook (Linux systemd)

```bash
bash _tools/memory-pipeline/install_shutdown_service.sh
systemctl status aikb-shutdown-finalize.service --no-pager
```

- If the shutdown finalizer exits immediately under systemd, check whether `HOME` is set in the service environment.
- A prior failure mode came from launching the hook under `set -u` without `HOME`, which caused shell expansion to abort before any useful work ran.
- `install_shutdown_service.sh` now writes `Environment=HOME=...`, and `shutdown_finalize.sh` also falls back to `$HOME` when `HOME` is missing.

## Notes

- `runtime_cli.py` is the operator-facing front door for runtime memory. `hud` provides a compact session view for daily use, `status` gives the fuller runtime breakdown, `focus` sets the current objective and next verification step for the HUD, and `capture` wraps one-off event logging behind a cleaner command surface.
- `claim-session` and `release-session` provide a mechanical way to register or clear `_agents/active.md` rows so repo/scope claims do not rely on hand-edited markdown.
- `check-repo` compares a dirty repo against `_agents/active.md` claims and highlights possible in-flight or crash-recovery work before you edit over it.
- `closeout` captures a structured end-of-session runtime event with repo cleanliness, queue/approval counts, branch/cwd context, and the active task/focus state. This is the preferred automatic path when the operator uses a wrap-up phrase.
- `prompt` prints a compact one-line status segment suitable for shell prompts or tmux status bars.
- `approvals_cli.py` manages `_pending_approvals.md` so the HUD approval count and recent approval rows are driven by a real operator workflow instead of manual markdown edits.
- `hud` surfaces operator context including the current working directory, local branch, session age estimate, a simple context meter, and memory/activity breakdowns sourced from live AIKB runtime data.
- `aikb-shell-hooks.zsh` is an opt-in zsh hook pack for high-signal command capture. It is intentionally conservative: successful high-signal commands are logged as `change` events with `promote_hint=ignore`, while failed high-signal commands are logged as `blocker` candidates.
- Install shell hooks with `bash _tools/memory-pipeline/install_zsh_hooks.sh`.
- To show the prompt segment in zsh after sourcing the hooks:
  - `export AIKB_PROMPT_ENABLE=1`
  - optional: `export AIKB_PROMPT_MODE=rprompt` or `export AIKB_PROMPT_MODE=prompt`
- `build_candidates.py` scores candidates with an optional `promotion_gate.py` plugin (exposing `judge_batch()`) when one is present; without it candidates are written ungated. `--no-fact-extraction` is accepted for compatibility and does nothing.
- `noise_filters.py` holds one definition of what is not a memory: `TELEMETRY_TYPES` (event types that carry no knowledge), `unwrap_summary` (strips the `closeout` envelope's session counters, keeping the operator's `note=`), and `looks_like_structured_payload` (rejects serialized machine state — tool-result envelopes, file-history snapshots, dict/list reprs — which was otherwise filed as durable facts and procedures). `dream_cycle.py` applies all three at intake.
- `dream_cycle.py` emits non-canonical nightly memory artifacts in `_runtime/dreams/`, including a markdown summary plus JSONL files for facts, procedures, preferences, and rejected/noisy items.
- Memory Core is an optional external proposal service, not part of this template. `dream_cycle.py` and `proposals_cli.py` use it only when `MEMORY_CORE_URL` (or `.aikb-config.d/MEMORY_CORE_URL`) is set. The API key comes from `--api-key`, `$MMC_API_KEY`, or the output of `$MMC_API_KEY_COMMAND` (any secrets-manager command, run without a shell).
- `dream_cycle.py` can ingest live Memory Core proposals by status, fall back to local proposal fixtures when the API is unavailable, and writes contradiction snapshots to `_runtime/conflicts/dream-YYYY-MM-DD.json`.
- `dream_cycle.py` now applies a lightweight canonical signal score so durable project/domain docs outrank repo-maintenance churn when summarizing recent canonical git changes.
- `dream_cycle.py` now uses target-file hints, proposal kinds, and imperative/procedure phrasing to better separate `fact`, `procedure`, and `preference` memories.
- `dream_cycle.py` now emits `dream-bundles-YYYY-MM-DD.json` and `dream-quality-YYYY-MM-DD.json` so the nightly pass can cluster related memories and score the quality of each dream run in a portable, public-template-friendly format.
- `dream_cycle.py` now emits `dream-distilled-YYYY-MM-DD.md`, a human-readable synthesis of what the system learned, what procedures to keep, what preferences to preserve, and what noise it rejected.
- `memory_search.py` supports hybrid keyword+semantic ranking, explicit date windows (`--as-of`, `--before`, `--after`), and indexes Markdown, YAML, Python, and shell files outside `_runtime/`.
- `eval_memory_search.py` benchmarks `memory_search.py` against `_runtime/benchmarks/search-eval-set.json` and writes a dated markdown report.
- `validate_memory_metadata.py` checks title/header/frontmatter consistency and can run in warning-only or strict-frontmatter mode.
- `write_gateway.py` previews or applies chunk-aware markdown edits using `path` + `chunk_id`, updates `Last Updated`, and keeps writes inside the AIKB root.
- `autonomous_reorg.py` output is queued into `_runtime/promotion-queue.md` through `queue_reorg_suggestions.py`.
- `compact_events.py --archive-raw` compresses older `events/*.ndjson` into `events/archive/*.ndjson.gz` and writes summaries to `events/compacted/*.json`.
