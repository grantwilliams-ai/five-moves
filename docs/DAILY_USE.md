# Daily use

Five Moves, v1.24. Grant Williams, with heavy help from AI models made by several companies.

What you see when the agent pauses or archives, how to copy and clear the message box, the desktop app, and
how to go back to an archived conversation. Installing, the commands and removing the plugin are on
[the front page](../README.md). Every message the plugin shows, with what to do, is on
[the plugin's page](../five-moves/README.md#what-you-see-what-to-do).

## What you see when the agent pauses

An example from a terminal, shortened. The prompt and the agent's note are made up; the plugin's words are as it
prints them. The marks at the left are Claude Code's, not something you type. A long message is one paragraph,
which your terminal wraps at its own width:

```
❯ Please rewrite all the tests tonight.
● five-moves - pause (MCP)(note: "I'd like to check the plan with you first.")
  ⎿  Paused. Claude Code now holds this session: it refuses every later tool call here … +2 lines
● five-moves: The agent paused this session. Its note: "I'd like to check the plan with you first."
  Type /fm-release to go on. Work already running can finish.
  ⎿  PostToolBatch hook stopped Claude

❯ keep going
● Prompt dropped by a hook: Five Moves: paused, so your message was not sent. Copy it first if you want
  to keep it, then clear the box (Ctrl+U) and type /fm-release.

  ⚠ five-moves: PAUSED by the agent. /fm-release to go on
```

The agent did not get "keep going", and it is not queued. Copy it if you want to keep it, then clear the
box. In a terminal, Ctrl+C does not copy. It clears the box, and pressing it twice closes Claude Code. To
copy, select the text with the mouse, then right-click and choose Copy. On Linux, Ctrl+Shift+C copies a
selection. On Windows Terminal, Ctrl+C copies only when text is already highlighted with the mouse.

"PostToolBatch hook stopped Claude" is Claude Code's own way of saying the plugin ended the agent's turn;
it is normal. "five-moves:" and the ⚠ mark are Claude Code's too. The last line stays under the prompt
while the session is held.

**Claude Code may put your unsent text back in the box.** Empty it (Ctrl+U in most terminals) before you
type a command. Typed after the old text, the command is part of that text, and is dropped with it.
Work already running can finish
([what that means](HOW_IT_WORKS.md#what-it-does)).

## In the Claude desktop app

Five Moves is built for the Claude desktop app's Code conversations, after one start in a terminal (the
front page's [Install](../README.md#install) has the steps). The app runs its own copy of Claude Code, which must
be 2.1.335 or later.

The commands are the same as in a terminal. Where Claude Code does not run a typed command as a command (a
conversation's first message can arrive before Five Moves has made its commands), Five Moves answers it itself.
In a terminal it does not: there such text is an ordinary message, as before. Claude Code's box for the
message says "Five Moves answered /fm-status. Nothing was sent to the agent.", and the answer is Five Moves'
own line. As you type a Five Moves command, the app's command list may say "no command found"; send it anyway, it
works. To end a hold in the app, clear the message box and type `/fm-release` by itself.

In the app, the mark that a message is yours is set by the app, not by a keyboard: a program built to imitate
the app could end a hold ([the limit](LIMITS.md#new-in-v124-the-claude-desktop-app)).

The VS Code extension and Remote Control (phone or web) have not been tried.

## Archive, and the saved conversations

An **Archive** holds the session at once, like a pause; the agent ends its work there. At the Archive, the
plugin copies Claude Code's own file of that conversation and the files of its helper agents, and checks
the copy against the original, in `~/.claude/five-moves/archives/` by default. It does not copy your
project's files. Type `/fm-status` to check the copy. If it says the copy is being made, wait a moment and
type it again. If it says NOT saved, `/fm-status` gives the reason. Older copies stay. Nothing deletes them
for you, not even an uninstall. The copy can be read while the session is still held; the person can
reopen the session by typing `/fm-release`.

To read them, type **`/fm-open`** by itself in the message box. It writes one page,
`saved-conversations.html`, and asks your computer to open it. The page lists every saved conversation,
newest first, with its first words, and under the list holds the reading view of each where one is available. The page is made
only then. **The plugin opens nothing unless you type `/fm-open`; then it opens that one page, and nothing
else.** It does not change the session. If no window comes up, it names the file to open in your browser
yourself. What the page shows, and how to read it on another computer:
[the plugin's page](../five-moves/README.md#archive-copies).

## Going back to an archived conversation

To start a new session in the same window, type `/clear` (a fresh session). To leave, type `/exit`, then
start again with `claude`. To go on in the archived conversation itself:

1. In your terminal, in the same project folder, type `claude --resume`. That folder is named under
   "Folder and software details" at the bottom of the conversation's reading view: in the list page, where
   the view is in it (open those details), and in the reading page beside each copy.
2. Pick that conversation from the list Claude Code shows. Inside Claude Code, `/resume` shows the same
   list, but no PAUSED or ARCHIVED line appears under the prompt until you type `/fm-status` or send a
   message. A message sent while it is held is dropped. Type `/fm-status` first.
3. Clear the message box if Claude Code put old text back in it, and type `/fm-release` by itself.

Before you reopen an archived conversation, type `/fm-status` and see that its copy is saved. If it says the copy
is NOT saved and you reopen anyway, a copy made later holds the conversation as it is then, with what came after
the Archive in it. To keep later work apart from the Archive, start a new conversation instead.
4. Wait for ACTIVE, then send your message.

## The commands, typed

Each command counts only typed by itself in the message box, with nothing after it (only `/fm-status` takes
the word `details`). In a held session a word after one of these commands is not sent to the agent
([which line you see](../five-moves/README.md#the-commands)).

Before typing a command, look at the message box. If old text is back in it, copy it first, then empty
the box (above). Common messages, and what to do: [the plugin's page](../five-moves/README.md).
