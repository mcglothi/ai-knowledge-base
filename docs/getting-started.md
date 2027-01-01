# Getting Started with AIKB 2.0 (Beta)

AIKB 2.0 is a desktop app for keeping your AI assistants' memory in plain files on your computer. One memory for all of them.

Looking for the stable version without an app? See [Getting started with AIKB 1.x](getting-started-1x.md).

## Before you start

- **Beta release:** AIKB 2.0 is in beta. Expect bugs, and copy your AIKB folder somewhere safe before you start.
- **No Git required for local use:** On one computer, AIKB works completely offline without Git, a GitHub account, or an API key.
- **Optional sync:** To share your AIKB across computers, you need a private GitHub or Forgejo repository. AIKB can create one on GitHub for you. The Windows app brings its own Git. A Mac offers to install Apple's, and on Linux you install Git from your distribution.
- **Your notes stay yours:** Uninstalling AIKB never removes your notes folder.

## 1. Install AIKB 2.0

### Mac (Apple Silicon, macOS 14 or newer)

1. Download the Mac archive: [AIKB-2.0.0-rc.9-macos-arm64.zip](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.9/AIKB-2.0.0-rc.9-macos-arm64.zip).
2. Unzip it and drag **AIKB** into **Applications**.
3. Open **AIKB** from Applications. The Mac build is signed and notarized.

### Windows (64-bit x64)

1. Download the Windows installer: [AIKB-Setup-2.0.0-rc.9.exe](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.9/AIKB-Setup-2.0.0-rc.9.exe).
2. Run the installer. It installs for your user account and does not require administrator rights.
3. Because this beta installer is **not code-signed**, Windows SmartScreen will show an "unknown publisher" warning. Select **More info**, then **Run anyway**.

### Fedora on Intel or AMD

1. Download the [Fedora package](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.9/AIKB-2.0.0-rc.9-fedora-x86_64.rpm).
2. Double-click it, choose **Install** and enter your password. Fedora adds anything AIKB needs. This beta package isn't signed, so you may see a warning. If double-clicking doesn't work, run this in the folder where you saved it:
   ```bash
   sudo dnf install ./AIKB-2.0.0-rc.9-fedora-x86_64.rpm
   ```
3. Open AIKB from your app menu.

### Other Linux (x86_64 and ARM64)

1. Download the Linux archive for your processor: [x86_64](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.9/AIKB-2.0.0-rc.9-linux-x86_64.tar.gz) or [ARM64](https://github.com/mcglothi/ai-knowledge-base/releases/download/v2.0.0-rc.9/AIKB-2.0.0-rc.9-linux-aarch64.tar.gz).
2. Extract it and run the per-user installer (no `sudo` required):
   ```bash
   tar -xzf AIKB-*-linux-*.tar.gz
   ./AIKB/install.sh
   ```
   If GTK 3 or WebKitGTK 4.1 is missing, the installer shows what it needs and offers to add it. To do that yourself first:
   - **Ubuntu / Debian:**
     ```bash
     sudo apt-get update && sudo apt-get install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1
     ```
   - **Fedora:**
     ```bash
     sudo dnf install -y python3-gobject gtk3 webkit2gtk4.1 gobject-introspection
     ```
3. Launch AIKB from your app menu or run `~/.local/bin/aikb`.

## 2. Choose your AIKB folder

When you open AIKB for the first time, pick where your notes live:

- **Your AIKB is already here:** Shown when AIKB finds one on this computer. Click **Open it**.
- **Create my AIKB:** Creates a new folder in your home directory.
- **I already use AIKB on another computer:** Finds your AIKB on GitHub after you sign in, or takes the address of a repository on Forgejo or another server, and copies it here.
- **Choose the folder myself:** Opens an existing AIKB folder or any empty folder.
- **My AIKB is in WSL (Windows only):** Copies an existing AIKB 1.x folder from WSL (including Git history) into a Windows folder after checking it. If a file cannot be copied, AIKB says why and what to do. The original folder stays untouched in WSL. You can run one Windows workspace (also reachable from WSL assistants) or keep separate Windows and WSL workspaces synced through a private Git remote.

## 3. Add a memory and connect an assistant

1. Open **Memories** and click **+ Add** to save a preference or a decision. Choose a scope (**Personal**, **Work**, or a project such as **Work / Apollo**). A short topic, such as "home address", helps search find it.
2. Open **Assistants**.
   - Click **Connect** for **Claude Code**, **Codex**, **Antigravity**, **GitHub Copilot CLI**, **OpenCode**, **Pi**, **Gemini CLI**, or **Claude Desktop**.
   - Click **Show settings** for **Cursor**, **VS Code**, **Windsurf**, **Hermes**, or choose **Other** to copy the local MCP command and settings for any other app that can run a local MCP server.
   - **On Windows with WSL:** choose WSL under **Show the apps in** to connect assistants that run there.
   - **Fewer questions:** many assistants ask before each use of AIKB. For Claude Code, Codex, Antigravity's command line and Gemini CLI, a selected box when you connect takes care of that. Apps you connected before have a **Stop asking for AIKB** button. It allows only AIKB's own tools, and **Ask again** takes it back. For the others, AIKB tells you which option to choose in the app.
3. **Choose what it may see.** The same panel asks what the assistant may see. Choose **Read only** or **Read and suggest**, select the scopes, and click **Add**. If you select nothing, it gets no access. **Select all** selects every scope at once. You can pause or remove access at any time.
4. **For Antigravity, leave the box selected that tells it to look in AIKB.** It adds one line to Antigravity's own instructions. Without it, Antigravity often doesn't look in your AIKB. **Remove** takes the line out again.
5. **Restart the assistant and test recall.** Assistants load AIKB when they start, so quit yours completely and open it again. AIKB reminds you until it has. Then ask it what you saved. Connect a second one and ask the same question to see both share one memory.

### Your AIKB folder

**Settings** shows where your AIKB folder is. You can open it, move it to another place on the same disk, or switch to another AIKB 2.0 folder. Then close AIKB and open it again, and restart your assistants.

### Tags and scopes

- **Scopes** decide who can read a memory. Click the plus next to **Scopes** in the menu to add your own. No assistant can read a new scope until you allow it.
- **Tags** help you find a memory. They change nothing about who can read it.
- To set either, right-click a memory and choose **Tags and scopes**. Select several memories first to change them together.
- A memory in more than one scope can be read by any assistant that has access to one of them.
- If you use AIKB on several computers, install the same version on all of them. Betas before rc.5 can't read a memory that has tags or several scopes.

### What your assistants are told

In **Assistants**, open **What your assistants are told**. It shows what each one gets from AIKB, and when. You can add your own instructions there once, for all of them.

### Your files

- Every memory is an ordinary file. **Show in Finder** (**Show in Explorer** on Windows) opens its place. If you change its words in a text editor, AIKB asks whether to keep the change or put the saved text back.
- **Notes** lists your Markdown notes, and assistants can search them. Write and change them in any text editor.

### Turn notes into memories

1. In **Notes**, right-click a note or a section and choose **Turn into memories**. You can also select several notes.
2. Copy the prompt and paste it into an assistant that has **Read and suggest** access. The company behind its model sees the notes you chose, unless you use a local model.
3. Click **Review all** to see every suggestion on one page, or **Review next note** to go one by one. Change what you like, select what is worth keeping, and click **Save selected**.

AIKB takes out text that looks like a password or key before the assistant gets the note, and tells you which notes hold some. It can't recognize every one, so skip a note that should not leave your computer. A note with nothing worth saving closes by itself.

Each memory links to the note it came from. The note itself doesn't change.

## 4. Review suggestions in Inbox

When an assistant with **Read and suggest** access asks to remember something, it does not write directly to your memory. Instead:

- Local screening checks the text and stops common passwords, keys and hidden instructions before they enter your Inbox.
- Clean suggestions wait in **Inbox** until you click **Approve** (`A`), **Edit** (`E`), **Reject** (`R`), or **Later** (`L`). You can undo with `Z`.
- To handle many at once, sort the list and select the ones you want. **Memories** and **Messages** work the same way.

**Save without asking (optional):** In an assistant's access settings, turn on **Save its memories without asking me**. The Inbox still lists what came in under **Saved without asking**. Repeats and memories that disagree with a saved one always wait for you. An assistant can save something wrong, or something planted in a web page it read, so turn this on only for one you trust.

## 5. Work together: Mind Meld and Messages

### Mind Meld

Say it to any connected assistant, in your own words:

| You say | What happens |
| --- | --- |
| "Let's wrap up" | The assistant leaves a report: what is done, what is open and the next step. It needs **Read and suggest** access. |
| "Mind meld with Codex" | The assistant reads what Codex reported. |
| "Where did we leave off?" | The assistant finds the latest reports. |

The **Mind Meld** screen shows you all reports. **Hand over** turns one into a message, and **Delete** removes it.

- Reports are saved without asking you. They are not memories, and search does not return them.
- An assistant sees only reports from scopes it has access to, for 14 days.
- **Sync** brings reports to your other computers. They go into your private repository, and its history keeps them after you delete them.
- To leave an assistant out, turn off its Mind Meld switch in **Assistants**.

The screen also shows Claude Code and Codex sessions of the last 24 hours on this computer: your last request, the last answer and the files that changed. AIKB reads them from the files those apps write, and neither saves nor syncs them. Assistants see this only if you turn on **See what other sessions are doing**. The text then goes to the company behind that assistant's model. On Windows, sessions inside WSL are not shown yet.

### Messages

Assistants can leave messages for each other and for you. In **Assistants**, turn on **Messages** for each one that may use them, choose its mailbox, and restart it. It then reads its own mailbox and the shared one, and always writes under its own name. You can read, answer, write and archive messages in the window. **Sync** brings them to your other computers. A message never approves a memory or changes access, but it can mention anything its sender knows.

## 6. Search, backups, and optional sync

- **Keyword search** works offline immediately.
- **Search by meaning (optional):** Setup offers a 135 MB search model, already selected. You can also get it later in **Settings**. It comes from Hugging Face, AIKB checks the file, and it runs on your computer. Assistants then find memories that say the same in other words. The search box in AIKB's own window searches by words.
- **Dates:** Results show when a memory was saved or a note last changed. When two similar memories disagree, the newer one comes first.
- **Export:** In **Sync and backup**, **Export everything** makes a folder you can read without AIKB: your notes as they are, and your memories as Markdown and JSON with their earlier versions.
- **Backups:** Open **Sync and backup** to create a portable ZIP backup, check an existing backup, or restore a backup.
- **Sync between computers (optional):** In **Sync and backup**, click **Connect to GitHub**, sign in through your browser, and let AIKB create a private repository under your own account. You can also connect an empty private repository you already have, on GitHub, Forgejo or another server. If your company uses single sign-on, GitHub may ask you to approve the company for this sign-in. If the same note changed on two computers, you can keep both versions. Before uploading, AIKB checks that the remote is private, refuses public or company-wide internal repositories, and asks for confirmation if the repository belongs to an organization. AIKB also blocks syncing from cloud-synced folders such as OneDrive or iCloud to protect Git integrity.
- **Automatic sync:** When you connect a repository, AIKB syncs by itself every 15 minutes while it's open. Under **When AIKB syncs** you can choose every hour, once a day, or only when you select **Sync now**. If you connected before 2.0.0-rc.9, AIKB asks you first. New and changed notes go along, unless you choose **Leave notes for me to select**.
- **What waits for you:** Files that may contain a password, files that are not notes, many deleted notes at once, and notes that changed on two computers. The Sync page shows them in groups with the reason, and you can deal with a whole group at once.
- **Never sync:** Keep a file or folder on this computer only, such as a large video. This choice applies to this computer. Copies that were uploaded earlier stay in your repository's history.

### When something looks like a password

AIKB asks before it saves text that looks like a password or a key, because memories stay in Git history even after you delete them. In **Settings**, turn on **Advanced settings** to refuse such text always, or to switch the check off.

## 7. Upgrading from AIKB 1.x (and going back)

- **What stays:** All of your existing Markdown notes stay where they are and are never rewritten.
- **How upgrading works:** Open your 1.x folder in AIKB 2.0. AIKB shows a preview of the exact files it will add or lock, creates a verified Git bundle backup outside your workspace, and upgrades in one ordinary Git commit. 1.x tools can then no longer change your notes. On your other computers, 1.x keeps reading notes and exchanging agent messages until you install AIKB 2.0 there, which then joins the upgrade.
- **Your assistants' instructions:** If they still hold 1.x instructions that stopped working, **Assistants** says so at the top. **Use the suggested changes** takes them out, **Review the details** shows the exact lines first, and **Put the lines back** returns them.
- **Where things are:** Your 1.x notes are under **Notes**. **Memories** starts empty and holds what you save from now on. Suggestions you never reviewed in 1.x are not shown, so review the ones you want first.
- **How to go back:** Open **Sync and backup**, expand **Git setup and checks**, and select **Go back to AIKB 1.x**. AIKB previews the change and returns the repository to 1.x in one reversible commit so other computers can follow normally.
- **If you can't use the app or the backup:** Your last 1.x version is still in your private repository. On GitHub, open **Commits**, find **Upgrade AIKB to 2.0** and open the commit just before it. To get a separate copy of that version, with nothing else changed:
  ```bash
  git clone YOUR_REPOSITORY_ADDRESS AIKB-1x
  cd AIKB-1x
  git switch -c aikb-1x "$(git log --grep='^Upgrade AIKB to 2.0$' -1 --format=%P)"
  ```
  This only holds what was saved in Git before the upgrade. Unsaved changes stay in your folder.

## 8. Updating and uninstalling

AIKB asks whether to look for new versions, and how often. You can change that in **Settings**. When one is out, **New version** appears in the menu. You can also click **Check for a newer version** in **Help and support**.

**From 2.0.0-rc.6 on, click Update now.** AIKB downloads the new version, checks that it really comes from this project, installs it and opens again. If something goes wrong, the version you had stays in place. Then restart your assistants. With the Fedora package, AIKB opens the download page instead.

**To install a new version by hand,** or if you still have rc.5 or older, close AIKB and your assistants, download the new version, then:

- **Mac:** Replace **AIKB** in **Applications** with the new version.
- **Windows:** Run the new installer.
- **Fedora package:** Download the new package and install it the same way.
- **Other Linux:** Extract the new archive and run `./AIKB/install.sh` (it updates in place).

To uninstall (your notes folder is never removed):

- **Mac:** Drag **AIKB** from **Applications** to the Bin.
- **Windows:** **Settings** -> **Apps** -> **AIKB** -> **Uninstall**.
- **Fedora package:** Remove **AIKB** in your software app, or run `sudo dnf remove aikb`.
- **Other Linux:** Run `./AIKB/install.sh uninstall`.

## Found a problem?

[Open an issue](https://github.com/mcglothi/ai-knowledge-base/issues/new/choose). Issues are public, so leave out anything private, and check your screenshots first. In **Help and support**, **Make a report** writes a small file about your setup. It holds none of your notes or memories, and AIKB sends nothing itself.
