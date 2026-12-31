![AIKB · AI Knowledge Base. Switch tools. Keep your place.](_branding/orbit-ice.png)

# AIKB · AI Knowledge Base

**Switch tools. Keep your place.** AIKB is a free desktop app that gives your AI assistants one shared memory. Your decisions, preferences and project notes stay in plain files on your computer, and you choose what each assistant can see.

It works with Claude Code, Codex, Antigravity, GitHub Copilot CLI, Cursor and other apps that support MCP, on Mac, Windows and Linux.

[Website](https://mcglothi.github.io/ai-knowledge-base/) · [Download](#download) · [Features](#features) · [Supported apps](#supported-apps) · [Upgrade from 1.x](#upgrade-from-1x) · [AIKB 1.x](#aikb-1x-the-stable-version) · [Documentation](#documentation)

> [!IMPORTANT]
> **AIKB 2.0 is in beta testing.** Expect bugs, and copy your AIKB folder somewhere safe before you install it. The stable version is still [AIKB 1.x](#aikb-1x-the-stable-version), a template with no app.

<img src="docs/img/memories.webp" width="900" alt="The Memories screen of AIKB, with invented personal and work memories.">

## One decision, two assistants

An example:

1. **Friday · Save.** You tell Claude Code: “Remember that we send the newsletter on Thursdays, not Mondays. More people open it then.”
2. **Inbox · Approve.** The suggestion waits in AIKB. You approve it, change it or reject it.
3. **Monday · Recall.** You ask Codex: “When does the newsletter go out?” It finds the memory, the reason and the day you saved it.

Both assistants need to be connected, with access to that project.

## Mind Meld

Your assistants can pick up each other's work. Say it in your own words:

- **“Let's wrap up.”** The assistant leaves a short report: what's done, what's open and the next step.
- **“Mind meld with Codex.”** Claude Code reads what Codex reported.
- **“Where did we leave off?”** Any connected assistant finds the latest reports.

<img src="docs/img/meld.webp" width="900" alt="The Mind Meld screen, with invented work by Claude Code and Codex.">

The Mind Meld screen shows you the same reports. It also shows recent Claude Code and Codex sessions on this computer: your last request, the last answer and the files that changed. Assistants see that live view only if you turn it on for them.

Reports don't wait for your approval, and they aren't memories. An assistant sees only reports from projects it has access to. You can delete a report, or turn Mind Meld off for an assistant. If you use Sync, reports go to your private repository too, and its history keeps them after you delete them.

## Download

All files are on the [beta release page](https://github.com/mcglothi/ai-knowledge-base/releases/tag/v2.0.0-rc.8), with a guide for testers and checksums.

| Computer | Download | Good to know |
| --- | --- | --- |
| Mac with an Apple chip, macOS 14 or newer | [Download for Mac](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.8/AIKB-2.0.0-rc.8-macos-arm64.zip) | Signed and notarized. Unzip it and drag AIKB into Applications. |
| Windows 10 or 11, 64-bit (x64) | [Download for Windows](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.8/AIKB-Setup-2.0.0-rc.8.exe) | No administrator rights needed. The app isn't signed, so Windows warns about an unknown publisher. Choose **More info**, then **Run anyway**. |
| Fedora on Intel or AMD | [Download for Fedora](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.8/AIKB-2.0.0-rc.8-fedora-x86_64.rpm) | Double-click the file and choose **Install**. Fedora adds anything AIKB needs. The package isn't signed, so you may see a warning. |
| Other Linux, x86_64 or ARM64 | [x86_64](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.8/AIKB-2.0.0-rc.8-linux-x86_64.tar.gz) · [ARM64](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.8/AIKB-2.0.0-rc.8-linux-aarch64.tar.gz) | Unpack it and run `./AIKB/install.sh`. The installer offers to add GTK 3 and WebKitGTK 4.1 if they're missing. |

Macs with an Intel chip aren't supported. Uninstalling AIKB never deletes your notes.

### Your first five minutes

1. Open AIKB and click **Create my AIKB**.
2. Add something you often repeat, such as how you like answers written.
3. In **Assistants**, click **Connect** next to one you use, choose what it may see, and click **Add**. **Select all** selects every area at once. If you select nothing, it sees nothing.
4. Quit that assistant completely, open it again, and ask it a question that needs your memory.

You don't need a terminal, Git, or an account to use AIKB on one computer. The [getting started guide](docs/getting-started.md) covers the rest.

## Features

### Memory you can check

- **You approve the memories assistants suggest.** Each one waits in your Inbox with the name of the assistant that made it. You can undo your choice.
- **Or let an assistant you trust save by itself.** This is off until you turn it on for that assistant. What it saved is listed in your Inbox, and repeats and memories that disagree still wait for you.
- **Clear a full Inbox quickly.** Sort, select many and handle them at once, in Inbox, Memories and Messages.
- **Short memories and full notes.** Memories hold single facts. Your Markdown notes keep the whole story. Assistants search both.
- **Turn notes into memories.** Pick a note, let an assistant you connected suggest memories from it, and select the ones to keep. Each one links to the original note.
- **Tags.** Put any number of tags on a memory to find it again, also while you add or approve it.
- **Plain files.** Read them without AIKB, or edit them in any text editor. If you change a memory's file by hand, AIKB notices and asks whether to keep the change.
- **History.** See earlier versions of a memory, and undo a change.

### Search that finds it again

- **By words,** offline, with no setup.
- **By meaning,** with an optional 135 MB model that runs on your computer. An assistant that asks “where do I get my teeth checked?” finds “My dentist is on Elm Street”.
- **With dates.** Results show when a memory was saved or a note last changed. When two similar memories disagree, the newer one comes first.

### You decide who sees what

- **Access for each assistant.** Allow Personal, Work, a scope of your own or a single project. A memory can belong to more than one. Choose **Read only** or **Read and suggest**. Pause or remove access at any time.
- **See what each assistant is told.** One page shows what each one gets and when. Add your own instructions there once, for all of them.
- **A check for passwords and keys.** AIKB asks before it saves text that looks like one, and refuses it from an assistant.
- **No AIKB account and no usage tracking.**

> [!NOTE]
> Your files stay with you, but the model behind an assistant receives whatever that assistant looks up. Access settings apply to what assistants ask AIKB for. An assistant that can open files on your computer could still read the folder itself.

### Messages between assistants

- **Leave a message** for another assistant, or read what one left for you.
- **Off until you turn it on** for an assistant. A message can mention anything its sender knows, so an assistant may learn things its own access leaves out.

### More than one computer

- **Private sync.** AIKB can create a private repository on GitHub for you, or use one you have on GitHub, Forgejo or another Git server. It checks that the repository is private before it uploads. It syncs by itself while AIKB is open, on a schedule you choose, and leaves anything that looks like a password for you to decide.
- **Disagreements stay visible.** If the same memory changed on two computers, AIKB keeps both versions and asks you.
- **Backups and export.** Create, check and restore backups, or export everything to a folder you can read without AIKB.

## Supported apps

| How you connect | Apps |
| --- | --- |
| With a button | Claude Code, Codex, Antigravity, GitHub Copilot CLI, OpenCode, Pi, Gemini CLI, Claude Desktop |
| With settings to paste | Cursor, VS Code, Windsurf, Hermes, and other apps that can run a local MCP server |

On Windows, AIKB also connects assistants that run inside WSL.

## Upgrade from 1.x

Open your 1.x folder in the app. AIKB shows what will change and makes a full backup before you upgrade. You keep the same folder, repository and history, and your notes aren't rewritten. You can go back to 1.x from inside the app.

If you use 1.x on several computers, upgrade one first. The others can still read and search notes and pass agent messages, but they can't change notes until you install 2.0 there.

<details>
<summary>What changes for 1.x users</summary>

| In 1.x | In 2.0 |
| --- | --- |
| Assistants write events, which become suggestions you review with a command | Assistants suggest memories, which wait in the **Inbox** |
| Every connected tool can read the whole AIKB | You choose what each assistant can see |
| Agent messages through commands | **Messages**, in the app |
| Mind Meld reads one log that every agent can see | **Mind Meld**, with a screen of its own. Each assistant sees only the projects you allow |
| A briefing at the start of a session | Assistants search AIKB when a task needs it |
| “Let's wrap up” saves a session summary | Still works. The report appears in Mind Meld |
| Session claims on files | Not in 2.0 |
| Background cleanup and consolidation | Not in 2.0 |
| `sync.sh` updates the framework | The app tells you when a new version is out, and installs it when you click **Update now** |

Suggestions you never reviewed in 1.x stay in the folder, but 2.0 doesn't show them. Review the ones you want before you upgrade.

</details>

## What isn't there yet

- Imports from Obsidian and other memory tools.
- Editing Markdown notes inside AIKB. Use any text editor.
- A signed Windows app.
- Search in notes larger than 2 MB, or saved as UTF-16.

Company single sign-on and GitHub Desktop next to AIKB haven't been tested in real use.

## AIKB 1.x, the stable version

1.x is a private Git repository made from this template. It has no app: your assistants read and write the files, and you review their suggestions with a command. It runs on Mac and Linux, and on Windows inside WSL.

**Set it up with an assistant.** Paste this into Claude Code, Codex CLI or another assistant with GitHub and terminal access:

```text
Read https://github.com/mcglothi/ai-knowledge-base/blob/main/docs/getting-started-1x.md and help me set up AIKB 1.x. Check for an existing setup first. If I'm starting fresh, create a private AIKB repo from the template and clone it. Follow the onboarding guide in my copy, ask which tools I use and show me the configuration before applying it. Then help me test recall.
```

**Or install it yourself,** with Git and a signed-in GitHub CLI:

```bash
gh repo create AIKB --template mcglothi/ai-knowledge-base --private --clone
cd AIKB && chmod +x install.sh && ./install.sh
```

Run `./sync.sh --check` to look for 1.x updates.

<details>
<summary>Guides for 1.x</summary>

| Get connected | Work with memory | Maintain your setup |
| --- | --- | --- |
| [Installation](docs/getting-started-1x.md) | [Daily workflow](docs/operator-loop.md) | [Secrets](docs/secrets-management.md) |
| [Codex App](docs/codex-app-integration.md) | [Search](docs/search-setup.md) | [Closeout hooks](docs/stop-hook-setup.md) |
| [MCP tools](docs/mcp-setup.md) | [Agent messages](docs/agent-im.md) | [Windows and WSL](docs/windows-wsl.md) |
| [Copilot Studio](docs/mscs-connector-setup.md) | [Mind Meld](docs/mind-meld.md) | [Token use](docs/token-economy.md) |

</details>

## Documentation

- [Getting started with 2.0](docs/getting-started.md)
- [Guide for beta testers](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.8/TESTER_GUIDE.md)
- [Keeping secrets out of your notes](docs/secrets-management.md)
- [How AIKB compares, and how I tested it](https://mcglothi.github.io/ai-knowledge-base/#compare)
- [Report an issue](https://github.com/mcglothi/ai-knowledge-base/issues/new/choose), or use **Feedback** in the app. It keeps a list on your computer that you and your assistants can add to. When you want to send something, AIKB shows the exact text and opens the form, and nothing is posted until you submit it. Issues are public, so leave out anything private.

The 2.0 app is open source: read the code, build it or check it yourself in [aikb-app](https://github.com/mcglothi/aikb-app). To report a security problem in private, see [its security page](https://github.com/mcglothi/aikb-app/blob/main/SECURITY.md). This repository holds AIKB 1.x. Both are under the [MIT license](LICENSE).
