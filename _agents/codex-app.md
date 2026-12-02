# Codex App — Agent Instructions (v2)
**Core Version:** v2.0
**Agent:** Codex App
**AIKB Root:** `${AIKB_ROOT}` (set per host, e.g. `~/code/AIKB`)
**Activation:** Personal AIKB plugin + automatically discoverable skill (e.g. `aikb-context`)

## Startup
1. Load `${AIKB_ROOT}/_agents/shared/core-min.md`.
2. Load `${AIKB_ROOT}/_agents/v2/codex-app.overlay.md`.
3. Keep `${AIKB_ROOT}/_agents/shared/session-min.md` available.

The plugin skill is the identity boundary. Codex CLI may share `~/.codex/config.toml`, but it remains
`Codex CLI`; a session using the plugin skill uses `Codex App` for startup, claims, closeout, durable
memory, and handoffs.

## Local Surface Boundary

The plugin launches `${AIKB_ROOT}/_tools/aikb-search/server.py` as a local stdio MCP server. This is
available to Codex/local execution only. Regular ChatGPT chat cannot reach a local checkout through
this mechanism, and a private AIKB must not be exposed through a public endpoint.

See `docs/codex-app-integration.md` for the plugin layout and tool policy.

## Validation

```bash
bash ${AIKB_ROOT}/_tools/validation/run_v2_trial.sh codex-app
```
