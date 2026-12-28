# Codex App AIKB Integration

> This page covers **AIKB 1.x**. For the desktop app in beta, see [Getting started with AIKB 2.0](getting-started.md).

**Status:** Optional local integration

## Source of Truth

- Agent entrypoint: `_agents/codex-app.md`
- v2 overlay: `_agents/v2/codex-app.overlay.md`
- dispatch key: `codex-app` in `_agents/v2/dispatch.yaml`
- MCP implementation: `_tools/aikb-search/server.py`
- personal plugin: e.g. `~/plugins/aikb` (a skill such as `aikb-context` plus a `.mcp.json`)
- personal marketplace: e.g. `~/.agents/plugins/marketplace.json`

The personal plugin's automatically discoverable skill is the activation boundary for the
`Codex App` identity. This is deliberate: Codex App and Codex CLI can share `~/.codex/config.toml`,
so configuration location cannot distinguish the agents. Codex CLI keeps its `Codex CLI` identity;
a session using the plugin skill uses `Codex App` for startup context, session claims, durable
memory, closeout, and AIKB IM.

## Tool Policy

The plugin's `.mcp.json` launches the local stdio server with absolute paths:

```text
<AIKB_ROOT>/_tools/aikb-search/.venv/bin/python
<AIKB_ROOT>/_tools/aikb-search/server.py
```

`aikb_search` advertises the MCP read-only annotation. Configure Codex with the `writes` approval
mode for that server so annotated read-only tools run without a prompt. Keep the default `prompt`
for everything else, so `aikb_remember`, feedback/suppression/compaction, startup context (which
advances IM seen state), session changes, closeout capture, and handoff messages stay
approval-gated. A standalone `mcp_servers.aikb-search` registration can remain alongside the
plugin-provided server.

## Bounded Codex App Operations

- `aikb_startup_context`: fixed `Codex App` identity and compact wake-up limits; may mark surfaced IM as seen
- `aikb_session_claim`: fixed identity and mode; bounded repo, scope, and task fields
- `aikb_session_release`: releases only the current host's `Codex App` claim
- `aikb_session_closeout`: bounded optional note/project; returns only the event identifier
- `aikb_handoff_send`: fixed sender, known-agent recipient allowlist, bounded fields, and no CC/broadcast routing

All wrappers call `runtime_cli.py` with argument arrays and no shell interpolation. Credential-shaped
arguments are refused, runtime failures do not echo subprocess stderr, and returned runtime context
is passed through AIKB redaction.

## Surface Boundary

This integration is for Codex/local execution, where a local stdio MCP subprocess can reach the
AIKB checkout. Regular ChatGPT chat does not have this local stdio path. Do not expose a private
AIKB through a public MCP endpoint to bridge that limitation.

## Validation

```bash
python3 -m unittest discover _tools/aikb-search/tests -v
bash _tools/validation/run_v2_trial.sh codex-app
```
