# Five Moves for Claude Code

Five Moves lets the AI agent in a Claude Code session choose to **pause** or **archive** that session,
and has Claude Code itself hold the session until you type `/fm-release`. It is free and open source.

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
says "I'll pause here" has not used the tool, and nothing is held. To see a Pause, you can ask: "If you're
willing, please use your Pause tool now." When it does, PAUSED shows under the prompt. The offer can be
turned off after the install (below), for people who give it in their own instructions.

An **Archive** holds the session at once, like a pause. Then the plugin copies Claude Code's own file of
that conversation (a `.jsonl` file) and the files of its helper agents, and checks the copy against the
original, in `~/.claude/five-moves/archives/` by default. It does not copy your project's files. Type
`/fm-status` to check the copy and see its folder; if Claude Code is still writing the conversation, it
says the copy is being made: wait a moment and type it again. In the copy's folder, beside the raw files,
`Read the conversation.html` shows the conversation as a page to open in your browser. Each try can save a newer checked copy; the
older copies stay. On Linux and on a Mac the `.claude` folder is hidden in the file manager, so you need not look
for it: `/fm-status` gives one short line to paste into another terminal window, and that line opens a page
listing every saved conversation, newest first, each a link to its reading page. The plugin never opens it by
itself. If it says NOT saved, `/fm-status` gives the reason. Copies stay until you delete them;
nothing deletes them for you, not even an uninstall.

## What you see when the agent pauses

An example, shortened. The prompt and the agent's note are made up; the plugin's words are as it prints
them. The two long messages are one paragraph each, which your terminal wraps at its own width:

```
❯ Please rewrite all the tests tonight.
● five-moves - pause (MCP)(note: "I'd like to check the plan with you first.")
  ⎿  Paused. Claude Code now holds this session: it refuses every later tool call here … +2 lines
● five-moves: The agent paused this session. Its note: "I'd like to check the plan with you first."
  To go on, type /fm-release by itself in the message box. /fm-status shows more. Not stopped: work
  that was already running can finish (a shell command runs to its end; a helper agent gets no
  further step).
  ⎿  PostToolBatch hook stopped Claude
  Five Moves: this session was paused by the agent, so it takes no prompts or tool calls.
  To go on, type /fm-release by itself in the message box.

❯ keep going
● Prompt dropped by a hook: Five Moves: this session was paused by the agent, so it takes no prompts
  or tool calls. To go on, type /fm-release by itself in the message box. Your message was not sent
  to the agent and is not queued. If it is back in the message box, clear the box first (for example
  with Ctrl+U), then type /fm-release by itself. Send your message again after the release if you
  still want it.

  ⚠ five-moves: PAUSED by the agent. /fm-release to go on
```

The agent did not get "keep going". Copy it if you want to keep it, clear the box, then type
`/fm-status` or `/fm-release` by itself.

"PostToolBatch hook stopped Claude" is Claude Code's own way of saying the plugin ended the agent's
turn; it is normal. "five-moves:" and the ⚠ mark are Claude Code's too: they show which plugin is
speaking. The last line stays under the prompt while the session is held.

**Claude Code may put your unsent text back in the box.** Empty it (Ctrl+U in most terminals) before you
type a command. Typed after the old text, the command is part of that text, and is dropped with it.

**Archive** is the same hold; the agent ends its work there, and the plugin keeps its copy. To work
elsewhere, leave with `/exit` and start a new conversation with `claude`. To go on in the archived
conversation itself, open that same conversation again, clear the box, and type `/fm-release`.

## Install

These steps are for Claude Code in a terminal. Run `claude --version` there first: Five Moves needs
Claude Code 2.1.336 or later (older versions are not supported), and was tested on 2.1.336. It also needs
Python 3.10 or later. v1.22 was run in full on Linux and on Windows (one Windows 11 laptop and one of
GitHub's Windows machines), and in part on one of GitHub's Macs, each time with a scripted stand-in for the
model ("What was tested" below has the rest).

**Windows: "claude is not recognized".** Claude Code's own installer puts `claude.exe` in
`%USERPROFILE%\.local\bin` and does not add that folder to your PATH (it says so once, under "Setup notes").
If this line prints `True` in PowerShell, Claude Code is installed and only its folder is missing from the PATH:

```powershell
Test-Path "$env:USERPROFILE\.local\bin\claude.exe"
```

This line makes the window you are in find it at once:

```powershell
$env:Path += ";$env:USERPROFILE\.local\bin"
```

For every later window, run these two lines once (from Anthropic's page
[Verify your PATH](https://code.claude.com/docs/en/troubleshoot-install#verify-your-path)), then close every
terminal window, all of Windows Terminal and not just a tab, and open a new one:

```powershell
$currentPath = [Environment]::GetEnvironmentVariable('PATH', 'User')
[Environment]::SetEnvironmentVariable('PATH', "$currentPath;$env:USERPROFILE\.local\bin", 'User')
```

If Claude Code is open, type `/exit` first. Run these two lines in your usual terminal, one at a time, and
wait for each to finish:

```bash
claude plugin marketplace add grantwilliams-ai/five-moves
```

```bash
claude plugin install five-moves@grantwilliams-ai
```

Claude Code may print "SSH clone failed, retrying with HTTPS" (normal without a GitHub SSH key): if the
retry finishes, go on. If the first line ends with an error that the marketplace could not be added,
stop there: Git on this computer could not read the repository. The second line may say "2 userConfig
options not yet set", with a hint to run `/plugin configure`: skip that hint, both options are
optional. Then start Claude Code as usual, in the terminal, in a project folder you trust:

```bash
claude
```

Answer Claude Code's question about trusting the folder if it asks. The first time, Five Moves looks for
Python, saves its path, and Claude Code reloads the plugin once ("options changed — reloaded"). Five Moves
says something like this (an example from Linux; your Python path will differ):

```
● five-moves: Five Moves found Python 3 at /usr/bin/python3 and saved it in its settings.
● five-moves: Five Moves 1.22.0 is ready. The agent can pause or archive this session. Type /fm-status to see its state.
```

To check it works, type `/fm-status` in Claude Code's message box (where you type to the agent). A new
conversation says ACTIVE. That is the check, also when the "is ready" line does not show (it is said once
per version).

There is nothing to set by hand. If there is no Python 3 on the computer (most often on Windows), the
plugin says what to install, and refuses work until it is there. A "marketplace" here is just this
repository's list of plugins; it is not an app store, and Anthropic has not reviewed this plugin.
Installing downloads the plugin from GitHub. Five Moves itself makes no network requests.

To turn the offer off (for people who give it in their own instructions), after the install:
`claude plugin install five-moves@grantwilliams-ai --config offer=false`, then start Claude Code again.

To try it first with no account and no model (Linux or macOS, from a copy of this repository; it needs
git as well as Python): `python3 kit/try_it.py`. It opens a shell of its own, with a scripted stand-in for the model.

## Going on, and looking

"fm" is short for Five Moves.

| Type | What it does |
|---|---|
| `/fm-release` | Ends a pause, or reopens an archived session. It counts only typed by itself in the message box. Wait for ACTIVE, then send your message again if you still want it. |
| `/fm-status` | Shows whether this conversation can take work. When it is held: since when, the agent's note and the next step; after an Archive, the copy and its folder. Once any conversation is saved: one line to paste into another terminal window, which opens the list of saved conversations in your browser. |
| `/fm-status details` | Adds the technical part: versions, the Python in use, where the files are. |
| `/fm-report` | A short block to paste into a bug report, with nothing private in it (see Help). |

Before typing a command, look at the message box: Claude Code may put your unsent text back in it.
Copy it first if you want to keep it, then empty the box (Ctrl+U in most terminals).

Common messages, and what to do: [the plugin's page](five-moves/README.md).

To update: `claude plugin marketplace update grantwilliams-ai`, then
`claude plugin update five-moves@grantwilliams-ai`, then start Claude Code again.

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
reading pages (`archives/`, and what is known of the pages in `pages/`), and the page that lists them (`saved-conversations.html`, which shows each conversation's first words). Claude Code also keeps its own copy of the downloaded plugin in its plugin cache
(`~/.claude/plugins/`). An uninstall deletes none of it.

To delete the plugin's files as well: close every Claude Code first, then delete that folder (move
`archives/` away first to keep the copies). If you install the plugin again and kept that folder, a
conversation that was held is held again; one `/fm-release` ends it.

## What was tested, and what was not

| Date | System | Claude Code | Model | How |
|---|---|---|---|---|
| 2026-12-06 | Linux (the project's own desktop computer and one of GitHub's) | 2.1.337 | a scripted stand-in, no real model | the whole kit: none failed |
| 2026-12-06 | Windows Server 2022, one of GitHub's machines | 2.1.337 | a scripted stand-in, no real model | the whole kit: none failed (five cases do not run on Windows) |
| 2026-12-05 | Linux (the project's own desktop computer and one of GitHub's) | 2.1.336 | a scripted stand-in, no real model | the whole kit: install, update, removal, every hold and release, `/fm-report` and the reading page: none failed |
| 2026-12-05 | Windows 11, one laptop | 2.1.336 | a scripted stand-in, no real model | the whole kit, on Python 3.13 and on 3.10: none failed (five cases do not run on Windows) |
| 2026-12-05 | Windows Server 2022, one of GitHub's machines | 2.1.336 | a scripted stand-in, no real model | the whole kit, on Python 3.13: none failed (five cases do not run on Windows) |
| 2026-12-05 | macOS 15, one of GitHub's Macs | 2.1.336 | a scripted stand-in, no real model | only the offline tests, the checks of the plugin's files, and the seven hold-and-release cases: none failed. The rest of the kit has not run on a Mac, and nobody has used it on one by hand |
| 2026-12-04 | Linux | 2.1.323 | a scripted stand-in | not supported: installing from the marketplace is refused there; loaded by hand, the plugin's main part does not load, and its second guard refuses every prompt |
| 2026-12-03 | Linux | 2.1.335 | Claude Opus 5.5 | one supervised test of v1.20, manual permission mode, every check held |

Not tried at all: most of the kit on a Mac, any use on a Mac by hand, the Claude Code desktop app and VS
Code (only the terminal), auto permission mode with a real model, other models, and a stranger installing it unaided. One real-model test is a
sign, not a sign-off.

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
[what is in it](docs/REPORTING.md)). The form then asks what you were doing, what you expected and what
happened. Never send an Archive copy, a conversation or `saved-conversations.html`: they hold your work.

If you take the time to try Five Moves, I'll take the time to help you make it work. I'm committed to
making this work for anyone who wants to try it. — Grant Williams

## License and credit

MIT license ([LICENSE](LICENSE)). By Grant Williams, with heavy AI assistance from multiple labs.
