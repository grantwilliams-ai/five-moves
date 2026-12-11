# Removing saved copies

Five Moves, v1.24. Grant Williams and Claude, with heavy assistance from other frontier AI models.

Removing the plugin keeps its data folder, including your saved copies. For each Archive you want to keep, type `/fm-status` in that conversation until it confirms the Archive and names the saved folder. Then type `/fm-open` to update the list. If your folder is not the default, type
`/fm-status details` before you remove the plugin, while it still answers: it names the folder. The two lines that remove the
plugin and its marketplace are on the front page, under [Removing it](../README.md#removing-it). This page is
only for what stays afterwards, if you want to move those copies, or delete the plugin's folder yourself.

## The plugin's folder

What stays on your computer: the plugin's own folder, by default `~/.claude/five-moves/` (on Windows
`%USERPROFILE%\.claude\five-moves\`); if yours is elsewhere, `/fm-status details` names it. It holds the
sessions' states, its local record of moves and releases (as far as it could write it), any reports `/fm-report` saved, the Archive
copies with their reading pages, and `saved-conversations.html` (the list, and the reading view of each,
as of the last `/fm-open`). Claude Code also keeps its own copy of the downloaded plugin in
`~/.claude/plugins/`; that is Claude Code's, and these commands do not delete it. The folder names are in
[how it works](HOW_IT_WORKS.md), under "Where it keeps things".

## Moving the copies out, then deleting the folder

**Optional: move the copies out, then delete the folder.** Close every Claude Code first. If your folder
is not the default, put the one `/fm-status details` named in place of the default below. The lines move
`archives/` (the raw copies) and `saved-conversations.html` into a new folder, `five-moves-kept`, beside
each other, so each copy's "All saved conversations" link still finds the list. They stop at the first
error, and stop at once if `five-moves-kept` is already there. They delete nothing.

On Linux:

```bash
src="$HOME/.claude/five-moves"; dest="$HOME/five-moves-kept"; mkdir "$dest" && mv "$src/archives" "$dest/" && { [ ! -e "$src/saved-conversations.html" ] || mv "$src/saved-conversations.html" "$dest/"; } && echo "Moved. Look in $dest before deleting anything."
```

In PowerShell:

```powershell
$src = "$env:USERPROFILE\.claude\five-moves"
$dest = "$env:USERPROFILE\five-moves-kept"
try {
    "Moving $src\archives to $dest\archives"
    Push-Location -LiteralPath (Split-Path -LiteralPath $dest) -ErrorAction Stop
    try {
        New-Item -ItemType Directory -Path . -Name (Split-Path -Leaf $dest) -ErrorAction Stop | Out-Null
    } finally { Pop-Location }
    Move-Item -LiteralPath "$src\archives" -Destination "$dest\archives" -ErrorAction Stop
    if (Test-Path -LiteralPath "$src\saved-conversations.html" -ErrorAction Stop) {
        "Moving $src\saved-conversations.html to $dest\saved-conversations.html"
        Move-Item -LiteralPath "$src\saved-conversations.html" -Destination "$dest\saved-conversations.html" -ErrorAction Stop
    }
    "Moved. Look in $dest before deleting anything."
} catch { "Stopped: $_" }
```

Open `five-moves-kept` and check that your copies are there. Only then, if you want, delete the plugin's
folder, as its own step (without the move above, this deletes the copies too). On Linux:

```bash
rm -rf "$HOME/.claude/five-moves"
```

In PowerShell:

```powershell
$src = "$env:USERPROFILE\.claude\five-moves"
"Deleting $src"
Remove-Item -LiteralPath $src -Recurse -Force
```

## Installing again

If you install the plugin again and kept that folder, a conversation that was held is held again; one
`/fm-release` ends it.
