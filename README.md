![AIKB · AI Knowledge Base — Switch tools. Keep your place.](_branding/orbit-ice.png)

# AIKB · AI Knowledge Base

**Shared memory for your AI tools, in files you control.** Save project decisions, open questions and next steps in a Git repository. Connect another assistant and ask it to pick up where you left off.

[Website](https://mcglothi.github.io/ai-knowledge-base/) · [Quick start](#quick-start) · [Try a handoff](#try-a-handoff) · [Supported tools](#ai-tool-compatibility) · [Feature status](#feature-status) · [Documentation](#documentation)

## Quick start

Choose one setup path. On Windows, start with the [WSL guide](docs/windows-wsl.md).

### Set up with an agent

Paste this into Claude Code, Codex CLI or another agent with GitHub and terminal access. Review the settings it proposes.

```text
Read https://github.com/mcglothi/ai-knowledge-base#readme and help me set up AIKB. Check for an existing setup first. If I’m starting fresh, create a private AIKB repo from the template and clone it. Follow the onboarding guide in my copy, ask which tools I use and show me the configuration before applying it. Then help me test recall.
```

### Install manually

With Git and an authenticated GitHub CLI, run these commands and follow the installer prompts.

```bash
gh repo create AIKB --template mcglothi/ai-knowledge-base --private --clone
cd AIKB && chmod +x install.sh && ./install.sh
```

Follow the [setup guide](docs/getting-started.md) to finish connecting your first tool. You can also [create a private copy on GitHub](https://github.com/mcglothi/ai-knowledge-base/generate) and clone it yourself.

## Try a handoff

On Friday you agree on a pilot with Claude Code. On Monday you open Codex. Was the pilot two weeks or a month?

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="_branding/handoff-still.png">
  <img src="_branding/handoff.gif" width="900" alt="Example handoff. Claude Code saves a 30-day pilot plan in rollout.md. Codex reads the same note and cites it on Monday.">
</picture>

1. **Save the decision.** Ask Claude Code to write “Run the pilot for 30 days and review feedback before expanding” in `rollout.md`. Say “Let’s wrap up.”
2. **Check the source.** Open the file yourself. If you switch machines, commit and sync the change first.
3. **Test recall.** In a new Codex session connected to the same project, ask “How long is the pilot? Show me the source.” Check the answer against the note.

[Open the animation](_branding/handoff.gif) · [View the still frame](_branding/handoff-still.png)

This example uses two assistants. You can also try it with one assistant in two separate sessions.

## How it works

| When you… | What AIKB does |
| --- | --- |
| Start a session | Gives a configured assistant a briefing on recent work and open decisions. |
| Ask about earlier work | Searches saved notes by keyword or, when configured, by meaning. |
| Record a decision | Lets the assistant save context and propose updates for review. |
| Wrap up | Captures where you stopped. Automatic closeout depends on the tool and its hooks. |

<details>
<summary>Where decisions and session notes live</summary>

- `_index.md` points to projects and `_state.yaml` tracks time-sensitive items.
- `projects/` holds project notes. Keep personal context in `personal/` within your private copy.
- `_runtime/events/` records session observations. Review proposed updates in `_runtime/candidates/` before adding them to project notes.
- `_pending_approvals.md` lists decisions that need human review.

See the [product boundaries](docs/product-boundaries.md) and [extension model](docs/extension-model.md) for optional components.

</details>

### Working with a team

Start with one shared project. Decide who can read, edit and review the notes. Keep personal files in a separate repository and review changes before sharing them.

Local storage alone does not keep information on your machine. Git remotes receive the commits you push, and connected assistants may send context to their providers. Keep credentials out of notes and review the [secrets guide](docs/secrets-management.md).

## AI tool compatibility

Start with Claude Code, Codex CLI or Gemini CLI. AIKB also has integrations for Copilot, Cursor, OpenCode, Codex App, Goose and Hermes. Configuration and automatic capture vary by tool.

<details>
<summary>Compare setup and access for all nine tools</summary>

| Tool | Integration | AIKB Access Mode |
|------|-------------|-----------------|
| Claude Code | `~/.claude/CLAUDE.md` auto-loaded | Local clone or GitHub MCP |
| Gemini CLI | `~/.gemini/GEMINI.md` auto-loaded | Local clone or GitHub MCP |
| Codex CLI | `AGENTS.md` in project root | Local clone (or MCP if configured) |
| GitHub Copilot | `.github/copilot-instructions.md` in project root | Local workspace context |
| OpenCode | `instructions` array in `~/.config/opencode/opencode.json` | Local clone or GitHub MCP |
| Cursor | User Rules (Settings UI) | Local clone |
| Codex App | Personal plugin + skill (`_agents/codex-app.md`) | Local `aikb-search` MCP tools |
| Goose | Overlay `_agents/v2/goose.overlay.md` (configure by hand) | Local `aikb-search` stdio extension |
| Hermes | Overlay `_agents/v2/hermes.overlay.md` (configure by hand) | Local `aikb-search` stdio server |

</details>

## Feature status

Session briefings, manual capture, review and search are stable. Agent messaging and template updates are in beta. Cross-agent activity awareness and background consolidation are experimental.

<details>
<summary>View the full feature and maturity table</summary>

| Feature | Maturity | How it shows up in practice |
|---------|----------|----------------------------|
| Session start briefing + IM inbox check | ✅ Stable | Ask the agent to **wake up**, or just begin a normal session and let it orient itself |
| Manual memory capture | ✅ Stable | Say **"remember that..."** when you make a durable decision or learn something important |
| In-session memory writes (MCP) | ✅ Stable | The agent can save durable memories during work without you editing files directly |
| Session HUD | ✅ Stable | Ask **"what's the current state?"** or **"what was I working on?"** |
| Candidate pipeline | ✅ Stable | AIKB stages raw runtime signal and turns it into reviewable memory updates behind the scenes |
| Interactive candidate review | ✅ Stable | Power-user or maintainer workflow for reviewing queued memory updates |
| Session closeout capture | ✅ Stable | Say **"Let's wrap up"** before you end or clear a session |
| Claude Code Stop hook | ✅ Stable | Closeout can happen automatically at the end of a Claude Code session once configured |
| Gemini CLI Stop hook | 🧪 Beta | Closeout can happen automatically at the end of a Gemini CLI session once configured |
| Codex closeout workaround | 🧪 Beta | Use the wrapper or say **"Let's wrap up"** before the session is cleared (Codex has no native stop hook) |
| Keyword search | ✅ Stable | The agent can look up prior context instead of asking you to restate it |
| Semantic / hybrid search | ✅ Stable | The agent can retrieve relevant context even when the wording changes |
| MCP search tool | ✅ Stable | AIKB can answer questions like **"what did we decide about auth?"** from memory |
| Retention policy enforcement | 🧪 Beta | Helps maintainers keep stale or low-value memory from piling up over time |
| Operator intents / runbooks | 🧪 Beta | You can teach shorthand workflows once, then reuse them naturally in conversation |
| Template sync / self-update | 🧪 Beta | Existing AIKB instances can pull framework improvements without overwriting personal content |
| Nightly maintenance | 🧪 Beta | Optional background cleanup and housekeeping for mature AIKB instances |
| Mind Meld (cross-agent awareness) | 🔬 Experimental | Agents can see what neighboring agents are doing and avoid duplicate work |
| Agent IM (cross-agent + self-messaging) | 🧪 Beta | Agents can leave notes for each other — or for their future selves — across sessions |
| Dream cycle consolidation | 🔬 Experimental (optional extension) | Optional background summarization and consolidation layer for power users |

</details>

## Staying up to date

Check setup with `python3 _tools/memory-pipeline/doctor.py --onboarding`. After installation, use `./sync.sh --check` to look for framework updates. Review your working tree before running `./sync.sh`, which can update instructions and commit the changes.

## Documentation

| Get connected | Work with memory | Maintain your setup |
| --- | --- | --- |
| [Installation](docs/getting-started.md) | [Daily workflow](docs/operator-loop.md) | [Secrets](docs/secrets-management.md) |
| [Codex App](docs/codex-app-integration.md) | [Search](docs/search-setup.md) | [Closeout hooks](docs/stop-hook-setup.md) |
| [MCP tools](docs/mcp-setup.md) | [Agent messages](docs/agent-im.md) | [Windows & WSL](docs/windows-wsl.md) |

[MIT license](LICENSE) · [Report an issue](https://github.com/mcglothi/ai-knowledge-base/issues) · [Back to quick start ↑](#quick-start)
