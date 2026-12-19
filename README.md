![AIKB · AI Knowledge Base — Switch tools. Keep your place.](_branding/orbit-ice.png)

# AIKB · AI Knowledge Base

**Give your AI tools a shared memory.** Keep decisions, open questions and next steps in files you control. When you change assistants or come back after a break, pick up where you left off.

AIKB is an open-source template for a private Git repository. You can ask a connected assistant to save a decision in plain language, read the note yourself and see how it changes over time.

[Website](https://mcglothi.github.io/ai-knowledge-base/) · [Try a handoff](#try-a-handoff) · [Quick start](#quick-start) · [Supported tools](#ai-tool-compatibility) · [Feature status](#feature-status) · [Documentation](#documentation)

## Try a handoff

**One decision. Two sessions.** On Friday you agree on a pilot. On Monday you open a different assistant. Was the pilot two weeks or a month?

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="_branding/handoff-still.png">
  <img src="_branding/handoff.gif" width="900" alt="Illustrative handoff. Claude Code saves a 30-day pilot plan on Friday. On Monday, Codex finds the plan and the reminder to review client feedback before expanding.">
</picture>

1. **Friday · Save.** Ask Claude Code, “Please save our decision to run the pilot for 30 days and review feedback before we expand.”
2. **Project note · Review.** Read the saved plan and correct anything that’s missing. If you’re switching machines, sync the project first.
3. **Monday · Recall.** Ask Codex, “How long did we agree to run the pilot? Show me the note.” Check the answer against Friday’s plan.

[Try the interactive example](https://mcglothi.github.io/ai-knowledge-base/#story) · [View the still image](_branding/handoff-still.png)

You can also try this with one assistant in two separate sessions. Each assistant needs access to the same project.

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

## Where AIKB fits

A client extends the pilot from 30 to 60 days. Save the new deadline and the reason once. A teammate using another connected assistant can now draft the next update with the revised date, your usual format and the questions still open.

AIKB brings those pieces together in readable Markdown notes. Git keeps the history of committed changes. Search helps you find the decision again, and a session briefing gives your next assistant a place to start.

[Explore how AIKB fits alongside other memory tools](https://mcglothi.github.io/ai-knowledge-base/#compare)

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
