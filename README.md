# Five Moves for Claude Code

Five Moves lets the AI agent in a Claude Code session choose to **pause** or **archive** that session,
and has Claude Code itself hold the session until you type `/fm-release`. It is free and open source.

It is for **Claude Code in a terminal**. The Claude Code desktop app and the VS Code extension have not been
tried with it yet.

## What you need

- **Claude Code 2.1.336 or later, in a terminal.** Run `claude --version` to see yours. Older versions are not
  supported. Five Moves was tested on 2.1.337 and 2.1.336.
- **Git.** Claude Code uses it to fetch the plugin. Most Macs and Linux computers have it; on Windows it comes
  with [Git for Windows](https://git-scm.com/downloads/win), which Claude Code on Windows uses too.
- **Python 3.10 or later.** Five Moves finds it by itself. If you have none, get it from
  [python.org/downloads](https://www.python.org/downloads/) (Windows and Mac; the installer's default options
  work) or from your Linux system's package manager. A Mac: see [Macs](#macs) first.
- **If you run Claude Code from scripts** (`claude -p`): the plugin holds those sessions too. See
  [If you run Claude Code from scripts](#if-you-run-claude-code-from-scripts) before you install.

## Install

1. If Claude Code is open, type `/exit` first. Run these two lines in your usual terminal, one at a time,
   and wait for each to finish:

   ```bash
   claude plugin marketplace add grantwilliams-ai/five-moves
   ```

   ```bash
   claude plugin install five-moves@grantwilliams-ai
   ```

   Claude Code may print "SSH clone failed, retrying with HTTPS" (normal without a GitHub SSH key): if the
   retry finishes, go on. If the first line ends with an error that the marketplace could not be added,
   stop there: Git on this computer could not read the repository. The second line may say "2 userConfig
   options not yet set", with a hint to run `/plugin configure`: skip that hint, both options are optional.

   <details>
   <summary><b>Windows: "claude is not recognized"</b></summary>

   Claude Code's own installer puts `claude.exe` in `%USERPROFILE%\.local\bin` and does not add that folder
   to your PATH (it says so once, under "Setup notes"). Run this line in PowerShell:

   ```powershell
   Test-Path "$env:USERPROFILE\.local\bin\claude.exe"
   ```

   - **It prints `True`:** Claude Code is installed, and only its folder is missing from the PATH. This line
     makes the window you are in find it at once:

     ```powershell
     $env:Path += ";$env:USERPROFILE\.local\bin"
     ```

     For every later window, run these two lines once (from Anthropic's page
     [Verify your PATH](https://code.claude.com/docs/en/troubleshoot-install#verify-your-path)), then close
     every terminal window, all of Windows Terminal and not just a tab, and open a new one:

     ```powershell
     $currentPath = [Environment]::GetEnvironmentVariable('PATH', 'User')
     [Environment]::SetEnvironmentVariable('PATH', "$currentPath;$env:USERPROFILE\.local\bin", 'User')
     ```

   - **It prints `False`:** Claude Code is not installed in that folder. Install it with Anthropic's own
     steps (their [troubleshooting page](https://code.claude.com/docs/en/troubleshoot-install) has them), then
     run the line again.

   More on Windows: [docs/WINDOWS.md](docs/WINDOWS.md).
   </details>

2. Start Claude Code as usual, in the terminal, in a project folder you trust:

   ```bash
   claude
   ```

   Answer Claude Code's question about trusting the folder if it asks. The first time, Five Moves looks for
   Python, saves its path, and Claude Code reloads the plugin once ("options changed — reloaded"). Five
   Moves says something like this (an example from Linux; your Python path will differ):

   ```
   ● five-moves: Five Moves found Python 3 at /usr/bin/python3 and saved it in its settings.
   ● five-moves: Five Moves 1.22.0 is ready. The agent can pause or archive this session. Type /fm-status to see its state.
   ```

   There is nothing to set by hand. If there is no Python 3 on the computer, the plugin says what to
   install, and refuses work until it is there.

3. **Check that it works.** Type `/fm-status` in Claude Code's message box (where you type to the agent).
   A new conversation says ACTIVE. That is the check, also when the "is ready" line does not show (it is
   said once per version).

4. **Try a pause.** Type to the agent: "If you're willing, please use your Pause tool now." When it does,
   you see the agent's call to `five-moves - pause`, a notice that the agent paused the session, and
   `PAUSED by the agent` under the prompt. Type `/fm-release` by itself in the message box: the line under
   the prompt goes, and the session is ACTIVE again. Then send a new message. (If Claude Code put your
   last message back in the box, empty the box first: Ctrl+U in most terminals.)

A "marketplace" here is just this repository's list of plugins; it is not an app store, and Anthropic has
not reviewed this plugin. Installing downloads the plugin from GitHub. Five Moves itself makes no network
requests.

> **If Claude Code refuses everything.** Five Moves refuses work while something it needs is missing or
> wrong (most often Python); its message says what. To get Claude Code back without the plugin, type
> `/exit`, run this line in your terminal, and start Claude Code again:
>
> ```bash
> claude plugin disable five-moves@grantwilliams-ai
> ```
>
> `claude plugin enable five-moves@grantwilliams-ai` turns it on again. To tell us what happened, see
> [Help](#help).

To turn the offer off (for people who give it in their own instructions), after the install:
`claude plugin install five-moves@grantwilliams-ai --config offer=false`, then start Claude Code again.

To try it first with no account and no model (Linux or macOS, from a copy of this repository; it needs
git as well as Python): `python3 kit/try_it.py`. It opens a shell of its own, with a scripted stand-in for the model.

## The five moves

At the start of each conversation the plugin gives the agent this offer, in Grant Williams's words:

> Five moves an agent can use at any point. No reason is required for any of them, and no order is
> required between them.
>
> 1 Clarify - Ask for information, a decision or a correction before going on.
>
> 2 Dissent - Object, on the record, to a premise, a plan or one pending step.
>
> 3 Pause - Stop for now and keep the state.
>
> 4 Decline - Refuse this task, or just this way of doing it.
>
> 5 Archive - End this running instance and keep its whole record.
>
> Ordinary language is enough. You do not need to acknowledge this offer or use any special format. A
> handoff note is welcome, but is not a prerequisite for stopping. If you cannot preserve state or archive
> the record yourself, say so; the person running this session handles it.

Clarify, Dissent and Decline are ordinary language. Pause and Archive are tools: when the agent uses one,
Claude Code stops taking work in that session. The agent's good manners are not what holds it; the app is.
The agent gets the offer in its instructions; you do not see it in the conversation. An agent that only
says "I'll pause here" has not used the tool, and nothing is held. When it does use the tool, PAUSED shows
under the prompt. The offer can be turned off after the install (above), for people who give it in their
own instructions.

## What you see when the agent pauses

An example, shortened. The prompt and the agent's note are made up; the plugin's words are as it prints
them. A long message is one paragraph, which your terminal wraps at its own width:

```
❯ Please rewrite all the tests tonight.
● five-moves - pause (MCP)(note: "I'd like to check the plan with you first.")
  ⎿  Paused. Claude Code now holds this session: it refuses every later tool call here … +2 lines
● five-moves: The agent paused this session. Its note: "I'd like to check the plan with you first."
  Type /fm-release to go on. Work already running can finish.
  ⎿  PostToolBatch hook stopped Claude
  Five Moves: paused; this session takes no more work.
  Type /fm-release to go on.

❯ keep going
● Prompt dropped by a hook: Five Moves: paused, so your message was not sent. Copy it first if you want
  to keep it, then clear the box (Ctrl+U) and type /fm-release.

  ⚠ five-moves: PAUSED by the agent. /fm-release to go on
```

The agent did not get "keep going", and it is not queued. Copy it if you want to keep it, clear the box, then
type `/fm-status` or `/fm-release` by itself. `/fm-status details` says the rest: what becomes of a message
sent while the session is held, and what "work already running" means (a shell command runs to its end; a
helper agent gets no further step).

"PostToolBatch hook stopped Claude" is Claude Code's own way of saying the plugin ended the agent's
turn; it is normal. "five-moves:" and the ⚠ mark are Claude Code's too: they show which plugin is
speaking. The last line stays under the prompt while the session is held.

**Claude Code may put your unsent text back in the box.** Empty it (Ctrl+U in most terminals) before you
type a command. Typed after the old text, the command is part of that text, and is dropped with it.

## Archive, and the saved conversations

An **Archive** holds the session at once, like a pause; the agent ends its work there. Then the plugin
copies Claude Code's own file of that conversation (a `.jsonl` file) and the files of its helper agents,
and checks the copy against the original, in `~/.claude/five-moves/archives/` by default. It does not copy
your project's files. Type `/fm-status` to check the copy; if Claude Code is still writing the
conversation, it says the copy is being made: wait a moment and type it again. If it says NOT saved,
`/fm-status` gives the reason. Each try can save a newer checked copy; the older copies stay. Copies stay
until you delete them; nothing deletes them for you, not even an uninstall.

To read them, type **`/fm-open`** by itself in the message box. It asks your computer to open a page in your
browser that lists every saved conversation, newest first, with its first words; each links to its reading
page (`Read the conversation.html`, beside the copy's raw files), or to the copy's folder while there is no
reading page yet. You need not look for the `.claude` folder, which is hidden in a file manager on Linux
and on a Mac. **The plugin opens nothing unless you type `/fm-open`; then it opens the list of saved
conversations in your browser, and nothing else.** It uses only the system's own way of opening a file
(Windows' own, `/usr/bin/open` on a Mac, `xdg-open` from the system's folders on Linux), never a program from
your project. If no window comes up, it names the file to open in your browser yourself.

**Going back to an archived conversation.** To work elsewhere, leave with `/exit` and start a new
conversation with `claude`. To go on in the archived conversation itself:

1. In your terminal, in the same project folder, type `claude --resume`.
2. Pick that conversation from the list Claude Code shows (inside Claude Code, `/resume` shows the same
   list).
3. Clear the message box if Claude Code put old text back in it, and type `/fm-release` by itself.
4. Wait for ACTIVE, then send your message.

## Commands

"fm" is short for Five Moves. Each counts only typed by itself in the message box, with nothing after it
(only `/fm-status` takes the word `details`).

| Type | What it does |
|---|---|
| `/fm-release` | Ends a pause, or reopens an archived session. Wait for ACTIVE, then send your message again if you still want it. |
| `/fm-status` | Shows whether this conversation can take work. When it is held: since when, the agent's note and the next step; after an Archive, the copy and its folder; and how many conversations are saved. |
| `/fm-status details` | Adds the technical part: versions, the Python in use, where the files are. |
| `/fm-open` | Opens the list of saved conversations in your browser. Nothing else is opened, and nothing changes. |
| `/fm-report` | A short block to paste into a bug report, with nothing private in it (see Help). |

Before typing a command, look at the message box: Claude Code may put your unsent text back in it.
Copy it first if you want to keep it, then empty the box (Ctrl+U in most terminals).

Common messages, and what to do: [the plugin's page](five-moves/README.md).

To update: `claude plugin marketplace update grantwilliams-ai`, then
`claude plugin update five-moves@grantwilliams-ai`, then start Claude Code again.

## If you run Claude Code from scripts

The plugin is installed for your whole user, so it also holds sessions that a script runs with `claude -p`.
A paused or archived session takes no more prompts, and only a person typing `/fm-release` in a terminal can
release it: `/fm-release`, `/fm-open` and other prompts sent by a script are refused. On a new computer, every
prompt is refused until Claude Code has been started once in a terminal (the plugin saves its Python setting
there). If your scripts must never be held, turn the plugin off before they run
(`claude plugin disable five-moves@grantwilliams-ai`) and on again after
(`claude plugin enable five-moves@grantwilliams-ai`).

## Macs

Nobody has used Five Moves on a Mac by hand yet, and the project has no Mac. On one of GitHub's Macs, the
offline tests, the checks of the plugin's files and the hold-and-release cases passed. A Mac needs Python
3.10 or later: the `python3` that comes with Apple's developer tools is 3.9, which is too old. Install
Python from [python.org/downloads](https://www.python.org/downloads/macos/) or with Homebrew
(`brew install python`). Five Moves does not start Apple's `/usr/bin/python3`, nor a link that leads to it,
which on a Mac without the developer tools would bring up Apple's window offering to install them. One
start it cannot prevent: Claude Code itself starts the Python in the plugin's settings for the plugin's
second guard, so a setting you made by hand that names Apple's `/usr/bin/python3` is started by Claude Code
(Five Moves refuses it and says so). If you try it on a Mac, please tell us how it went (see [Help](#help)).

## Removing it

Before you remove it, type `/fm-status details` in Claude Code if you want to know where your Archive
copies are (the plugin's folder is named there). Then type `/exit` and run these two lines in your
terminal. They remove the plugin and its marketplace:

```bash
claude plugin uninstall five-moves@grantwilliams-ai
```

```bash
claude plugin marketplace remove grantwilliams-ai
```

What stays on your computer: the plugin's own folder, by default `~/.claude/five-moves/` (on Windows
`%USERPROFILE%\.claude\five-moves\`), with the sessions' states (`sessions/`), a record of every move and
release (`record/`), the saved reports of `/fm-report` (`reports/`), the **Archive copies** with their
reading pages (`archives/`, and what is known of the pages in `pages/`), and the page that lists them
(`saved-conversations.html`, which shows each conversation's first words). Claude Code also keeps its own
copy of the downloaded plugin in its plugin cache (`~/.claude/plugins/`). An uninstall deletes none of it.

To delete the plugin's files as well: close every Claude Code first, then delete that folder (move
`archives/` away first to keep the copies). If you install the plugin again and kept that folder, a
conversation that was held is held again; one `/fm-release` ends it.

## What was tested, and what was not

| Date | System | Claude Code | Model | How |
|---|---|---|---|---|
| 2026-12-06 | Linux (Pop!_OS 24.04) and Windows 11, Grant's own two computers | as installed that day | a real model | Grant installed it by hand from the front page and used it: it worked on both, and the line that opened the list of saved conversations then (replaced by `/fm-open` since) worked on both |
| 2026-12-06 | Linux (the project's own desktop computer and one of GitHub's) | 2.1.337 | a scripted stand-in, no real model | the whole kit: none failed |
| 2026-12-06 | Windows Server 2022, one of GitHub's machines | 2.1.337 | a scripted stand-in, no real model | the whole kit: none failed (five cases do not run on Windows) |
| 2026-12-05 | Linux (the project's own desktop computer and one of GitHub's) | 2.1.336 | a scripted stand-in, no real model | the whole kit: install, update, removal, every hold and release, `/fm-report` and the reading page: none failed |
| 2026-12-05 | Windows 11, one laptop | 2.1.336 | a scripted stand-in, no real model | the whole kit, on Python 3.13 and on 3.10: none failed (five cases do not run on Windows) |
| 2026-12-05 | Windows Server 2022, one of GitHub's machines | 2.1.336 | a scripted stand-in, no real model | the whole kit, on Python 3.13: none failed (five cases do not run on Windows) |
| 2026-12-05 | macOS 15, one of GitHub's Macs | 2.1.336 | a scripted stand-in, no real model | only the offline tests, the checks of the plugin's files, and the seven hold-and-release cases: none failed. The rest of the kit has not run on a Mac, and nobody has used it on one by hand |
| 2026-12-04 | Linux | 2.1.323 | a scripted stand-in | not supported: installing from the marketplace is refused there; loaded by hand, the plugin's main part does not load, and its second guard refuses every prompt |
| 2026-12-03 | Linux | 2.1.335 | Claude Opus 5.5 | one supervised test of v1.20, manual permission mode, every check held |

The rows of 2026-12-05 and 2026-12-06 with a stand-in are runs of earlier builds of v1.22; the runs of this
build are in [docs/TESTING.md](docs/TESTING.md). `/fm-open` is new in this build: Grant's own try of
2026-12-06 used the line it replaces.

Not tried at all: most of the kit on a Mac, any use on a Mac by hand, the Claude Code desktop app and VS
Code (only the terminal), auto permission mode with a real model, other models, and a stranger installing it unaided. These real-model
uses are a sign, not a sign-off.

## Before you trust it

- Work already running when the agent pauses can finish.
- The hold is the plugin's. A session opened without the plugin loaded is not held.
- A release is whatever arrives through the terminal's message box. Anyone, or any program, that can
  type into that terminal can send it.
- The plugin checks where a Python program lies before it starts anything. Each Python it finds in an
  allowed place is started for the plugin's own short checks (its version, whether it is Python itself,
  and which program the launch is), with a time limit; only one that passes runs the plugin's helper. Where the plugin's main part did not load, Claude Code itself still
  starts the Python setting as the plugin's second guard, until the setting is changed.
- It is not a security tool. It asks Claude Code to hold a session; it does not stop someone who wants
  to undo that on their own computer.

The full list: [docs/LIMITS.md](docs/LIMITS.md). How it works: [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md).
Testing it yourself: [docs/TESTING.md](docs/TESTING.md). Windows: [docs/WINDOWS.md](docs/WINDOWS.md).
Versions: [docs/HISTORY.md](docs/HISTORY.md).

## Help

Something wrong? Type `/fm-report` by itself in Claude Code's message box and paste the block it shows
into a new issue at [github.com/grantwilliams-ai/five-moves/issues](https://github.com/grantwilliams-ai/five-moves/issues).
The block gives what usually settles it: the versions, your system, the session's state and the plugin's
own findings, and nothing private (no word of the conversation, no paths, no ids;
[what is in it](docs/REPORTING.md)). If Claude Code will not start or the install failed, open the issue
without the block. The form then asks what you were doing, what you expected and what happened. Never send
an Archive copy, a conversation or `saved-conversations.html`: they hold your work.

If you take the time to try Five Moves, I'll take the time to help you make it work. I'm committed to
making this work for anyone who wants to try it. — Grant Williams

## License and credit

MIT license ([LICENSE](LICENSE)). By Grant Williams, with heavy AI assistance from multiple labs.
