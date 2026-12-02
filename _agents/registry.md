# AI Tool Registry

**Last Updated:** 2026-10-20
**Purpose:** Capabilities and gotchas for each AI tool in use. Read this when working in a multi-agent setup to understand what each tool can and cannot do.

---

## Tool Comparison

| Tool | AIKB Access | Can Write | MCP Support | Context Limit | Best For |
|------|-------------|-----------|-------------|---------------|----------|
| Claude Code | Local clone or MCP | Yes | Yes | Large | Terminal/code tasks, long sessions |
| Gemini CLI | Local clone or MCP | Yes | Yes | Large | Terminal/code tasks |
| Codex CLI | Local clone (or MCP if configured) | Yes | Yes | Large | Code edits with repo-scoped instructions |
| Codex App | Local clone through a personal plugin + `aikb-search` MCP | Yes, approval-gated | Yes | Large | Desktop Codex tasks with AIKB context |
| GitHub Copilot | Repo instructions + local workspace | Yes (IDE) | No | Medium | Inline IDE help with repo-native context |
| OpenCode | Local clone or MCP | Yes | Yes | Large | Terminal/code tasks, multi-provider, local models |
| Cursor | Local clone | Yes (manual) | No (without config) | Large | IDE-integrated coding |
| Goose | Local clone + MCP (`aikb-search` extension) | Yes | Yes | Large | Desktop/CLI agent, recipes, orchestration |
| Hermes | Local clone + MCP | Yes | Yes | Medium–Large (model-dependent) | Self-hosted / local-model agent; cron and webhooks |
| ChatGPT | Paste only | No (manual) | No | Medium | Ideation, writing, one-off questions |
| Google Gemini | Paste only | No (manual) | No | Large | Research, writing |
| Grok | Paste only | No (manual) | No | Medium | Quick lookups |

---

## Per-tool Notes

### Claude Code
- Reads `~/.claude/CLAUDE.md` automatically at startup
- Supports MCP servers — can read/write AIKB programmatically via `github-aikb` MCP
- Checkpoint commit support built into instructions
- Best tool for long, complex sessions with AIKB updates

### Gemini CLI
- Reads `~/.gemini/GEMINI.md` automatically at startup
- Supports MCP servers
- Similar capability profile to Claude Code

### Codex CLI
- Reads repository-level `AGENTS.md` instructions (project-scoped)
- Can read/write local AIKB files when working in a repo with AIKB access
- Supports MCP tools when configured in the runtime
- Best for repository-specific coding workflows where instructions should travel with the project

### Codex App
- Codex App and Codex CLI can share `~/.codex/config.toml`, so config location can't tell them apart. Use a personal plugin skill (e.g. `aikb-context`) as the identity boundary: a session that loads it is `Codex App`; plain CLI sessions stay `Codex CLI`
- The plugin's `.mcp.json` launches the local `aikb-search` stdio server (`<AIKB_ROOT>/_tools/aikb-search/.venv/bin/python <AIKB_ROOT>/_tools/aikb-search/server.py`) for `aikb_search` / `aikb_remember` and the lifecycle tools below
- Keep write-capable tools approval-gated; only read-only `aikb_search` should run without a prompt
- `aikb-search` also exposes bounded Codex App lifecycle tools with the identity fixed to `Codex App`: `aikb_startup_context`, `aikb_session_claim`, `aikb_session_release`, `aikb_session_closeout`, `aikb_handoff_send`. They call `runtime_cli.py` with argument arrays, refuse credential-shaped input, and keep handoff recipients to known agents. Overlay: `_agents/v2/codex-app.overlay.md` (dispatch key `codex-app`); see `docs/codex-app-integration.md`
- Regular ChatGPT chat cannot launch local stdio MCP servers; do not publish or tunnel a private AIKB to work around that boundary

### GitHub Copilot
- Reads `.github/copilot-instructions.md` from each repository
- No AIKB MCP/write workflow by default; relies on local workspace files and IDE context
- Sync from `_agents/copilot.md` with `./sync-agents.sh --agent copilot /path/to/project`
- Best for lightweight inline edits where repo-native instructions should follow the project

### OpenCode
- Terminal TUI with multi-provider support (Anthropic, OpenAI, Google, local Ollama, and any OpenAI-compatible endpoint)
- Does **not** auto-discover a global instruction file — requires explicit `instructions` array in `~/.config/opencode/opencode.json`
- Supports MCP servers configured in `opencode.json` under the `mcp` key
- Multiple agent modes: `build` (default), `plan`, `general`, `explore` — AIKB context applies to all modes
- No native Stop hook; use the shared `aikb-session-stop.sh` wrapper or run it manually
- Project-level `opencode.json` overrides the global config — AIKB instructions may not load inside projects that have their own config unless explicitly included
- `github-aikb` MCP requires `GITHUB_TOKEN` in the `env` block; missing token silently fails

### Goose
- Overlay: `_agents/v2/goose.overlay.md` (dispatch key `goose`)
- Config: `~/.config/goose/config.yaml`; add `aikb-search` as a stdio extension pinned to the search venv (`cmd: <AIKB_ROOT>/_tools/aikb-search/.venv/bin/python`, `args: [<AIKB_ROOT>/_tools/aikb-search/server.py]`, `type: stdio`, `enabled: true`) → `aikb_search`, `aikb_remember`
- Pinning the venv Python avoids import errors (`fastembed`, `fastmcp`) from PATH or `uv run` drift; restart Goose after config changes
- No native Stop hook: close out manually with `runtime_cli.py closeout --agent "Goose"` + `release-session --agent "Goose"`

### Hermes
- Overlay: `_agents/v2/hermes.overlay.md` (dispatch key `hermes`)
- Instructions: append an AIKB workflow section (startup, loading, writing, shutdown phrases, mind meld) to Hermes' persona file (`~/.hermes/SOUL.md`). Hermes also auto-loads `.hermes.md` → `AGENTS.md` → `CLAUDE.md` → `.cursorrules` from the working dir (first match wins)
- MCP servers go in `~/.hermes/config.yaml` (`mcp_servers`); add `aikb-search` (and optionally `github-aikb`) there
- Model-agnostic: point it at any OpenAI-compatible endpoint. A stable model alias keeps AIKB config unchanged when the backend model is swapped
- No native Stop hook: wrap `hermes` in a shell function that runs `wake-up` + `claim-session` before and `closeout` + `release-session` after, or run them manually. Use one consistent agent label (e.g. `Hermes`) for claims and IM
- `hermes cron` / `hermes webhook` can run scheduled AIKB tasks

### Cursor
- Reads User Rules from settings — paste `_agents/cursor.md` there
- Can read local AIKB files via filesystem; cannot push commits without terminal access
- Best for code-focused sessions where you're already in the IDE

### ChatGPT, Gemini (web), Grok
- UI-configured only; no filesystem or MCP access
- Session workflow: paste `_index.md` (or relevant sections) at session start
- At session end: ask for AIKB update suggestions, paste them manually into files
- These tools cannot maintain AIKB independently — human-in-the-loop required

---

## Multi-agent Coordination

When multiple agents are active on the same AIKB:
1. Check `active.md` — if another agent is listed with a recent timestamp, pull before writing
2. Write in small, focused commits to minimize merge conflicts
3. Each agent writes only to files relevant to its current task
