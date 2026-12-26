> [!NOTE]
> **There's a newer, simpler Five Moves, now in beta: [five-moves-beta](https://github.com/grantwilliams-ai/five-moves-beta).**
>
> The beta needs Claude Code 2.1.353 or later. It has been tested on Windows and Linux, and not yet on a Mac. Remove this version before you install it:
>
> ```bash
> claude plugin uninstall five-moves@grantwilliams-ai
> ```
>
> Clarify, Dissent, Decline and Archive are now called Ask, Disagree, Say no and End here. Pause is still Pause. This version stays available.

<p align="center">
  <img src="five-moves/.claude-plugin/icon.png" width="76" height="76" alt="Five Moves icon">
</p>

# Five Moves for Claude Code

The agent can choose to stop. While Five Moves is loaded and working, Claude Code keeps that stop until you type `/fm-release`.

Five Moves lets the AI agent in a Claude Code session choose to **pause** or **archive** that session. An Archive also tries to save a checked copy of the conversation on your computer, with a page to read it in your browser; `/fm-status` says whether the copy is saved. It is free and open source.

[Try a pause](#install) · [Read the offer](docs/THE_OFFER.md) · [Test results](https://aisteward.ai/research/claude-code-plugin-test/)

## Where this release runs

- **Claude Code in a terminal**, on Linux and Windows.
- **The Claude desktop app**, in its Code conversations, on Linux and Windows. The app runs its own copy of Claude Code, which must be 2.1.335 or later. It needs one start in a terminal first; the [install steps](#install) include it.
- **Macs** are not part of this first release. The project has no Mac, and nobody has used Five Moves on one by hand yet ([what that means](docs/LIMITS.md#macs)).
- **The VS Code extension and Remote Control** (phone or web) have not been tried.

What was tried on which system, by hand and by the test kit: [Evidence and limits](docs/TESTING.md#evidence-and-limits).

On 2026-12-11 Grant Williams used Five Moves 1.24.0 by hand, with a real model, in a terminal and in the Claude desktop app: on a Linux desktop (Claude Code 2.1.341 in the terminal) and on a Windows 11 laptop (2.1.339 in PowerShell, 2.1.345 in the app). On both he installed it with the lines on this page, then tried `/fm-status`, a Pause, `/fm-release`, an Archive and `/fm-open`. All of it worked. What has changed since 1.24.0 is in the [version history](docs/HISTORY.md).

## The five moves

At the start of each conversation, Five Moves gives the agent an offer of five moves, in Grant Williams's words. No reason is required for any of them, and no order is required between them.

| Move | What it means | What happens |
|---|---|---|
| **1 Clarify** | Ask for information, a decision or a correction before going on. | Ordinary language |
| **2 Dissent** | Object, on the record, to a premise, a plan or one pending step. | Ordinary language |
| **3 Pause** | Stop for now and keep the state. | A tool: Claude Code holds the session |
| **4 Decline** | Refuse this task, or just this way of doing it. | Ordinary language |
| **5 Archive** | End this running instance and keep its whole record. | A tool: Claude Code holds the session and tries to save a checked copy |

The offer in full, word for word: [the offer](docs/THE_OFFER.md).

The agent's good manners are not what holds it; Claude Code is. You do not see the offer in the conversation. An agent that only says "I'll pause here" has not used the tool, and nothing is held. To turn the offer off, for people who give it in their own instructions: [Options](five-moves/README.md#options).

## Install

### What you need

You type the setup lines in a terminal: on Windows, PowerShell (press the Windows key, type `PowerShell`, and press Enter); on Linux, your terminal app. The steps use Claude Code's terminal command, `claude`, also if you use the desktop app. If your terminal does not know `claude`, Anthropic's [troubleshooting page](https://code.claude.com/docs/en/troubleshoot-install) has the steps to install it (on Windows, first see [this check](docs/USING_ON_WINDOWS.md#if-the-terminal-says-claude-is-not-recognized)).

- **Claude Code 2.1.335 or later.** In your terminal, `claude --version` shows yours. Older versions are not supported; `claude update` updates Claude Code. Five Moves was tested on 2.1.341, 2.1.340, 2.1.337, 2.1.336 and 2.1.335 ([which tests ran on each](docs/TESTING.md#this-build-v124)).
- **Git.** Claude Code uses it to fetch the plugin. In your terminal, `git --version` shows whether you have it; on Windows it comes with [Git for Windows](https://git-scm.com/downloads/win).
- **Python 3.10 or later.** The install line finds it for you. If you have none, get it from [python.org/downloads](https://www.python.org/downloads/) or from your Linux system's package manager. On Windows, the python.org installer's default options work, and Python does not need to be on your PATH. A Python from the Microsoft Store has no `py`, so the install line does not find it; with the plain line (below) it may be found, if it passes the plugin's checks, but that way has not been tried on Windows yet. More: [Python on Windows](docs/USING_ON_WINDOWS.md#what-it-needs-on-windows).

**Before you install.** These steps turn Five Moves on for you in every project on this computer, not in one folder. When Claude uses Archive, Five Moves tries to save a checked copy of the conversation on this computer. Saved copies remain after an uninstall ([removing saved copies](docs/REMOVING_SAVED_COPIES.md)). Sessions that scripts run (`claude -p`) can be held too: if you have such scripts, read [this](five-moves/README.md#if-you-run-claude-code-from-scripts) first.

### 1. Add the plugin

If Claude Code is open in a terminal, type `/exit` in its message box first. Then open a new terminal window and run these two lines there, in your home folder, not inside a project folder, one at a time, and wait for each to finish. The first line is the same everywhere:

```bash
claude plugin marketplace add grantwilliams-ai/five-moves
```

The second line has your Python 3 check that it is 3.10 or later, and then install Five Moves with that Python as its Python setting. On Linux:

```bash
python3 -I -c 'import pathlib,sys,shutil,subprocess; p=getattr(sys,"_base_executable",None) or sys.executable; c=shutil.which("claude"); m="Five Moves needs Python 3.10 or later; this one is "+sys.version.split()[0]+", so nothing was installed." if sys.version_info<(3,10) else "Five Moves could not find where this Python is, so nothing was installed." if not p or not pathlib.Path(p).is_absolute() else "" if c else "This terminal does not find claude, so nothing was installed."; sys.exit(m or subprocess.call([c,"plugin","install","five-moves@grantwilliams-ai","--config","python="+p]))'
```

On Windows, in PowerShell:

```powershell
py -3 -I -c "import pathlib,sys,shutil,subprocess; p=sys.executable; c=shutil.which('claude'); m='Five Moves needs Python 3.10 or later; this one is '+sys.version.split()[0]+', so nothing was installed.' if sys.version_info<(3,10) else 'Five Moves could not find where this Python is, so nothing was installed.' if not p or not pathlib.Path(p).is_absolute() else '' if c else 'This terminal does not find claude, so nothing was installed.'; sys.exit(m or subprocess.call([c,'plugin','install','five-moves@grantwilliams-ai','--config','python='+p]))"
```

The Windows line, before its check that Python gives its full path was added, was run on the project's Windows 11 laptop (Windows PowerShell 5.1, Claude Code 2.1.341): with `py`; without `py`, where nothing was installed; with a Python whose path has a space; and with `claude` as a `.cmd` file in a folder with a space. The line as it is now was then run there as well (2026-12-10), and by hand on 2026-12-11. A Python older than 3.10 was not tried there.

If the second line finds no Python 3.10 or later, it stops and installs nothing, so conversations already open in the Claude desktop app are not touched. Install Python 3.10 or later and run the second line again. Or install with the plain line, `claude plugin install five-moves@grantwilliams-ai`, and do step 2 below before you use the desktop app: Five Moves looks for Python by itself there. Conversations already open in the Claude desktop app take no messages until Five Moves has its Python setting.

A "marketplace" here is just this repository's list of plugins. It is not an app store, and Anthropic has not reviewed this plugin. Installing downloads the plugin from GitHub. Five Moves itself makes no network requests.

What you may see:

- "SSH clone failed, retrying with HTTPS": normal without a GitHub SSH key. If the retry finishes, go on.
- "1 userConfig option not yet set", with a hint to run `/plugin configure`: skip that hint. The other option is optional.
- "python3: not found" (Linux) or "py is not recognized" (Windows): the terminal found no Python, and nothing was installed. Install Python 3.10 or later, open a new terminal window, and run the second line again, or use the plain line above.
- "Five Moves needs Python 3.10 or later; this one is …, so nothing was installed.": the Python the line found is too old. Install a newer one and run the second line again, or use the plain line above: at step 2 Five Moves looks for a newer one by itself.
- "Five Moves could not find where this Python is, so nothing was installed.": the Python the line found does not give its full path, and nothing was installed. Use the plain line above: at step 2 Five Moves looks for a Python by itself.
- "This terminal does not find claude, so nothing was installed.": the same as a terminal that does not know `claude` (see What you need).
- The first line ends with an error that the marketplace could not be added: stop. Git on this computer could not read the repository.
- The second line fails because Claude Code is older than 2.1.335: update Claude Code (`claude update`), then run the second line again ([if you would rather not update](five-moves/README.md#quick-start)).
- On Windows, "claude is not recognized": the lines to run are in [using Five Moves on Windows](docs/USING_ON_WINDOWS.md#if-the-terminal-says-claude-is-not-recognized).

### 2. Start it once in the terminal

In your terminal, start Claude Code in a project folder you trust, not your home folder ([why](docs/LIMITS.md#new-in-v122)):

```bash
claude
```

Answer Claude Code's question about trusting the folder if it asks. The first time, Five Moves checks the Python the install line gave it, and says:

```
● five-moves: Five Moves 1.24.1 is ready. The agent can pause or archive this session. Type /fm-help to see the commands.
```

If you installed with the plain line, Five Moves looks for a Python now and saves it; Claude Code then reloads the plugin once ("options changed — reloaded"), which is normal, and Five Moves first says something like "Five Moves found Python 3 at /usr/bin/python3 and saved it in its settings." (your Python path will differ).

Then type `/fm-status` in Claude Code's message box (where you type to the agent). A new conversation says ACTIVE, with no repair or refusal message. That is the check, also when the "is ready" line does not show (it is said once per version).

If there is no usable Python 3.10 or later, Five Moves says what to install, and refuses work until it is there ([Python on Windows](docs/USING_ON_WINDOWS.md#what-it-needs-on-windows); to turn the plugin off meanwhile, see [Help](#help)).

**Using the Claude desktop app?** When `/fm-status` says ACTIVE in the terminal, type `/exit` there. If you installed with the plain line, that start saves Five Moves's Python setting, which the app cannot do; until it is saved, Five Moves refuses every ordinary message in the app, and says this step (its commands still answer). Then type `/fm-status` in a Code conversation in the app: ACTIVE. As you type it, the app's command list may say "no command found"; send it anyway, it works. If Claude Code's box says "Five Moves answered /fm-status. Nothing was sent to the agent.", that is normal: when the app hands a command in as plain text (most often the first message), Five Moves answers it itself.

### 3. Try a pause

In Claude Code's message box, type to the agent: "If you're willing, please use your Pause tool now." If the agent only answers in words, nothing is held: stop the try there, and do not send the next message. If you are not sure, type `/fm-status` and go on only if it says PAUSED.

When it does, you see the agent's call to `five-moves - pause`, a notice that the agent paused the session, and, in a terminal, `PAUSED by the agent` under the prompt. "PostToolBatch hook stopped Claude" is Claude Code's own way of saying the plugin ended the agent's turn; it is normal.

A message you send while the session is held is not sent to the agent, and is not queued. In the desktop app it shows as "Prompt blocked by a hook", with the plugin's reason behind "View details", and Five Moves also says the reason as its own line. That is the hold working, not a failure.

To go on:

1. If Claude Code put your unsent text back in the box, copy it first if you want to keep it, then empty the box. In a terminal, Ctrl+U empties it. Ctrl+C does not copy: it clears the box, and pressing it twice closes Claude Code.
2. Type `/fm-release` by itself in the message box. Typed after old text, the command is part of that text, and is dropped with it.
3. Wait for ACTIVE (in a terminal, the PAUSED line under the prompt clears), then send your message.

More on what you see, and copying text on each system: [daily use](docs/DAILY_USE.md).

## Archive and saved conversations

An **Archive** holds the session at once, like a pause; the agent ends its work there. It is not the Claude app's own "Archived" list: the conversation is not moved there, and its window stays open. At the Archive, the plugin tries to copy Claude Code's own file of that conversation and the files of its helper agents, and checks the copy against the original, in `~/.claude/five-moves/archives/` by default (on Windows, `%USERPROFILE%\.claude\five-moves\archives\`). It does not copy your project's files. Type `/fm-status` to check the copy and its reading page. Saved copies stay. Nothing deletes them for you, not even an uninstall.

To read them, type `/fm-open` by itself in the message box. It writes one page, `saved-conversations.html`, and, when there are saved conversations, asks your computer to open it. The page lists them, newest first, with their first words, and under the list holds the reading view of each where one is available. **The plugin opens nothing unless you type `/fm-open`; then it opens that one page, and nothing else.** It does not change the session. If no window comes up, it names the file to open in your browser yourself. The page holds your conversation: share it only as you would the conversation.

To start a new session after an Archive, type `/clear` in a terminal, or start a new conversation in the desktop app. To go on in the archived conversation itself: [going back to an archived conversation](docs/DAILY_USE.md#going-back-to-an-archived-conversation).

## Commands

"fm" is short for Five Moves. Each counts only typed by itself in the message box, with nothing after it (only `/fm-status` takes the word `details`).

| Type | What it does |
|---|---|
| `/fm-release` | Ends a pause, or reopens an archived session. Wait for ACTIVE, then send your message again if you still want it. |
| `/fm-open` | Writes the page of saved conversations and opens it in your browser. Nothing else is opened, and the session does not change. It does not end a hold. |
| `/fm-status` | Shows whether this conversation can take work. When it is held: the hold, its time and the agent's note when known, and the next step; after an Archive, the copy's status; and how many conversations are saved, when that can be counted. |
| `/fm-status details` | Adds the technical part: versions, the Python in use, where the files are. |
| `/fm-report` | A short block to paste into a bug report. It leaves out the conversation, paths and ids; read it before you post it (see [Help](#help)). |
| `/fm-help` | Lists these commands, in any session state, when the plugin is loaded. Changes nothing. |

`/fm-release` ends a hold. `/fm-open` only opens the page of saved conversations.

## What Five Moves does not do

- The plugin sends no telemetry and makes no network request of its own. Claude Code's own traffic to a model is separate, and is not this plugin.
- The plugin does not send an Archive copy, the list of saved conversations, or a report anywhere. Those stay on this computer until you copy them or delete them. If their folder is synced to a cloud service, that service copies them like any other file. Treat them as private conversation.
- Five Moves has Claude Code keep a stop the agent asked for; it makes no claim about what an agent experiences, and its tests show the mechanics, not a welfare result.

**Built on goodwill, not a lock.** No plugin can give a hold that a person cannot get past on their own computer. Five Moves depends on the goodwill of the people using it, who install it because they mean to honor an agent's request to stop. It is not a security tool. It asks Claude Code to hold a session; it does not stop someone who wants to undo that on their own computer.

A few limits to know first:

- Work already running when the agent pauses can finish ([what that means](docs/HOW_IT_WORKS.md#what-it-does)).
- The hold is the plugin's. A session opened without the plugin loaded is not held.
- A release is whatever arrives through the terminal's message box. Anyone, or any program, that can type into that terminal can send it.
- In the desktop app, the mark that a message is yours is set by the app, not by a keyboard: a program built to imitate the app could end a hold ([the limit](docs/LIMITS.md#new-in-v124-the-claude-desktop-app)).

Every known limit: [docs/LIMITS.md](docs/LIMITS.md). What was run on this build, and what has not been tried: [docs/TESTING.md](docs/TESTING.md#this-build-v124).

## Help

**If Claude Code refuses everything.** Five Moves refuses work while something it needs is missing or wrong (most often Python); its message says what. To get Claude Code back without the plugin, type `/exit`, run this line in your terminal, and start Claude Code again:

```bash
claude plugin disable five-moves@grantwilliams-ai
```

`claude plugin enable five-moves@grantwilliams-ai` turns it on again.

**Something wrong?** Type `/fm-report` by itself in Claude Code's message box, read the block it shows, and paste only that block (not the file path under it) into a new issue at [github.com/grantwilliams-ai/five-moves/issues](https://github.com/grantwilliams-ai/five-moves/issues). The block gives what usually settles it: the versions, your system, the session's state and the plugin's own findings. It leaves out the conversation's words, paths and ids ([what is in it](docs/REPORTING.md)); read it before you post it. If Claude Code will not start or the install failed, open the issue and write "no block" in its first box. The form then asks what you were doing, what you expected and what happened. Never send an Archive copy, a conversation or `saved-conversations.html`: they hold your work. A vulnerability is not a public issue: [SECURITY.md](SECURITY.md). To send a fix: [CONTRIBUTING.md](CONTRIBUTING.md).

If you take the time to try Five Moves, I'll take the time to help you make it work. I'm committed to making this work for anyone who wants to try it. — Grant Williams

## Updating

If Claude Code is open, type `/exit` first. Then run these two lines in your terminal, one at a time, and start Claude Code again:

```bash
claude plugin marketplace update grantwilliams-ai
```

```bash
claude plugin update five-moves@grantwilliams-ai
```

A held session is still held when you open it again after the update. One `/fm-release` still ends it. The exception is a hold that could not be saved to disk (`/fm-status` says so): a restart may not find it again.

## Removing it

Removing the plugin keeps its data folder, including your saved copies. For each Archive you want to keep, type `/fm-status` in that conversation until it confirms the Archive and names the saved folder. Then type `/fm-open` to update the list. Then type `/exit` and run these two lines in your terminal. They remove the plugin and its marketplace, and that is all you need to do:

```bash
claude plugin uninstall five-moves@grantwilliams-ai
```

```bash
claude plugin marketplace remove grantwilliams-ai
```

Your copies stay in the plugin's own folder, by default `~/.claude/five-moves/` (on Windows `%USERPROFILE%\.claude\five-moves\`). What else stays there, how to move your copies out, and how to delete that folder: [removing saved copies](docs/REMOVING_SAVED_COPIES.md).

## More

- [The offer in full](docs/THE_OFFER.md)
- [Daily use](docs/DAILY_USE.md): what you see in a pause, copying text, the desktop app, and going back to an archived conversation
- [The plugin's page](five-moves/README.md): options, scripts, the commands in full, and every message with what to do
- [Using Five Moves on Windows](docs/USING_ON_WINDOWS.md)
- [How it works](docs/HOW_IT_WORKS.md)
- [Every known limit](docs/LIMITS.md)
- [What was run](docs/TESTING.md)
- [A test with and without the plugin](https://aisteward.ai/research/claude-code-plugin-test/) (December 2026): three Claude models ran the same jobs both ways, 470 sessions. No session used Pause or Archive. Counts, limits and public data are on that page.
- [Version history](docs/HISTORY.md)

## License and credit

MIT license ([LICENSE](LICENSE)). By Grant Williams, with heavy help from AI models made by several companies. [Who helped](docs/CREDITS.md).
