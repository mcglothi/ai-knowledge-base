# Getting Started with AIKB 1.x

> This guide covers **AIKB 1.x**, the stable template. For the desktop app in beta, see [Getting started with AIKB 2.0](getting-started.md).

**Last Updated:** 2026-04-29

Setup from scratch.

**Already have a private AIKB and just need to add a machine?** Clone your repo on the
new machine and run `./install.sh` there — it detects the existing `origin`, pre-fills
your settings, and writes a machine profile for the new hostname. You do not need to
repeat Steps 4-5.

## Pick Your Path
| I use... | Setup |
|----------|--------|
| Claude Code or Gemini CLI | Follow this guide top to bottom |
| Codex CLI | Steps 1–3, then add `AGENTS.md` to each workspace |
| Cursor or OpenCode | Steps 1–3, then see Cursor/OpenCode section |
| Microsoft Copilot Studio | Steps 1–3, then [MS Copilot Studio connector setup →](mscs-connector-setup.md) (Windows/no-WSL lane supported) |
| Windows | [WSL guide first →](windows-wsl.md) |

## Step 1 — Create your private repo

**Option A (recommended):**
1. Click **Use this template** → name it `AIKB` → set **Private** → **Create repository**
2. `git clone https://github.com/YOUR_USERNAME/AIKB.git ~/code/AIKB`

**Option B:** `gh repo create AIKB --template mcglothi/ai-knowledge-base --private --clone`

Windows: clone inside WSL filesystem (not `/mnt/c/...`). See [windows-wsl.md](windows-wsl.md).

## Step 2 — Run setup

**Option A — let your agent do it (fastest).** Open the cloned repo in Claude Code or
Codex CLI and say:

> set up my AIKB

The repo's `CLAUDE.md` / `AGENTS.md` detects that setup hasn't run, loads
[`docs/playbooks/onboarding.md`](playbooks/onboarding.md), asks which tools you use,
runs the installer for you, and then **interviews you and writes your profile** —
which is Steps 3 and 4 below. Confirm the config when it shows you the summary.

**Option B — run it yourself:**
```bash
chmod +x install.sh && ./install.sh
```
Asks for GitHub username, repo name, local path → substitutes into agent files → optionally copies to `~/.claude/CLAUDE.md` and `~/.gemini/GEMINI.md`.
If cloned from your GitHub repo first, `install.sh` pre-fills from `origin`.

**Scripted / CI:** the installer is also non-interactive.
```bash
python3 install.py --print-schema              # accepted fields
python3 install.py --config setup.json --dry-run
python3 install.py --config setup.json
```

**Check setup status at any time:**
```bash
python3 _tools/memory-pipeline/doctor.py --onboarding
```

Optional walkthroughs: `bash _tools/tutorial.sh` · `bash _tools/feature-tour.sh`

## Step 3 — Configure your AI tool

AIKB is meant for agentic tools that can load instructions, read files, search memory, and participate in session lifecycle workflows. It is not primarily designed around web UI chatbots.

**Claude Code:** `cp ~/code/AIKB/_agents/claude-code.md ~/.claude/CLAUDE.md`
Optional GitHub MCP for remote access: [docs/mcp-setup.md](mcp-setup.md)

**Gemini CLI:** `cp ~/code/AIKB/_agents/gemini-cli.md ~/.gemini/GEMINI.md`

**Codex CLI:** `cp ~/code/AIKB/_agents/codex.md /path/to/project/AGENTS.md` (per workspace)

**GitHub Copilot:** `./sync-agents.sh --agent copilot /path/to/project` (writes `.github/copilot-instructions.md`)

**Microsoft Copilot Studio (optional addon):** follow [docs/mscs-connector-setup.md](mscs-connector-setup.md) after base install.

**Cursor:** Settings → Cursor Settings → Rules → User Rules → paste `_agents/cursor.md`

**Future agents:** If you are adding a new agent such as Goose, Hermes, OpenClaw, or another model-specific tool, point it at this repo's docs and existing `_agents/` patterns, then let it configure itself appropriately for your environment.

## Step 4 — Fill in your profile

**`personal/profile.md`** — copy `example/personal/profile.md`, fill in: name, background, skills, areas, preferred stack.

**`personal/dev-environment/README.md`** — copy templates, fill in per machine: hostname, OS, code root, AIKB path, package manager, installed tools.

## Step 5 — Add your first project
```bash
cp ~/code/AIKB/_templates/file-template.md ~/code/AIKB/projects/my-project.md
```
Fill in: summary, current state, key URLs/paths/commands, gotchas.
Add row to `_index.md`: `| My Project | 🟢 Active | tags | [path] |`
Commit: `git add . && git commit -m "Add my-project to AIKB" && git push`

## Step 6 — Let agents maintain it
After setup, AIKB is meant to feel mostly automatic. Agents handle maintenance in the background: they search before asking you to restate context, remember useful things as they go, and at session end a configured agent can update project files, add gotchas, mark tasks, update `_state.yaml`, and commit.

| What you want | What to say |
|---|---|
| Today's goal | "My focus is X" |
| Flag for sign-off | "Ask before you do X" |
| Save a decision | "Remember that we decided Y because Z" |
| Wrap up | "Let's wrap up" |

One habit: end sessions with "Let's wrap up" — captures context for the next session.

## Growing AIKB

**New domain:**
```bash
mkdir -p ~/code/AIKB/clients
cp ~/code/AIKB/_templates/domain-readme.md ~/code/AIKB/clients/README.md
```
Common: `personal/` · `projects/` · `work/` · `clients/`
After adding: update `_index.md` and re-sync agent files.

If you maintain private environment-specific areas like homelab or family operations, keep them as companion domains in your private instance rather than treating them as the default public AIKB shape.

**Staleness:** `Last Updated` is the primary signal. Mark ended projects `✅ Complete` — don't delete. Run `git log --since="30 days ago" --name-only --pretty=""` to find untouched files.

## Troubleshooting
- **Agent doesn't know about my project** → check `_index.md` has a row with useful tags
- **Agent asks things already in AIKB** → check `personal/profile.md` and dev-environment are filled in
- **Changes not persisting** → `git -C ~/code/AIKB log --oneline -5` — confirm commits appeared
- **Two agents wrote conflicts** → check `_agents/active.md` · `git -C ~/code/AIKB pull` then resolve
