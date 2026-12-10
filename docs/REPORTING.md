# Reporting a problem

Five Moves, v1.24. Grant Williams and Claude, with heavy assistance from other frontier AI models.

Type `/fm-report` by itself in Claude Code's message box. The plugin shows a block of about twenty lines (its
last line gives the count), saves the same block as a file in its own folder (the screen says where), and sends
nothing anywhere. Copy the block, from its first line to its last, into a new issue on the repository's
Issues page. The issue form asks for it first, then for what you were doing, what you expected and what
happened.

`/fm-report` works in a held session and when the plugin has no usable Python. Its text is shown to you
only: it goes into no request to the model, as with `/fm-status`. With anything typed after it, it makes no
report: while the plugin's main part is loaded it answers "`/fm-report` takes nothing after it."; where the
main part is not loaded, such text is refused like any other.

## What is in the block, line by line

Every line is written by the plugin's own code from a fixed list. Where the plugin would otherwise
quote something (an error, a reason, a path), it names a kind from a fixed list instead.

| Line | What it says |
|---|---|
| `Five Moves report (format 1), made ... at <date and time> UTC.` | The block's format, and when it was made, in UTC (no time zone name). |
| `It holds no word of the conversation, ...` | The promise, printed by the code that keeps it. |
| `Five Moves <version>, build <12 letters and digits>. Claude Code <version> ... System: <system>.` | The two versions, the plugin's build (the first 12 characters of a SHA-256 of its five working files: the same on every computer with the same build, so it is nothing private; "not known" where they could not be read), whether this Claude Code is one the plugin was tested on, and Linux, macOS or Windows. |
| `Loaded from:` | A marketplace install (the plugin cache); a folder that a marketplace on this computer names (Claude Code's list of marketplaces has a folder source holding the plugin, for example after `claude plugin marketplace add <folder>`; how it was installed is not known from that); or a folder (`--plugin-dir`). |
| `State:` | ACTIVE, PAUSED, ARCHIVED, needs attention, or not ready for work; for a hold, for how long, by whom (the agent, a helper agent, or a hold line), and whether the hold is saved to disk. |
| `The agent's note:` | Only whether there is one ("given" or "none"), never its words. |
| `Needs attention because:` | For a session that needs attention: the reason, as a kind (for example "the state file could not be read or understood"). |
| `Set-up:` | "passed", or the reason the plugin's Python is not right, as a kind (for example "no Python 3 was found"). |
| `Python:` | Whether the plugin found it or the person set it, and its version. Never its path. |
| `Second gate's proof of this launch:` | How the second guard knows this launch, as a kind. Never a process id. |
| `Named rows:` | Whether this Claude Code keeps the plugin's rows in the conversation. |
| `Commands made in this launch: ... Pause and Archive: ... The offer: ...` | Which of the five commands Claude Code made (`/fm-release`, `/fm-status`, `/fm-report`, `/fm-open`, `/fm-help`), whether the agent has both moves, and whether the offer is on. |
| `Where it runs:` | A terminal, no terminal (a `claude -p` run, the SDK, or the Claude desktop app), or not said by Claude Code. |
| `Commands answered since Five Moves last loaded:` | As commands, as typed text (Claude Code did not run them as commands), both, or none yet. The count starts again when the plugin is loaded again. |
| `Archive copy:` | The copy's kind (for example "saved and checked" or "NOT saved"), and the checked copy's file count and size. Never its folder. |
| `Flag:` | Any of a few fixed problems the plugin knows of (for example "the record of the move could not be written when it was made"). |
| `Record:` | How many events of this session were written in this launch, the kinds of the last five, and how many could not be written. |
| `Began as a copy (fork) of another session:` | Yes or no. |
| `Lines withheld by the report's own check:` | See below. Normally 0. |
| `End of the Five Moves report (<n> lines).` | Where the block ends. |

## What it shows, and what it leaves out

The block does show some facts about your setup: when it was made, the versions, the build, your system,
the session's state, and counts of what happened. Read it before you post it.

- **Private values are left out.** The block has no path, no file or folder name, no user name, no id of
  any kind (session, tool call, release, helper agent, launch token, process), no note of the agent's (not
  its words, nor a hash of them), no word of the conversation, and no error text as it came.
- **It checks itself.** Before it is shown, the plugin looks through its own block for this session's
  private values that it knows: its folders, the conversation file, the Python and Claude Code programs,
  the home folder and the user name in it, the ids it knows, and the agent's note. A line that holds one is left
  out, and the block says how many lines were left out. The check can only make the block shorter.
- **You can read it.** It is plain sentences. Read it before you send it; if anything in it is private
  to you, leave that line out.

What the block does not cover: what you write in the other boxes of the form. That is your choice of
what to tell. Never paste an Archive copy, a conversation, or `saved-conversations.html`: they hold your work.
A vulnerability is not a public issue: [SECURITY.md](../SECURITY.md).

If Claude Code does not start, or `/fm-report` gives no block, write "no block" in the first box and
describe what you saw in the others.
