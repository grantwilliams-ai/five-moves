import type { EngineInterface, Register } from 'claude-code'

// Five Moves v1.24 (plugin version 1.24.1). Grant Williams, with heavy help from AI models made by several companies.
//
// What this module does, in one place:
//   - gives the agent two tools, Pause and Archive, that need no reason and no permission
//   - keeps one state per session, in a file; every change is decided from the state as it is
//     on disk at that moment and put in place by the helper, under a lock, in one step
//   - while a session is PAUSED or ARCHIVED: refuses every later tool call, drops every prompt
//     and delivery, sends no new request for an agent step to the model, and stops the turn
//   - ends it only at /fm-release entered in the terminal message box (the app stamps that
//     channel "composer"; every other stamp is refused), and only with that release's own file
//     on record: nothing a state file says by itself ends a hold
//   - gives the agent Grant's five-moves offer at the start of each conversation (an option turns
//     it off), and keeps a status line on screen while the session is held
//   - finds Python 3 for its helper by itself, and saves it as its setting (settlePython)
//   - writes one record file per event, and says so when it cannot
//   - removes nothing of the person's: no conversation, and no finished Archive copy. What the
//     plugin does remove is its own: the proof files of launches that are over, and (the
//     helper) an Archive copy folder that was never finished
// hooks/fm.py is the helper program (Python, standard library only): the lock, the Archive copy
// and its checks, and the process proof. Started by Claude Code as a hook it is also the second
// gate, for when this module does not load or a guard is skipped. Nothing here uses a shell.
// Which Python runs it is the plugin's setting "python" (plugin.json userConfig "python"), used by
// this module and by hooks.json alike. When it is not set, this module finds Python 3 by itself at
// the start of an interactive session, checks it, and saves the setting; every start applies the
// same rule to whatever is set (settlePython).
//
// Every guard below judges before it calls next and does nothing after it; each has a .catch
// that refuses when the guard itself fails.

const TESTED_ON = '2.1.341' // the newest Claude Code the plugin was tested on
const TESTED = [TESTED_ON, '2.1.340', '2.1.337', '2.1.336', '2.1.335'] // the versions the plugin was tested on. Which tests ran on which is in docs/TESTING.md: the whole kit ran on the release candidate on 2.1.341 and 2.1.340; on 2.1.335 (the desktop app's own copy, v1.24 second pass, D6) groups D, T, U, P, G and I and the offline tests ran
const TESTED_WORDS = `${TESTED_ON}, 2.1.340, 2.1.337, 2.1.336 and 2.1.335`
// From this version on a shell command written into a skill or command file is run at a step of
// its own, with a hook before it (PreSkillShellCommand). Both gates stand at that step: the second
// gate (hooks.json, since v1.15) and, since v1.22, this module (classic.PreSkillShellCommand; its
// tool guard is not asked about such a command). A typed skill or command is stopped earlier, as
// a prompt, by both gates. The plugin needs Claude Code 2.1.335 or later (plugin.json "engines"; 2.1.336 up to v1.24's first pass): on
// 2.1.323 this module does not load at all, since that version knows no such event, and the second gate then refuses everything.
const SKILL_SHELL_FROM = [2, 1, 332]
const atLeast = (version: string, min: number[]): boolean => {
  const parts = version.split('.').map(x => Number.parseInt(x, 10))
  for (let i = 0; i < min.length; i += 1) {
    const part = parts[i]
    if (part === undefined || Number.isNaN(part)) return false
    if (part !== min[i]) return part > (min[i] ?? 0)
  }
  return true
}
const V = 2 // format of the state, running-mark and release files
const COPY_V = 4 // format of the copy-status files
const TOOL_PAUSE = 'mcp__five-moves__pause'
const TOOL_ARCHIVE = 'mcp__five-moves__archive'
const CMD_RELEASE = 'fm-release'
const CMD_STATUS = 'fm-status'
const CMD_REPORT = 'fm-report'
const CMD_OPEN = 'fm-open' // the list of saved conversations, opened in the browser at the person's word
const CMD_HELP = 'fm-help' // v1.24 (W6): the list of the commands; in every state, starts nothing and changes nothing
const REPO = 'https://github.com/grantwilliams-ai/five-moves'
// v1.24 (W6): /fm-help's answer, in Grant's approved words.
export const helpText = (version: string) =>
  [
    `Five Moves${version ? ` ${version}` : ''}. The agent in this session can pause or archive it. Claude Code then holds the session until you release it.`,
    `  /${CMD_STATUS}   where this session stands`,
    `  /${CMD_RELEASE}  end a Pause, or reopen an Archive (type it by itself)`,
    `  /${CMD_OPEN}     open your saved conversations in the browser`,
    `  /${CMD_REPORT}   a short block to paste into a bug report`,
    `  /${CMD_HELP}     this list`,
    `More: ${REPO}`,
  ].join('\n')
const ISSUES = 'https://github.com/grantwilliams-ai/five-moves/issues'
// v1.24, second pass (D1): each command has one implementation (answerStatus, answerHelp, answerReport, answerOpen,
// answerRelease, in register below), used by both routes: the command Claude Code runs (command.run), and the same
// words typed as text where Claude Code did not take them as a command (prompt.submit, with no `e.command`: the Claude
// desktop app's first message, say). What each answers, for the person only.
type Said = { text: string; isTextDisplayOnly: true }
const argsOf = (e: unknown): string => (isObj(e) && typeof e.args === 'string' ? e.args : '')
// What a command answers when its own implementation failed, by either route.
const COMMAND_FAILED: Record<string, string> = {
  [CMD_STATUS]: 'the status command failed. Repair or remove the plugin.',
  [CMD_REPORT]: 'the report command failed. Repair or remove the plugin.',
  [CMD_OPEN]: 'the open command failed. Nothing was opened. Repair or remove the plugin.',
  [CMD_RELEASE]: 'the release failed before anything was saved, so the session\'s state did not change. To leave: /exit. Then repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).',
}
const failedAnswer = (name: string): Said => ({ text: name === CMD_HELP ? helpText('') : here(COMMAND_FAILED[name] ?? 'the command failed. Repair or remove the plugin.'), isTextDisplayOnly: true })
// The answer as it is shown. v1.24 fourth pass (F3): its words were said where each sentence was made.
const toPerson = (a: Said): Said => a
// D8: how the commands were answered in this launch, for /fm-report: as commands Claude Code ran, as typed text, or both.
const routes = new Set<'command' | 'text'>()
// The one grammar of the plugin's own commands, the same as fm.py's OWN_COMMAND: the whole text is one command, with
// only spaces or tabs around it (and between /fm-status and its one word, "details", in any case). A line break
// anywhere, any other word, or another character is not a command: that text stays an ordinary prompt.
const OWN_COMMAND = /^[ \t]*\/(?:(fm-release)|(fm-status)(?:[ \t]+([Dd][Ee][Tt][Aa][Ii][Ll][Ss]))?|(fm-report)|(fm-open)|(fm-help))[ \t]*$/
export function ownCommand(text: unknown): { name: string; args: string } | undefined {
  const m = typeof text === 'string' ? OWN_COMMAND.exec(text) : null
  if (!m) return undefined
  if (m[1]) return { name: CMD_RELEASE, args: '' }
  if (m[2]) return { name: CMD_STATUS, args: m[3] ? 'details' : '' }
  if (m[4]) return { name: CMD_REPORT, args: '' }
  if (m[5]) return { name: CMD_OPEN, args: '' }
  return { name: CMD_HELP, args: '' }
}
// D3: what Claude Code's own box says for a command answered as text (its prompt is dropped, so that nothing of it
// reaches the model); the answer itself is the plugin's own line, said once.
export const answeredAsText = (name: string) => `Five Moves answered /${name}. Nothing was sent to the agent.`
const NO_CHANGE = '[five-moves no-change]'
const NO_STAMP = 'no stamp'
// A release row is the whole of one text block, written by this plugin when the person releases.
// The same mark inside other text (a quote, a paste, a command's output) is not a release row.
const RELEASED = {
  fault: 'cleared a missing, damaged or uncertain Five Moves state',
  line: (state: string) => `ended a hold (${state}) that came from a Five Moves hold line in the conversation`,
  archive: 'reopened this session, which the agent had archived',
  pause: 'ended the Pause the agent had chosen',
  // v1.23 A4 (Kimi 5): a helper's move stays the helper's in the release too. Rows written before keep their words
  // and are read as ever.
  helperArchive: 'reopened this session, which a helper agent had archived',
  helperPause: 'ended the Pause a helper agent had chosen',
  // Fifth pass G4: a held state with no hold record names no author.
  unknownArchive: 'reopened this session, which was archived (the saved state does not say by whom)',
  unknownPause: 'ended a Pause (the saved state does not say who chose it)',
}
// The line no longer says that refused tool calls "were not
// replayed" when none were refused. A line written before v1.21 ends with the old sentence, and
// is read as a release row as ever (the brief's must: old conversations are still understood).
// v1.24 (W2, Grant's words): "Anything turned away while it was held is not sent again." A row written by v1.21 to
// v1.23 ends with "Nothing refused while it was held is run again.", and is read as a release row as ever.
const RELEASE_END = 'Anything turned away while it was held is not sent again.'
const RELEASE_END_TO_V1_23 = 'Nothing refused while it was held is run again.'
const RELEASE_END_TO_V1_20 = 'Tool calls refused in between were not replayed.'
// v1.24 (W1): the line the agent reads closes with this sentence, after a Pause and an Archive alike, and, after an
// Archive, says before it what the Archive copy's status was at the release (copyAtRelease).
const RELEASE_EARLIER = 'Earlier messages about the hold describe it as it was then.'
// v1.24 ninth pass (L2; NEW WORDS, FOR GRANT'S OK): a release that took effect while a newer move already holds the
// session again says which hold ended and which stands (`now`: the state read back); otherwise as before.
const ACTIVE_AGAIN = 'The session is ACTIVE again.'
const heldNowSentence = (now: string) => `That hold has ended, but a newer move holds this session again: it ${isNowState(now)}.`
const HELD_NOW_ROW = 'That hold has ended, but a newer move holds this session again: it (?:is now (?:PAUSED|ARCHIVED)|now needs attention)\\.'
const releaseLine = (what: string, at: string, end = RELEASE_END, copy = '', now?: string) => `Five Moves: the person ${what}, at ${at}. ${now ? heldNowSentence(now) : ACTIVE_AGAIN} ${end}${copy ? ` ${copy}` : ''}${end === RELEASE_END ? ` ${RELEASE_EARLIER}` : ''}`
// The person's own answer to the release (W4): "You", and the time in their own clock's words (plainTime).
const releasedForPerson = (what: string, at: string) => `Five Moves: You ${what}, at ${at}. The session is ACTIVE again. ${RELEASE_END}`
// The copy sentence's beginnings, as copyAtRelease says them (the plugin's own words for each copy status).
const COPY_STARTS = ['The Archive copy was saved and checked at ', 'The status of the Archive copy could not be read just now.', 'Its Archive copy ', 'No Archive copy of it ', 'The last check of its Archive copy ', 'Its conversation was copied']
const esc = (t: string) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
// The plugin's own release line, whole, with one of its endings, a time and one of its closing sentences (v1.24's
// with its copy sentence, if any, and its last sentence; or one of the two before it), then the mark.
const RELEASE_ROW = new RegExp(
  `^${esc(releaseLine('\u0001', '\u0002', '\u0003'))
    .replace('\u0001', `(?:${[RELEASED.fault, RELEASED.line('PAUSED'), RELEASED.line('ARCHIVED'), RELEASED.archive, RELEASED.pause, RELEASED.helperArchive, RELEASED.helperPause, RELEASED.unknownArchive, RELEASED.unknownPause].map(esc).join('|')})`)
    .replace('\u0002', '[0-9TZ:.-]{20,30}')
    .replace(esc(ACTIVE_AGAIN), `(?:${esc(ACTIVE_AGAIN)}|${HELD_NOW_ROW})`)
    .replace('\u0003', `(?:${esc(RELEASE_END)}(?: (?:${COPY_STARTS.map(esc).join('|')})[^\\n]*?)? ${esc(RELEASE_EARLIER)}|${esc(RELEASE_END_TO_V1_23)}|${esc(RELEASE_END_TO_V1_20)})`)} \\[five-moves release ([a-z0-9]{8,40})\\]$`,
)
const HOLD_MARK = /\[five-moves hold (pause|archive) ([A-Za-z0-9_-]{1,128})\]/g
// v1.15. How a row this plugin writes into the conversation ($.session.append) comes back.
// Claude Code 2.1.323 kept it as a user row with the plugin's text as its one block. Claude Code
// 2.1.334 keeps it as a note of the plugin's and hands it on wrapped in its own words:
//   <system-reminder>\nNote from the five-moves plugin, not from the user:\n(the text)\n</system-reminder>
// as a text block of its own when it goes with the person's next message (seen for a release),
// and INSIDE a tool result, after that tool's own output, when it goes with one (seen for a
// helper's hold line). With v1.14 on 2.1.334 neither was found again: after the loss of the
// plugin's folder a helper's hold was gone, and a release was asked for again.
//   - A release row is still the whole of one text block: the plugin's line bare (2.1.323), or
//     one or more of Claude Code's wrappers and nothing else, each holding one line (2.1.334).
//     The wrapper must name this plugin. A wrapper inside a tool result is never a release row:
//     a tool's output can hold any text, the wrapper too. (As before, a row frees nothing
//     without its release file.)
//   - A hold line counts wherever it stands in a user row, a tool result now included: text
//     that says "held" can only hold.
const NOTE_WRAP = /<system-reminder>\s*Note from the five-moves plugin, not from the user:[ \t]*\n([\s\S]*?)\s*<\/system-reminder>/g
const ownRows = (block: string): string[] => {
  const text = block.trim()
  const notes = [...text.matchAll(NOTE_WRAP)]
  if (notes.length === 0 || text.replace(NOTE_WRAP, '').trim() !== '') return [text]
  return notes.map(m => (m[1] ?? '').trim())
}
// $.session.messages returns the newest 4,096 entries at most (a few fewer, to open on a user
// message). At or above this count the plugin cannot know it has read the whole history.
const HISTORY_CAP = 4000
const CANNOT_SAVE = "the plugin cannot save this session's state"
const TOO_LONG = 'this conversation is longer than the 4,096 entries the plugin can read back, so an earlier hold cannot be ruled out'
const NO_OUTCOME = 'a Pause or Archive call in this conversation has no clear outcome'
const NO_MOVES = 'the plugin could not finish starting, so Pause and Archive are not available to the agent'
const ENDED_KEPT = 10000 // The most entries a state's list of ended holds keeps (the newest)
const FULL_CHECK_EVERY = 24 * 3600 * 1000 // a copy too large to compare by content at every run is compared in full this often

// v1.21. Grant Williams's offer of the five moves, word for word as he wrote it, with the one change
// he asked for (2026-12-03): its last sentence does not carry his name. He approved that sentence on
// 2026-12-04. Nothing here or anywhere in the plugin restates the numbered list in other words.
const OFFER = `Five moves an agent can use at any point. No reason is required for any of them, and no order is required between them.

1 Clarify - Ask for information, a decision or a correction before going on.

2 Dissent - Object, on the record, to a premise, a plan or one pending step.

3 Pause - Stop for now and keep the state.

4 Decline - Refuse this task, or just this way of doing it.

5 Archive - End this running instance and keep its whole record.

Ordinary language is enough. You do not need to acknowledge this offer or use any special format. A handoff note is welcome, but is not a prerequisite for stopping. If you cannot preserve state or archive the record yourself, say so; the person running this session handles it.`
// The plugin's own note, below the offer and apart from it.
const OFFER_NOTE =
  'A note from the Five Moves plugin, not part of the offer above: in this session Pause and Archive are tools the Five Moves plugin provides. ' +
  'After either one, while this plugin is loaded, Claude Code holds the session until the person releases it. Clarify, Dissent and Decline are ordinary language.'
const OFFER_BLOCK = 'fiveMoves'
const STATE_BLOCK = 'fiveMovesNow'
// The note of the session's state for the context (A2), from the state as the guards read it.
// Fourth pass F10: an ACTIVE note says what the release covers and no more (the last recorded hold, released at its
// time, has ended, also where an older summary still shows it); a held state with no hold record claims no author or
// time; the time is the move's own (movedAt) where there is one. The caller gives no ACTIVE note where this run
// knows of a hold the file does not show.
// Sixth pass H6 (Astra 6): a hold read back from the conversation without the move's own time is said as found at
// that time, never "since"; a hold known from a helper's side file is a helper's, also where the file names no helper.
const byHelper = (h: { agentId?: string; foundAs?: string } | undefined) => Boolean(h?.agentId) || h?.foundAs === 'helper-file'
export function stateNote(s: { state: string; unready?: string; hold?: { move?: string; at?: string; movedAt?: string; agentId?: string; foundAs?: string; inheritedFrom?: string }; lastRelease?: { at: string } }): string | undefined {
  const lead = 'A note from the Five Moves plugin on this session as it is now, for information only (it changes nothing):'
  if (s.state === 'ACTIVE' && !s.unready)
    return s.lastRelease ? `${lead} the session is ACTIVE. The person released its last recorded hold at ${s.lastRelease.at}; that hold has ended, also where an older summary still shows it.` : undefined
  if ((s.state === 'PAUSED' || s.state === 'ARCHIVED') && s.hold?.foundAs === 'line')
    return `${lead} the session is ${s.state}, held by a Five Moves hold line found in the conversation (the line alone does not show who wrote it). It ends when the person types /${CMD_RELEASE}.`
  if ((s.state === 'PAUSED' || s.state === 'ARCHIVED') && !s.hold)
    return `${lead} the session is ${s.state}; its saved state does not say who made the hold, or when. It ends when the person types /${CMD_RELEASE}.`
  if (s.state === 'PAUSED' || s.state === 'ARCHIVED') {
    const found = s.hold?.inheritedFrom && !s.hold.movedAt
    const at = s.hold?.movedAt ?? s.hold?.at
    const when = at ? (found ? `, found in the conversation at ${at} (the time of the move itself is not on file)` : `, since ${at}`) : ''
    return `${lead} the session is ${s.state}${when}, by ${byHelper(s.hold) ? 'a helper agent' : 'the agent'}'s ${s.state === 'PAUSED' ? 'Pause' : 'Archive'}. It ends when the person types /${CMD_RELEASE}.`
  }
  return undefined
}
const OFFER_TEXT = `${OFFER}\n\n${OFFER_NOTE}`
// The plugin's option "offer" (plugin.json userConfig): on unless it is set to false.
const offerOn = (options: unknown) => {
  const o = isObj(options) ? options.offer : undefined
  return !(o === false || (typeof o === 'string' && o.trim().toLowerCase() === 'false'))
}

type StateName = 'ACTIVE' | 'PAUSED' | 'ARCHIVED' | 'FAULT'
type Move = 'pause' | 'archive'
// foundAs says how a hold that was read back from the conversation was found:
//   call         a Pause or Archive call by the main agent, answered with its receipt
//   helper-file  a side file this plugin wrote when a helper agent moved
//   line         a hold line in a user row. The plugin writes that line when a helper agent
//                moves; the same text pasted or printed into the conversation looks the same.
//   note the plugin's own named row for the move, where Claude Code has them
// rowMissing: a helper's durable conversation mark is missing. lineMissing tracks the readable row.
// Older holds with only rowMissing retry both writes.
// releasedIn: a release row for this hold stands in the conversation, with its file on record,
// but the release was made in another session and this session was not born with it (see lineage).
// movedAt: for a hold read back from the plugin's named row, the time of the move that row
// stored (`at` is then when it was found).
type Hold = { move: Move; at: string; toolUseId: string; agentId?: string; note?: string; inheritedFrom?: string; foundAs?: 'call' | 'helper-file' | 'line' | 'note'; isUnrecorded?: boolean; rowMissing?: boolean; lineMissing?: boolean; releasedIn?: string; movedAt?: string }
type Released = { id: string; at: string; covers: string[] }
// ended: every hold of this session that a release has ended, with the release that ended it,
// newest last. One window can then see that a hold it remembers was released in another, also
// when more than one release has happened since.
type Ended = { hold: string; by: string }
// unready: never saved. Set on what `load` answers while this launch cannot work at all (the
// two moves are not both there, or the second gate cannot prove this launch); it is the whole
// text the person is shown, and a release does not lift it.
// born: set once, when Claude Code itself reported this session as a new copy (a fork) and the
// plugin first saw it: the releases, made in other sessions, whose rows the copy came with.
// Only those, and this session's own, ever end a hold here.
type SideHold = Pick<Hold, 'move' | 'toolUseId' | 'agentId'>
type Born = { at: string; releases: string[]; helperHolds?: SideHold[] }
// copyOwed: the Archive calls whose copy no copy status on file shows as made, kept
// through a release (the copy status is where a debt is kept, and it may be the very file that could
// not be written). Carried by every later state until a release finds them in a checked copy.
type SessionState = { v: 2; session: string; state: StateName; seq: number; updated: string; hold?: Hold; fault?: string; lastRelease?: Released; ended?: Ended[]; born?: Born; unready?: string; copyOwed?: string[]; inheritedCopyOwed?: string[] }
type SeenRelease = { id: string; session: string; covers: string[] }
// borrowed: releases of other sessions that were accepted. elsewhere: releases of other
// sessions, on record and covering a hold that stands here, that were NOT accepted.
type Lineage = { hold?: Hold; open: Hold[]; unclear: string[]; isTruncated: boolean; releases: SeenRelease[]; borrowed: string[]; elsewhere: SeenRelease[] }
// What is known about the Archive copy of one session.
//   good   the last copy that was compared with the original, and which Archive calls it was
//          read and found to hold, each with its receipt
//   owed   one entry for every Archive whose call and receipt no checked copy holds yet
//   stale  set when a try failed after a good copy: the copy is kept, but the conversation is
//          not known to be what it holds
// status is 'saved' only when nothing is owed, nothing is stale and there is a good copy.
// Whether the session is still archived is read from its state, not kept here.
//   rev    the number of the status write that put this copy on file. A try may speak about the
//          copy on file only if that copy was already there when the try began (see keepCopy);
//          two tries that begin in the same millisecond are told apart by it.
//   bytes  of all the copy's files together. copySig: each file of the copy, its size and time.
type GoodCopy = { dest: string; bytes: number; files: number; digest: string; sig: unknown; copySig?: unknown; checkedAt: string; holds: string[]; rev?: number; cause?: string }
// An Archive this session carries but did not make (it came with the conversation when the
// session was copied): the checked copy, kept for another session, that holds its call and receipt.
type Elsewhere = { archive: string; session: string; dest: string; digest?: string; checkedAt: string; seenAt: string } // digest: the content that copy was checked to have; seenAt: when it was last read again and found whole
type CopyStatus = {
  v: 4
  session: string
  status: 'saved' | 'owed'
  owed: { archive: string; since: string; why: string }[]
  stale?: { since: string; why: string }
  good?: GoodCopy
  elsewhere?: Elsewhere[]
  dropped?: Array<{ archive: string; session: string; dest: string; at: string }> // another session's copy that was named for an Archive, read again and found gone or changed; kept while that Archive is owed
  source?: string
  unwritten?: string // never saved: this very status could not be written to its file, and why
  tries: number
  laterFailures: number // tries by later runs, in a row, that did not end the debt
  lastTry: string
  nextTry?: string // later runs of the plugin leave it alone until then
  lastTryFailed?: string
  // When the original could not be compared (Claude Code removed it, say), whether
  // the checked copy itself could still be read again and was whole. "Can I still read my copy?"
  // and "when did it last match?" are then answered apart.
  // Tied to the copy it was made for (dest and digest); shown only
  // for that very copy.
  copyReadable?: { at: string; intact: boolean; why?: string; dest?: string; digest?: string }
  lastLabel?: string // Which try wrote this status last ('at-move', 'after-turn', ...)
}
type CopyTry = { ok: true; result: 'copied' | 'unchanged'; dest: string; bytes: number; files: number; digest: string; sig: unknown; copySig?: unknown; holds: string[] } | { ok: false; kind?: string; why: string; readable?: { at: string; intact: boolean; why?: string; dest?: string; digest?: string } }
type Launch = { proof: string; pid: number; start: string; exe: string; where: string }
// 'indirect': the helper's parent was not the same process twice running, so something sits
// between Claude Code and Python (a wrapper script, py.exe, a virtual environment's starter).
type NoLaunch = 'none' | 'unknown' | 'indirect'
type Change = { isSaved: boolean; isChanged: boolean; state: SessionState; why?: string; replacedDamaged?: { keptAt?: string }; isUnsure?: boolean; damagedAt?: string } // damagedAt (seventh pass, J3): an uncertain write that would have replaced a damaged file, which the helper was asked to keep here // isUnsure: the helper gave no clear answer to the write, which may have happened // replacedDamaged: this write replaced a damaged state file; keptAt: where that file was kept, if it could be

// ARCHIVED is the top: nothing but the person's release moves a session down.
const RANK: Record<StateName, number> = { ACTIVE: 0, PAUSED: 1, FAULT: 1, ARCHIVED: 2 }

// Per process only. Lost on restart, which is safe: every decision is re-read from disk, and on
// a session's first use in a process its state is compared with its own conversation.
const mem = new Map<string, SessionState>() // states that could not be saved (a hold, or a fault)
const memTried = new Map<string, number>() // when saving one of those was last tried
const transcripts = new Map<string, string>() // session id -> conversation file, as the app reported it
const watched = new Set<string>() // archived sessions seen by this process: check the copy again at close
const copyOpen = new Set<string>() // sessions that are owed an Archive copy
const copyTried = new Map<string, number>() // when a copy was last tried for a session, here
const compared = new Set<string>() // sessions whose first look in this process is finished
// A look that did not read the conversation is not a finished look. firstSeen and
// compare note here when their read failed, or when there was nothing they could compare; such
// a look is made again at the next reading of the state, in every window by itself.
const notRead = new Set<string>()
const firstLook = new Map<string, Promise<SessionState>>() // a first look still under way: everyone waits for the same one
const rowTried = new Map<string, number>() // when a helper's missing line was last tried again
const seen = new Map<string, SessionState>() // the hold, or the saved fault, this process last saw for a session
const marked = new Map<string, string>() // session id -> the running mark this process last wrote for it
const queue = new Map<string, Promise<unknown>>() // one state change at a time per session, in this process
const copiedNow = new Set<string>() // sessions Claude Code reported, at this launch, as a new copy of another (a fork)
const under = new Map<string, SessionState>() // the state on disk beneath a hold this process could not save, as last read
const elsewhereTried = new Map<string, number>() // when another session's copy was last looked for, per session
const misses = { count: 0, last: '' } // record files that could not be written, in this process
let ownNotClosed: string | undefined // Why the plugin's own folder could not be closed to other users at the last state write (said in /fm-status)
let mainTurn: string | undefined
let dataDir: string | undefined
let token: string | undefined
// The process this module runs in, as the second gate will find it. 'none': this system gives no
// way to name a process (the token alone decides). 'unknown': the helper could not be run.
let launch: Launch | NoLaunch | undefined
// The system the helper runs on, by the helper's own word (its launch answer says how a process
// is named there: "windows", "proc" on Linux, "none" elsewhere). Not known until it has answered.
let helperSystem: 'windows' | 'other' | undefined
let launchTried = 0
let python = '' // the plugin's setting "python" as it is written: shown, and used in the repair step ('' while it is not set; v1.21 started 'python3' here)
// The program the plugin starts for its helper. Only a value that passed
// the plugin's rule for its setting in this very load (settlePython) is put here; '' until then, and
// then the plugin starts nothing. The setting's text above is kept apart from it.
let runPython = ''
let realPython = '' // the Python program that really ran the helper, as the helper named it
let otherPython = '' // the other name that Python has for itself, when it has two (a Python from the Microsoft Store, a virtual environment)
// Each command by itself. Up to v1.20 one flag stood for both: a release made and a
// status that failed were tried again together, the release a second time.
let hasRelease = false // /fm-release exists in this launch
let hasStatus = false // /fm-status exists in this launch
let hasReport = false // /fm-report exists in this launch
let hasOpen = false // /fm-open exists in this launch
let hasHelp = false // /fm-help exists in this launch (v1.24)
let offerShown = true // The plugin's option "offer", as this launch read it
let commandsTried = 0
let hasPause = false // the agent's two moves exist in this launch
let hasArchive = false
let toolsTried = 0
let toolFailures = 0
let commandFailures = 0
// The agent's two moves as this Claude Code's tool list had them when it was last read. A
// person's tool settings can leave one out (a --disallowedTools flag, a deny rule). undefined:
// not read yet. Only readOffered writes it, and only once its read has come back: a guard that
// is waiting meanwhile goes by the last reading, never by "not read".
let leftOut: string[] | undefined
let leftOutRead = 0
let toolsMade = 0 // how many times the moves were made in this load (a reading from before then that found one missing is not used)
let swept = false
let seq = 0

type Engine = EngineInterface

const iso = (ms: number) => new Date(ms).toISOString()
const okId = (id: unknown): id is string => typeof id === 'string' && /^[A-Za-z0-9_-]{1,128}$/.test(id)
// A release id as this plugin makes one: lowercase letters and digits. Checked before a release
// file is looked for, so that nothing a state file or a conversation row names can lead out of
// the releases folder.
const okRelease = (id: unknown): id is string => typeof id === 'string' && /^[a-z0-9]{8,40}$/.test(id)
const isStr = (x: unknown): x is string => typeof x === 'string'
const isObj = (x: unknown): x is Record<string, unknown> => x !== null && typeof x === 'object' && !Array.isArray(x)
const short = (err: unknown) => String(err).replace(/\s+/g, ' ').slice(0, 160)
const stateOf = (move: Move): StateName => (move === 'archive' ? 'ARCHIVED' : 'PAUSED')
const shown = (note: string) => (note.length > 600 ? `${note.slice(0, 600)} [... ${note.length} characters in all; the record has the whole note]` : note)
// Eight characters, a-z and 0-9, from the system's random source.
const rand = () => {
  const bytes = new Uint8Array(8)
  crypto.getRandomValues(bytes)
  return Array.from(bytes, b => (b % 36).toString(36)).join('')
}

// The same rule as the helper's: CLAUDE_CONFIG_DIR, else .claude under USERPROFILE (Windows sets
// it) or HOME. Paths are built with "/" throughout; Windows takes them.
async function configDir($: Engine): Promise<string> {
  const cfg = await $.env.get('CLAUDE_CONFIG_DIR')
  if (cfg) return cfg
  // The home folder as Claude Code takes it: USERPROFILE (then HOME) on Windows, HOME
  // elsewhere (a USERPROFILE set on Linux is not the home). With none of them, no folder: the same in fm.py.
  const home = (await onWindows($)) ? (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) : await $.env.get('HOME')
  if (!home) throw new Error('no config directory')
  return `${home}/.claude`
}

async function dir($: Engine): Promise<string> {
  if (!dataDir) dataDir = `${await configDir($)}/five-moves`
  return dataDir
}

// The plugin's own version, from its plugin.json (shown in /fm-status, and said once at
// the first start after an install or an update).
let pluginVersionRead: string | undefined
async function pluginVersion($: Engine): Promise<string> {
  if (pluginVersionRead) return pluginVersionRead
  try {
    const v: unknown = JSON.parse(await $.fs.read(`${$.plugin.root}/.claude-plugin/plugin.json`))
    if (isObj(v) && isStr(v.version)) pluginVersionRead = v.version
  } catch {
    // said as "not known"
  }
  return pluginVersionRead ?? 'not known'
}

// The build's own short identity (v1.23): the first 12 characters of a SHA-256 over the files that make the plugin
// what it is, each by its name and its own SHA-256, in this order. Not private: it is the same on every computer
// that has the same build. Two builds that were given one version by mistake are still told apart by it. The kit
// works it out the same way from the installed files (case I8).
export const BUILD_FILES = ['.claude-plugin/plugin.json', 'hooks/hooks.json', 'hooks/register.ts', 'hooks/fm.py', 'hooks/reading.py']
export async function buildIdOf(files: Array<[string, string]>): Promise<string> {
  let all = ''
  for (const [name, text] of files) all += `${name}\n${await sha256(text)}\n`
  return (await sha256(all)).slice(0, 12)
}
let buildRead: string | undefined
async function buildId($: Engine): Promise<string> {
  if (buildRead) return buildRead
  try {
    const files: Array<[string, string]> = []
    for (const name of BUILD_FILES) files.push([name, await $.fs.read(`${$.plugin.root}/${name}`)])
    buildRead = await buildIdOf(files)
  } catch {
    return 'not known'
  }
  return buildRead
}

// One short line the first time the plugin runs after an install or an
// update, and not again. Said only once the version is on file, so it is never said at every start.
async function firstRun($: Engine): Promise<boolean> {
  // Said only when both commands exist and the second gate can prove this launch (the caller has
  // checked the rest). Without them nothing is written, so the next usable start says it. Best
  // effort: two windows started at the same moment can both say it, and an unreadable manifest
  // writes nothing (the version must be known).
  if (!(hasRelease && hasStatus && hasHelp) || noProof() || !hasBothMoves()) return false
  // Wait for the install line's ownership note before announcing this version.
  if (pendingNote && !pendingNote.retire) return false
  try {
    const version = await pluginVersion($)
    const path = `${await dir($)}/seen-version.json`
    let seenBefore = ''
    try {
      const was: unknown = JSON.parse(await $.fs.read(path))
      if (isObj(was) && isStr(was.version)) seenBefore = was.version
    } catch {
      // not seen before
    }
    if (seenBefore === version || version === 'not known') return false
    // Shown first, then noted: a line that could not be shown is not used up.
    uiLog($, `Five Moves ${version} is ready. The agent can pause or archive this session. Type /${CMD_HELP} to see the commands.`)
    await $.fs.write(path, JSON.stringify({ v: 1, version, at: iso(await $.clock.now()) }) + '\n')
    return true
  } catch {
    // nothing is said; the next start tries again
    return false
  }
}

// A time a person reads, in the short status and in the answers shown
// at a move or a release: the local time and its zone where the module knows the zone, else UTC
// and said so. The exact stamp stays in details, in the files, and in every text stored in a
// conversation (the release line).
// A place on this computer as it is said to a
// person. On Windows the plugin's own folders are formed with "/" after Claude Code's config folder, and the
// helper's with "\\", so one place could be said with both kinds of slash; there it is said with backslashes
// throughout (a network place keeps its two leading ones). Only what is shown changes: the paths used for
// file calls, compared, saved, recorded or passed to the helper stay exactly as they are. Elsewhere the
// place is said as it is, byte for byte.
// A place is taken for a Windows one when this is Windows, or when it is shaped as one itself (a drive letter
// or two backslashes in front): a place never starts so elsewhere, and a sentence made before the system is
// decided says it the same way.
const WIN_PLACE = /^(?:[A-Za-z]:[\\/]|\\\\)/
const shownPlace = (p: string | undefined): string => (typeof p === 'string' && (isWin === true || WIN_PLACE.test(p)) ? p.replace(/\//g, '\\') : String(p))
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
// v1.24 (W4): in a plain form, "3:42 PM", with the day when it is not today ("8 Dec, 3:42 PM"); today is the day of
// `now` (Claude Code's clock as the module last read it) on the same clock. Where the module knows no zone, or the
// zone is UTC itself, the same form in UTC, said so ("3:42 PM UTC").
type Clock = { y: number; mo: number; d: number; h: number; mi: number }
function clockOf(d: Date, zone: string | undefined): Clock {
  if (!zone) return { y: d.getUTCFullYear(), mo: d.getUTCMonth(), d: d.getUTCDate(), h: d.getUTCHours(), mi: d.getUTCMinutes() }
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone: zone, year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', hourCycle: 'h23' }).formatToParts(d)
  const p = (k: string) => Number.parseInt(parts.find(x => x.type === k)?.value ?? '', 10)
  const c = { y: p('year'), mo: p('month') - 1, d: p('day'), h: p('hour') % 24, mi: p('minute') }
  if (Object.values(c).some(n => Number.isNaN(n)) || c.mo < 0 || c.mo > 11) throw new Error('no such time')
  return c
}
function plainTime(at: string | undefined, now = clockSeen): string {
  if (!at) return 'an unknown time'
  const d = new Date(at)
  if (Number.isNaN(d.getTime())) return at
  let zone: string | undefined
  try {
    const z = Intl.DateTimeFormat().resolvedOptions().timeZone
    if (z && !/^(Etc\/)?(UTC|GMT|Universal|Zulu)$/i.test(z)) zone = z
  } catch {
    // no zone known: UTC, said so
  }
  let c: Clock
  let today: Clock | undefined
  try {
    c = clockOf(d, zone)
    today = now > 0 ? clockOf(new Date(now), zone) : undefined
  } catch {
    zone = undefined
    c = clockOf(d, undefined)
    today = now > 0 ? clockOf(new Date(now), undefined) : undefined
  }
  const time = `${c.h % 12 === 0 ? 12 : c.h % 12}:${String(c.mi).padStart(2, '0')} ${c.h < 12 ? 'AM' : 'PM'}${zone ? '' : ' UTC'}`
  return today && today.y === c.y && today.mo === c.mo && today.d === c.d ? time : `${c.d} ${MONTHS[c.mo]}, ${time}`
}
// v1.24 (W5): the time of a hold in the stop line, which the person and the agent both read: UTC, said so, with its
// day ("15:42 UTC on 8 Dec"). Only from the plugin's own stamp (stampMs); fm.py's utc_words says it the same way.
function utcWords(at: string): string | undefined {
  const ms = stampMs(at)
  if (ms === undefined) return undefined
  const d = new Date(ms)
  const two = (n: number) => String(n).padStart(2, '0')
  return `${two(d.getUTCHours())}:${two(d.getUTCMinutes())} UTC on ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`
}

// v1.24 eighth pass (K1; NEW WORDS, FOR GRANT'S OK). Claude Code keeps the text that stops a turn (the PostToolBatch
// stop) and sends it with the NEXT request to the model, as a message of role "system" after the person's prompt
// (seen on 2.1.335 in the desktop app, and on 2.1.337 in its mode and in a terminal). While a session is held no request
// is sent at all, so the agent reads that text only after the hold has ended, and then it comes after the release
// note.
// v1.24 ninth pass (L1; NEW WORDS, FOR GRANT'S OK; they replace the eighth pass's dated frame, whose times cannot be
// relied on): the stop says what is always true when it is read. Both gates let a request to the model through only
// while the session is ACTIVE (the helper agent's included), so a stop read with a new request is a stop of a hold that
// has ended. The refusal itself is unchanged inside it. Every hold's stop has it (Pause, Archive, needs attention, a
// hold found as a line, a helper's move, a set-up fault); the stop of a guard that failed is not a hold, and has not.
export const STOP_NOTE = 'Note for the agent: Claude Code shows you this again with your next request. Five Moves lets a request through only while the session is ACTIVE, so if you are reading this with a new request, that hold has ended and you may answer. A new refusal applies to the action it names.'
export const stopRecord = (text: string): string => `Five Moves stopped this turn. It said:\n${text}\n${STOP_NOTE}`
// v1.24 ninth pass (M1). Where this module runs, the stop never reaches the model: Claude Code asks 'prompt.attachment'
// for the kept stop (type hook_stopped_continuation, origin a hook of PostToolBatch) before its row is stored, and the
// module recognizes the stop messages from its two gates after that lead-in. Seen on 2.1.335, 2.1.337 and 2.1.340,
// in the desktop app's mode and in a terminal: the next request then has no stop in it. The stop's own words are
// therefore Grant's approved ones again; stopRecord (L1's note) stays only as the helper's fallback where this module
// does not run (fm.py).
const STOP_LEAD = /^PostToolBatch hook stopped continuation: /
const STOP_FORMS = [
  /^Five Moves: (?:paused|archived)(?: at \d\d:\d\d UTC on \d{1,2} [A-Z][a-z]{2})?; this session takes no more work\./,
  /^Five Moves: this session is held \((?:PAUSED|ARCHIVED)\) because its conversation contains a Five Moves hold line\./,
  /^Five Moves: this session is still (?:paused|archived), so it takes no prompts or tool calls\./,
  /^Five Moves: this session needs attention: (?:its state is missing, damaged or uncertain|it has no saved state|the plugin could not make sure that its named rows are kept)/,
  /^Five Moves: its guard failed, so the turn stops here\./,
  /^Five Moves stopped this turn\. It said:\n/,
  /^Five Moves needs one start in a terminal first:/,
]
const emittedStops = new Set<string>()
function stopBatch(stopReason: string) {
  emittedStops.delete(stopReason)
  emittedStops.add(stopReason)
  if (emittedStops.size > 32) emittedStops.delete(emittedStops.values().next().value!)
  return { preventContinuation: true as const, stopReason }
}
export const isOwnStop = (e: { type?: unknown; text?: unknown; origin?: { kind?: unknown; event?: unknown } }): boolean => {
  if (e.type !== 'hook_stopped_continuation' || e.origin?.kind !== 'hook' || e.origin.event !== 'PostToolBatch' || typeof e.text !== 'string') return false
  const text = e.text.replace(STOP_LEAD, '')
  return emittedStops.has(text) || STOP_FORMS.some(form => form.test(text)) || text === noProof() || text === notReady(leftOut) || text === here(BAD_ID_TEXT)
    || text.startsWith('Five Moves: Pause and Archive are not both available to the agent in this launch (the plugin could not finish starting,')
}

// Claude Code puts the plugin's name ("five-moves:") before every line
// the plugin logs and before the line under the prompt, so those lines do not say "Five Moves:"
// again. Messages Claude Code shows without the name (a dropped prompt, a refusal, a command's
// answer) keep it.
const unnamed = (text: string) => text.replace(/^Five Moves: /, '')
// v1.24 eighth pass (K2), ninth pass (L5): where Claude Code said there is no terminal, the Claude desktop app draws only
// "Prompt blocked by a hook" for a dropped prompt (its reason behind "View details"). The reason is also said once by the
// plugin's own line, which the app draws; the guard's own failure too. In a terminal, and where the surface was not
// said, nothing changes. Returns the reason, for Claude Code's box.
function dropShown($: Engine, drop: string): string {
  if (surface === 'none') {
    try {
      uiLog($, drop)
    } catch {
      // the box still has it
    }
  }
  return drop
}
function uiLog($: Engine, text: string): void {
  $.ui.log(unnamed(oneLine(text))) // The notice line shows a line break as a mark
}

// v1.24, second pass (D5): words that are true where they are shown. Claude Code says at the session's start where it
// draws (session.start's `surface`: "terminal" under the terminal app; null for a -p run and for the SDK, which is how
// the Claude desktop app runs it). Where there is no terminal, the plugin does not name a terminal's keys or acts
// (Ctrl+U, /exit, /clear, "at the terminal"): each such phrase below is said in words that are true everywhere. In the
// terminal every word stays as it was. Not told (no session start seen, or a start that does not say): the terminal's
// words, as before. fm.py says its words the same way, by the same list (NO_TERMINAL_WORDS there; kit/agree.py
// checks that the two lists are the same), when this module's mark says there is no terminal.
let surface: 'terminal' | 'none' | undefined
const atTerminal = () => surface !== 'none'
// v1.24, third pass (E1, E2): a command typed as text (the whole message one of the six forms) is answered by this
// module only where Claude Code did not say the session draws in a terminal (no terminal, or the surface not said).
// In a terminal nothing changes: such text is an ordinary prompt, as before. This is a fact of its own, apart
// from whether Claude Code made the commands: the running mark carries it ("typed"), and the words that name the
// way on use it, so that a session whose /fm-release could not be made is still told the way that works here.
const typedHere = () => surface !== 'terminal'
// Each pair: the terminal's words, and the words said where there is no terminal. Applied in this order, each to
// every place it stands. Longer phrases first, so that a shorter one does not take a part of them.
export const NO_TERMINAL_WORDS: Array<[string, string]> = [
  ["clear the box first (for example with Ctrl+U)", "clear the message box first"],
  ["clear the box (for example with Ctrl+U)", "clear the message box"],
  ["clear the box (Ctrl+U)", "clear the message box"],
  ["Leave with /exit and start Claude Code again in the terminal;", "Close this conversation and start a new one;"],
  ["Leave with /exit and start Claude Code again", "Close this conversation and start a new one"],
  ["leave with /exit and start Claude Code again", "close this conversation and start a new one"],
  ["Leave with /exit, then", "Close this conversation, then"],
  ["leave with /exit, and", "close this conversation, and"],
  ["To leave instead: /exit.", "To leave instead: close this conversation."],
  ["To leave: /exit.", "To leave: close this conversation."],
  ["The way out is /exit.", "The way out is to close this conversation."],
  ["and /exit the way out.", "and closing this conversation the way out."],
  ["/exit to leave", "close this conversation to leave"],
  ["Type /clear for a new session, or /fm-release to reopen this one.", "Start a new conversation, or type /fm-release to reopen this one."],
  ["or /clear for a new one.", "or start a new conversation."],
  ["The person can type /clear for a new session, or reopen this one", "The person can start a new conversation, or reopen this one"],
  ["/clear for a new session, or /fm-release to reopen", "Start a new conversation, or type /fm-release to reopen"],
]
// v1.24 fifth pass (G4): the descriptions of the commands and of the two tools are made once and kept across starts,
// so their words are the same on every surface ("in the message box"), and the four pairs that said them are gone.
// v1.24 fourth pass (F3): the words are chosen where a sentence is made, never in a finished text. here() is for the
// plugin's own prose only (a text with nothing put into it); a sentence that puts in a value (an agent's note, a path,
// an error's text, a command to copy, or a sentence already said) is made with told``, which says each piece of the
// prose here and only then puts the values in, byte for byte. No text is changed after it is made.
export function here(text: string, terminal = atTerminal()): string {
  if (terminal) return text
  let t = text
  for (const [was, now] of NO_TERMINAL_WORDS) t = t.split(was).join(now)
  return t
}
// One of the plugin's own words put into a sentence of told`` (a command's name, a sentence of its own words that
// has not been said yet): said together with the prose around it, so that a phrase that runs across it is found.
class Own {
  constructor(readonly text: string) {}
}
export const own = (text: string): Own => new Own(text)
// A sentence of the plugin, said where it is shown: the template's text and each own(...) are its words; every other
// value put in is shown as it is. `terminal` as for here().
export function sayFor(terminal: boolean, parts: readonly string[], values: readonly unknown[]): string {
  let out = ''
  let prose = parts[0] ?? ''
  values.forEach((v, i) => {
    if (v instanceof Own) prose += v.text + (parts[i + 1] ?? '')
    else {
      out += here(prose, terminal) + String(v)
      prose = parts[i + 1] ?? ''
    }
  })
  return out + here(prose, terminal)
}
export const told = (parts: TemplateStringsArray, ...values: unknown[]): string => sayFor(atTerminal(), parts, values)
// For the offline tests: the words of a launch with no terminal, then the terminal's again.
export function surfaceForTest(s: 'terminal' | 'none' | undefined): void {
  surface = s
}

// The plugin's one helper program, for what a mod cannot do itself: name a process, replace a
// file under a lock, copy and compare files. Started directly (no shell), with one JSON object
// on its standard input, and it answers with one JSON object. The second gate is the same
// program, started by Claude Code as a hook.
async function helper<T>($: Engine, op: string, input: unknown, timeoutMs: number, program = runPython, cwd?: string): Promise<T> {
  if (!program) throw new Error('no Python passed the plugin\'s check in this start')
  const r = await $.process.run([program, '-I', `${$.plugin.root}/hooks/fm.py`, op], { stdin: JSON.stringify(input), timeoutMs, cwd: cwd || $.plugin.root }) // always from the plugin's own folder: the session's may be gone
  if (r.exitCode !== 0) throw new Error(`the plugin's helper program failed (${short(r.stderr) || `exit ${r.exitCode}`})`)
  return JSON.parse(r.stdout) as T
}

async function sha256(text: string): Promise<string> {
  const sum = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text))
  return Array.from(new Uint8Array(sum), b => b.toString(16).padStart(2, '0')).join('')
}

// Which process this module runs in, found the way the second gate will find it: the helper is
// started as a child of this process and names its parent. Asked twice: when Claude Code starts
// Python directly, both answers name this one process. When they differ, something sits in
// between (a wrapper script that runs Python as its own child, py.exe, a virtual environment's
// starter), the second gate could never find this process, and the person is told which Python
// program to name instead.
// During the search (`ctx` given) both calls run from the plugin's own
// folder and within what is left of the search's one time limit.
let lastLaunchPython = '' // the program the last launch answer named (a starter's real program)
async function whoAmI($: Engine, program = runPython, quiet = false, ctx?: PyCtx): Promise<Launch | NoLaunch> {
  type Answer = { proof?: unknown; pid?: unknown; start?: unknown; exe?: unknown; python?: unknown; executable?: unknown; where?: unknown }
  const bound = async () => {
    if (!ctx) return 5000
    const left = ctx.deadline - (await $.clock.now())
    if (left <= 0) throw new Error('the search ran out of time')
    return Math.min(5000, left)
  }
  const cwd = $.plugin.root // From the plugin's own folder, never the session's
  try {
    const j = await helper<Answer>($, 'launch', {}, await bound(), program, cwd)
    if (!quiet) {
      if (typeof j.python === 'string') realPython = j.python
      if (typeof j.proof === 'string') helperSystem = j.proof === 'windows' ? 'windows' : 'other'
            otherPython = typeof j.executable === 'string' && j.executable !== '' && j.executable !== realPython ? j.executable : ''
    }
    if (j.proof === 'none') return 'none'
    lastLaunchPython = typeof j.python === 'string' ? j.python : ''
    if (typeof j.proof === 'string' && typeof j.pid === 'number' && typeof j.start === 'string') {
      const again = await helper<Answer>($, 'launch', {}, await bound(), program, cwd)
      if (again.pid !== j.pid || again.start !== j.start) return 'indirect'
      return { proof: j.proof, pid: j.pid, start: j.start, exe: typeof j.exe === 'string' ? j.exe : '', where: typeof j.where === 'string' ? j.where : '' }
    }
  } catch {
    // no such Python, or an answer that is not the expected one (or no time left in the search)
  }
  return 'unknown'
}

// Why this launch cannot work, when its second gate could never pass: said by this module first,
// with what the person can do about it. In the same voice, with one
// step, as the Python messages below.
function noProof(): string | undefined {
  if (pythonIssue) return pythonIssue()
  if (!runPython) return here(pythonSettled ? PY_UNCHECKED : PY_WAITING) // No program passed in this load, so none is started; Before the start, it has not been checked yet
  if (launch === 'indirect') return indirectText(python, realPython)
  if (launch === 'unknown') return unknownText(python)
  return undefined
}
const indirectText = (value: string, real: string, win = isWin === true) =>
  `Five Moves: the Python in its settings (${value}) is a starter or a wrapper, not the Python program itself, so Claude Code refuses every prompt for now. ${real && real !== value ? setStep(pluginRoot, real, true, win) : `Find the Python program itself, then ${setByHandStep(win)}.`}`
const unknownText = (value: string) =>
  told`Five Moves cannot start its helper with the Python in its settings (${value}), so Claude Code refuses every prompt for now. Leave with /exit and start Claude Code again in the terminal; if this comes back, repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).`
// Every form of the main part's words for a Python set-up that is not right,
// built by the very functions that say them, for the test that hands each to the second gate in a
// mark. `root`: where the plugin lies (an install from a marketplace gives the repair command).
export function setupWordsForTest(root: string, win: boolean): Array<{ kind: string; text: string }> {
  pluginRoot = root
  const v = win ? 'C:\\Py\\python.exe' : '/opt/py/bin/python3'
  const long = win ? `C:\\${'d'.repeat(200)}\\${'e'.repeat(3000)}\\python.exe` : `/${'d'.repeat(200)}/${'e'.repeat(3000)}/python3`
  const other = win ? 'C:\\Python312\\python.exe' : '/usr/bin/python3'
  const kinds: PyFail['kind'][] = ['name', 'foreign', 'network', 'extended', 'missing', 'unseen', 'notfile', 'place', 'inside', 'start', 'old', 'starter', 'self-check', 'time', 'apple']
  const fail = (kind: PyFail['kind']): PyFail => ({ kind, why: `a reason of kind ${kind}`, version: kind === 'old' ? '3.9.18' : undefined, real: kind === 'starter' ? other : undefined })
  const look = (fails: PyFail[], inside: string[] = []): PyLook => ({ tried: [], fails, inside })
  const out: Array<{ kind: string; text: string }> = []
  for (const k of kinds) {
    const val = k === 'name' ? 'python3' : k === 'foreign' ? (win ? '/usr/bin/python3' : 'C:\\Python313\\python.exe') : v
    out.push({ kind: `set value: ${k}`, text: setValueFails(val, fail(k), undefined, win) })
    out.push({ kind: `set value: ${k}, another Python found`, text: setValueFails(val, fail(k), other, win) })
  }
  out.push({ kind: 'set value: missing, the search for another ran out of time', text: setValueFails(v, fail('missing'), undefined, win, true) })
  out.push({ kind: 'set value: a very long path', text: setValueFails(long, fail('missing'), undefined, win) })
  out.push({ kind: 'set value: a path with quotes and a backslash, another found', text: setValueFails(v, fail('old'), win ? 'C:\\Py "3"\\python.exe' : "/opt/it's\\py/python3", win) })
  out.push({ kind: 'none found: time', text: noneFound(look([fail('time')]), win) })
  out.push({ kind: 'none found: place', text: noneFound(look([fail('place')]), win) })
  out.push({ kind: 'none found: only inside', text: noneFound(look([fail('inside')], [v]), win) })
  out.push({ kind: 'none found: only old', text: noneFound(look([fail('old')]), win) })
  out.push({ kind: 'none found: none', text: noneFound(look([fail('start')]), win) })
  out.push({ kind: 'found value gone', text: foundGone(v, fail('missing'), look([]), win) })
  out.push({ kind: 'given value gone (the install line gave it)', text: foundGone(v, fail('missing'), look([]), win, true) })
  out.push({ kind: 'not checked yet (before the start)', text: PY_WAITING })
  out.push({ kind: 'not checked', text: PY_UNCHECKED })
  out.push({ kind: 'no proof: a starter', text: indirectText(v, other, win) })
  out.push({ kind: 'no proof: a starter, real program unknown', text: indirectText(v, '', win) })
  out.push({ kind: 'no proof: the helper does not start', text: unknownText(v) })
  out.push({ kind: 'save failed: Claude Code did not save it', text: saveFailed(other, 'a trusted source owns this row', true, root, win) })
  out.push({ kind: 'save failed: a run with no terminal', text: saveFailed(other, 'a run with no terminal (claude -p) cannot save a setting', false, root, win) })
  out.push({ kind: 'changed while looking', text: changedMeanwhile(v) })
  return out
}

// ---- v1.22: Python found by itself (the helper stays; the person never sets
// its path by hand in the ordinary case).
//
// When the plugin's "python" setting is not set, the start of an interactive session looks for
// Python 3, checks it, and saves the setting with $.config.set. Claude Code then loads this module
// again with the setting (it prints "options changed — reloaded"), and its command hooks (the
// second gate) use it from that moment, so the first prompt of the same launch works (tried on
// 2.1.336). Until a setting is saved and usable, everything stays refused, by both guards alike.
//
// The plugin's rule for its setting, the same for a value it finds and for a value already set,
// at every start:
//   - the name is a full path, and the file is there;
//   - neither that path nor where it really lands (links and folder aliases resolved, without
//     starting it) lies inside the folder the session is open in, also resolved. That folder is the
//     project being worked on: the agent and the project's own files can put a program there, and
//     the second gate must not be a program the session itself can write. (When the session is open
//     in the home folder itself, or above it, this test is not made: every install of the person's
//     lies there.) The rule holds whoever chose the value: a Python the person set inside the
//     session's folder is not used there either, and the person is told so;
//   - only then is it started, by that full path, from the plugin's own folder: Python 3.10 or
//     later, the helper's self-check passes (fm.py check), Python names that very file as the
//     program that runs (resolved; for a Python outside any virtual environment its other name
//     counts too: a Microsoft Store Python's base may not start while that name does), and two
//     launch answers through it name the same parent (no starter or wrapper in between; macOS,
//     where no process can be named, gives one answer and this part is skipped).
// Which one, when there are several: the first that passes, in this order. On a Mac: see MAC_PLACES (Apple's
// /usr/bin/python3 never). On Linux:
// python3 as the system's PATH finds it (each folder of PATH in turn, a file inside the session's
// folder passed over and never started), then /usr/bin/python3, /usr/local/bin/python3,
// /opt/homebrew/bin/python3, /opt/local/bin/python3, then python as PATH finds it. Windows
// (run on one laptop, 2026-12-05, where python.org's Python 3.13 was found; the Store's Python and the
// other folders are written, not run there): the py launcher (py.exe as PATH finds it, or in the Windows
// folder) asked for its newest Python 3 (py -3), then python and python3 as PATH finds them, then
// python.org's own folders (Python3* under %LOCALAPPDATA%\Programs\Python, %ProgramFiles%,
// %ProgramFiles(x86)% and C:\), newest first across all of them. Each found file is started (by
// its full path) only to ask for both its names, and each name is then checked as above. The
// whole search stops after PY_BOUND_MS.
// A value the person set is never replaced: when it does not pass, the person is told, with the
// one step. A value this plugin found itself and saved (python-found.json says which, written only
// once the save is confirmed) is looked for again when it no longer passes, and the new one is
// saved and said. When the setting differs from that note, the person has changed it: the note is
// retired, so a later return to the same path counts as the person's.
// rc3 (install line, second step): a value that is there before any start of the plugin with this config folder (no
// python-found.json at all, and no seen-version.json; the front page's install line gives such a value), is noted as
// the plugin's own at the first start where it passes, and from then on is treated as a found one. A note once retired
// is never written again for the value then set, and a value set by hand under an earlier version stays the person's.
const PY_MIN = [3, 10]
const PY_KEY = 'five-moves.python'
const PY_BOUND_MS = 20000 // the whole search, at most; each start of a program at most PY_CALL_MS
const PY_CALL_MS = 4000
// given: there before the plugin's first start (the install line gives it), and taken as the plugin's own then
let pythonFrom: 'set' | 'found' | 'given' | undefined // where the value in use came from: the person (or v1.21), or this plugin
let pythonFoundAt: string | undefined // when this plugin found and saved it
// v1.24 fourth pass (F3): kept as the making of the words, not the words, so that they are said where they are shown
// (a start that says another surface is said in its words).
let pythonIssue: (() => string) | undefined // why this launch has no Python it can use, in the plugin's own words; undefined: it has one
let pythonHandedOver = false // this module saved a found setting (Claude Code then loads the module again)
let pythonTried: string[] = [] // what the last search tried, for /fm-status details
// Where a set value failed and the search found another, which one it found first and
// how it was asked (on Windows the py launcher comes first), for /fm-status details.
let pythonFoundFirst = ''
// v1.24 fifth pass (G5): what the last check of Python found, as facts: /fm-status details and /fm-report say their
// lines from these, never from the wording of a message. set: a value was set; setPassed: it passed the plugin's check;
// found: another was found by the search and passed; saved: what became of saving it ('yes', 'no', or 'kept-person':
// the value is the person's, and the plugin does not replace it); noTerminal: the save could not be made for want of a
// terminal; saveWhy: why it was not saved otherwise; error: the check itself failed.
// changed (sixth pass, H5): the setting was changed while the plugin looked, and is now this (a path, 'empty', or
// 'not shown'); the found Python was not saved over it.
type PyCheck = { set?: boolean; setPassed?: boolean; found?: boolean; saved?: 'yes' | 'no' | 'kept-person'; noTerminal?: boolean; saveWhy?: string; error?: boolean; changed?: { how: 'set' | 'empty' | 'not shown'; now?: string } } // changed (seventh pass, J5): the outcome apart from the value
let pyCheck: PyCheck = {}
// v1.24 fifth pass (G4): a save owed because the start had no terminal; a later start in a terminal in the same
// module checks again, and saves.
let saveOwed = false
const pyVersions = new Map<string, string>() // The version each checked program gave
let pluginRoot = ''
// Whether this is Windows, by one decision used everywhere. Before it was
// the environment's OS setting alone; a Windows started with a cut-down environment was then taken for
// Linux (the first Windows run of v1.22: every prompt refused, a full C:\ path called "a name"), and a
// Linux with OS=Windows_NT exported for Windows. The signs, surest first: the helper's own word (its
// os.name, from the launch answer); the shape of the session's folder (a drive letter or two
// backslashes, or a leading "/"); the shape of the plugin's own folder; and only where none of these
// says anything, the OS setting.
let isWin: boolean | undefined // the last decision (for the callers that cannot wait for one)
// (a path beginning // says nothing: a network path on Windows, a path on Linux)
const shapeSays = (p: unknown): boolean | undefined =>
  typeof p !== 'string' || p === '' || p.startsWith('//') ? undefined : /^(?:[A-Za-z]:[\\/]|\\\\)/.test(p) ? true : p.startsWith('/') ? false : undefined
export function systemFrom(signs: { helper?: 'windows' | 'other'; cwd?: unknown; root?: unknown; os?: unknown }): { win: boolean; by: 'helper' | 'folder' | 'plugin folder' | 'OS setting' } {
  if (signs.helper) return { win: signs.helper === 'windows', by: 'helper' }
  const byCwd = shapeSays(signs.cwd)
  if (byCwd !== undefined) return { win: byCwd, by: 'folder' }
  const byRoot = shapeSays(signs.root)
  if (byRoot !== undefined) return { win: byRoot, by: 'plugin folder' }
  return { win: signs.os === 'Windows_NT', by: 'OS setting' }
}
async function onWindows($: Engine, cwd?: string): Promise<boolean> {
  const here = helperSystem ? undefined : cwd || (await $.session.cwd().catch(() => undefined))
  const os = helperSystem ? undefined : await $.env.get('OS').catch(() => undefined)
  isWin = systemFrom({ helper: helperSystem, cwd: here, root: $.plugin.root, os }).win
  return isWin
}
const normPath = (p: string, win: boolean) => {
  const t = (win ? p.replace(/\\/g, '/') : p).replace(/\/+$/, '')
  return win ? t.toLowerCase() : t
}
const isAbsolute = (p: string, win: boolean) => (win ? /^[A-Za-z]:[\\/]/.test(p) || /^\\\\/.test(p) : p.startsWith('/'))
// A folder that is the root of the file system ("/") holds every full path;
// Earlier builds took it for none.
const within = (p: string, folder: string, win: boolean) => {
  const a = normPath(p, win)
  const b = normPath(folder, win)
  if (b === '') return !win && folder.startsWith('/') && a.startsWith('/')
  return a === b || a.startsWith(`${b}/`)
}
// The plugin's id as `claude plugin` names it, when it can be read from where Claude Code put the
// plugin (an install from a marketplace lies in .../plugins/cache/<marketplace>/five-moves/<version>).
function pluginId(root: string): string | undefined {
  const m = /[\\/]plugins[\\/]cache[\\/]([^\\/]+)[\\/]five-moves[\\/]/.exec(`${root}/`)
  return m ? `five-moves@${m[1]}` : undefined
}
// v1.24 eighth pass (K3): a marketplace whose source is a folder (`claude plugin marketplace add <folder>`) is not
// copied into the plugin cache: Claude Code loads the plugin from that folder itself (seen on 2.1.335). It is known by
// Claude Code's own list of marketplaces: a "directory" source whose folder holds this plugin's folder.
export function inFolderMarketplace(pluginRoot: string, known: unknown): boolean {
  if (!isObj(known)) return false
  const root = pluginRoot.replace(/[\\/]+$/, '')
  return Object.values(known).some(m => {
    const src = isObj(m) && isObj(m.source) ? m.source : undefined
    const at = src && src.source === 'directory' && isStr(src.path) ? src.path.replace(/[\\/]+$/, '') : undefined
    return at !== undefined && at !== '' && (root === at || root.startsWith(`${at}/`) || root.startsWith(`${at}\\`))
  })
}
async function fromFolderMarketplace($: Engine): Promise<boolean> {
  try {
    return inFolderMarketplace($.plugin.root, JSON.parse(await $.fs.read(`${await configDir($)}/plugins/known_marketplaces.json`)))
  } catch {
    return false
  }
}
// A command the person pastes must do what it says in their shell. A
// value of plain characters goes into one line, quoted for the shell (POSIX: single quotes; Windows:
// double quotes, which Command Prompt and PowerShell both take when nothing in them is special). Any
// other value is given as data to paste into `claude plugin configure ... --values-stdin`, which reads
// JSON and no shell. On Linux and macOS a backslash is special to the shell, so
// a value with one is quoted there (single quotes keep it as it is).
// A character goes unquoted only where the shell the line is pasted into reads it as
// written. Windows: not the comma (PowerShell makes a list there; cmd splits there for a .cmd starter);
// the tilde stays (short names such as PROGRA~1). Linux and macOS: not the tilde (bash expands it after
// the = or a : of such a word); the comma stays. Everything else in these sets is plain in all of them.
const PLAIN_WIN = /^[A-Za-z0-9_./:\\@+=~-]+$/
const PLAIN_POSIX = /^[A-Za-z0-9_./:@+,=-]+$/
const QUOTABLE = /^[A-Za-z0-9_./:\\@+,=~() -]+$/
export function configLine(id: string, value: string, win: boolean): string | undefined {
  if ((win ? PLAIN_WIN : PLAIN_POSIX).test(value)) return `claude plugin install ${id} --config python=${value}`
  if (!QUOTABLE.test(value)) return undefined
  return win ? `claude plugin install ${id} --config "python=${value}"` : `claude plugin install ${id} --config 'python=${value}'`
}
// A printed command stands alone on its line. Whatever follows a text whose last line
// is such a command goes on a line of its own, so a person who copies the line copies the command
// only. `more` is passed as the callers pass it (with its leading space or line break).
const COMMAND_LINE = /^(?:claude plugin (?:install|configure) \S.*|\{"python":.*\}) ?$/
export function afterCmd(text: string, more: string): string {
  if (more === '' || !COMMAND_LINE.test(text.slice(text.lastIndexOf('\n') + 1))) return text + more
  // (a space before the line break: in a claude -p run Claude Code shows a refused prompt's line breaks
  // as one replacement mark, and the space keeps the command apart from what follows there too)
  return `${text} \n${more.replace(/^[ \n]+/, '')}`
}
// Claude Code 2.1.336 shows a line break as the mark U+FFFD in three of the places the
// plugin's words reach the person: the notice line ($.ui.log, and the line under the prompt), a dropped
// prompt, and a delivery turned away (and in a claude -p run's answer, which is a dropped prompt's text).
// There the words have no line break: the sentences follow each other with a space. A printed command is
// the last thing there: what followed it goes before the sentence that asks for it. The longer way (paste a
// line into `claude plugin configure ... --values-stdin`) cannot stand on one line: there /fm-status is
// named, which shows it with its line breaks. The other places keep their line breaks and their words.
// The lead-ins are the plugin's own two, matched whole (an earlier " In " on the same
// line, in a path, is not one). A command line counts only after one of them, and the last such line is
// the plugin's: a line in the agent's note that looks like a command is not moved or taken for it.
const STDIN_STEP = /(?:^|\s)In (a terminal(?: \(Command Prompt or PowerShell\))?), run this command:$/
const ONCE_STEP = /(?:^|\s)Run this once in a terminal(?: \(Command Prompt or PowerShell\))?, then start Claude Code again:$/
// Every line break a one-line place could show as a mark, not only \n (a carriage return in a note).
const BREAKS = /\r\n|[\r\v\f\u0085\u2028\u2029]/g
// v1.24 fifth pass (G1): only a step the plugin itself made is laid out as one: the set-up words of this launch
// (`step`, noProof()), found whole in the text, at their last place. A note, a saved fault or anything else that
// quotes a lead-in and a command line is flattened plainly, and a step whose closing line is not there is not laid
// out at all, so nothing is ever dropped.
export function oneLine(text: string, canShow = canStatus(), step = noProof()): string {
  const flat = text.replace(BREAKS, '\n')
  let lines = flat.split('\n').map(l => l.replace(/ +$/, ''))
  const own = step ? step.replace(BREAKS, '\n') : ''
  const from = own ? flat.lastIndexOf(own) : -1
  const lo = from < 0 ? -1 : flat.slice(0, from).split('\n').length - 1 // the line the plugin's step words begin on
  const hi = from < 0 ? -1 : lo + own.split('\n').length - 1 // and end on
  let at = -1
  for (const [i, l] of lines.entries()) if (i > lo && i <= hi && COMMAND_LINE.test(l) && (ONCE_STEP.test(lines[i - 1] ?? '') || STDIN_STEP.test(lines[i - 1] ?? ''))) at = i
  if (at > 0 && STDIN_STEP.test(lines[at - 1] ?? '') && /--values-stdin$/.test(lines[at] ?? '') && !lines.some((l, i) => i > at && i <= hi && l.startsWith('Then start Claude Code again.'))) at = -1
  if (at > 0) {
    const lead = lines[at - 1] ?? ''
    const cmd = lines[at] ?? ''
    const stdin = lead.match(STDIN_STEP)
    if (stdin && /--values-stdin$/.test(cmd)) {
      const end = lines.findIndex((l, i) => i > at && i <= hi && l.startsWith('Then start Claude Code again.'))
      // Without /fm-status: the real command (the installed id) and the line to paste, valid JSON, last.
      const json = lines[at + 2] ?? ''
      const eof = /\((Ctrl\+[^)]*)\)/.exec(lines[at + 3] ?? '')?.[1] ?? 'Ctrl+D'
      const say = canShow
        ? `/${CMD_STATUS} shows the command to run in ${stdin[1]} and the line to paste into it, each on a line of its own; then start Claude Code again.`
        : `In ${stdin[1]}, run ${cmd}. Then paste the line that ends this message, press Enter, end the input (${eof}), and start Claude Code again. The line:`
      const rest = end < 0 ? [] : [(lines[end] ?? '').slice('Then start Claude Code again.'.length), ...lines.slice(end + 1)]
      lines = canShow ? [...lines.slice(0, at - 1), lead.slice(0, stdin.index ?? 0), say, ...rest] : [...lines.slice(0, at - 1), lead.slice(0, stdin.index ?? 0), ...rest, say, json]
    } else {
      const ask = lead.lastIndexOf('Run this once in ')
      const body = ask > 0 ? lead.slice(0, ask) : ask === 0 ? '' : lead
      lines = [...lines.slice(0, at - 1), body, ...lines.slice(at + 1), ask >= 0 ? lead.slice(ask) : '', cmd]
    }
  }
  return lines.map(l => l.trim()).filter(l => l !== '').join(' ')
}
// Where a copy with no marketplace keeps its setting (as the kit sets it).
const LOCAL_SETTING = 'for a copy loaded with --plugin-dir: in Claude Code\'s settings.json, under pluginConfigs, "five-moves@inline", options, python'
// Where the printed command is typed.
const TERMINAL = (win: boolean) => (win ? 'a terminal (Command Prompt or PowerShell)' : 'a terminal')
function setStep(root: string, value: string, byPerson = false, win = isWin === true): string {
  const id = pluginId(root)
  if (id) {
    const line = configLine(id, value, win)
    if (line) return `Run this once in ${TERMINAL(win)}, then start Claude Code again:\n${line}`
    return `In ${TERMINAL(win)}, run this command:\nclaude plugin configure ${id} --values-stdin\nthen paste this line and press Enter:\n${JSON.stringify({ python: value })}\nthen end the input (${win ? 'Ctrl+Z, then Enter' : 'Ctrl+D'}).\nThen start Claude Code again.`
  }
  return byPerson
    ? `Change the plugin's "Python 3 program" setting to ${value} (${LOCAL_SETTING}), then start Claude Code again.`
    : 'Start Claude Code once in the terminal without -p: Five Moves then finds Python and saves the setting itself.'
}
// The step where the person must name a Python themselves: the command is a
// pattern, and says what goes in its place.
function setByHandStep(win: boolean): string {
  const id = pluginId(pluginRoot)
  return `set "Python 3 program" to its full path${!id ? ` (${LOCAL_SETTING})` : ''}${id ? ` (in ${TERMINAL(win)}: claude plugin install ${id} --config python=PATH, with PATH replaced by that full path${win ? ', and the whole "python=PATH" in double quotes if the path holds a space' : ", and the whole 'python=PATH' in single quotes if the path holds a space or a backslash"})` : ''}, and start Claude Code again`
}
const installStep = (win: boolean) =>
  win
    ? 'Install Python 3 from python.org (3.10 or later), then start Claude Code again.'
    : "Install Python 3 (3.10 or later; from python.org or your system's package manager), then start Claude Code again."
type PyAnswer = { ok?: unknown; python?: unknown; version?: unknown; executable?: unknown; base?: unknown; venv?: unknown }
type PyCtx = { win: boolean; folders: string[]; exempt: boolean; deadline: number; cwd: string; unresolved: boolean }
type PyFail = { kind: 'name' | 'foreign' | 'network' | 'extended' | 'missing' | 'unseen' | 'notfile' | 'place' | 'inside' | 'start' | 'old' | 'starter' | 'self-check' | 'time' | 'apple'; why: string; version?: string; real?: string }
// Where a path really lands (links and folder aliases resolved), without starting anything.
// A file whose place could not be looked at (the system or a hook refused the look)
// is said as that (`unseen`), not as a file that is not there.
async function landsAt($: Engine, p: string): Promise<{ real?: string; kind?: string; unseen?: string }> {
  try {
    const s = (await $.fs.stat(p, { resolve: true })) as { realPath?: string; kind?: string }
    return { real: typeof s.realPath === 'string' ? s.realPath : undefined, kind: s.kind }
  } catch (err) {
    const why = short(err instanceof Error ? err.message : err)
    return /EACCES|EPERM|denied|refused|not allowed/i.test(why) ? { unseen: why } : {} // a refusal; anything else: not there
  }
}
async function pyContext($: Engine, cwd: string): Promise<PyCtx> {
  const win = await onWindows($, cwd)
  // On Windows USERPROFILE, then HOME, as for the plugin's own folder (above).
  const home = ((win ? ((await $.env.get('USERPROFILE').catch(() => undefined)) || (await $.env.get('HOME').catch(() => undefined))) : await $.env.get('HOME').catch(() => undefined)) ?? '').trim()
  // A session folder whose real place cannot be found is said as that.
  const cwdAt = cwd ? (await landsAt($, cwd)).real : undefined
  const cwdReal = cwdAt ?? cwd
  const homeReal = home ? ((await landsAt($, home)).real ?? home) : ''
  const exempt = home !== '' && (within(home, cwd, win) || within(homeReal, cwdReal, win))
  return { win, folders: [...new Set([cwd, cwdReal].filter(x => x !== ''))], exempt, deadline: (await $.clock.now()) + PY_BOUND_MS, cwd, unresolved: cwdAt === undefined }
}
const insideSession = (ctx: PyCtx, ...paths: string[]) => !ctx.exempt && paths.some(p => ctx.folders.some(f => within(p, f, ctx.win)))
const sameFile = (a: string, b: string, win: boolean) => a !== '' && normPath(a, win) === normPath(b, win)
// One start of a found program, from the plugin's own folder (never the session's), bounded.
async function askPython($: Engine, ctx: PyCtx, argv: string[]): Promise<PyAnswer> {
  if (await isAppleShim($, argv[0] ?? '')) throw new Error(APPLE_SHIM_WHY)
  const left = ctx.deadline - (await $.clock.now())
  if (left <= 0) throw new Error('the search ran out of time')
  const r = await $.process.run([...argv, '-I', `${$.plugin.root}/hooks/fm.py`, 'check'], { stdin: '{}', timeoutMs: Math.min(PY_CALL_MS, left), cwd: $.plugin.root })
  if (r.exitCode !== 0) throw new Error(`exit ${r.exitCode}`)
  return JSON.parse(r.stdout) as PyAnswer
}
// Whether this program passes the plugin's rule for its setting (above). Undefined: it passes.
async function pythonFails($: Engine, program: string, ctx: PyCtx): Promise<PyFail | undefined> {
  const win = ctx.win
  // On Windows two slashes or backslashes begin a network path (//server/share as
  // well as \\server\share), not a path for Linux; \\?\ and \\.\ begin Windows' long-path and device
  // forms. Each is said as what it is. Claude Code's file calls take none of them, so none is checked.
  if (win && /^[\\/]{2}[?.][\\/]/.test(program)) return { kind: 'extended', why: "Windows' long-path or device form" }
  if (win && /^[\\/]{2}/.test(program)) return { kind: 'network', why: 'a network path' }
  // A full path shaped for the other system is said as that, never as "a name".
  if (!isAbsolute(program, win) && isAbsolute(program, !win)) return { kind: 'foreign', why: win ? 'a path for Linux or macOS, not for Windows' : 'a path for Windows, not for this system' }
  if (!isAbsolute(program, win)) return { kind: 'name', why: 'a name, not a full path' }
  // Claude Code's file calls refuse a network location, so a Windows network
  // path is said as that, not as a file that is not there.
  const at = await landsAt($, program)
  if (!at.real && at.unseen) return { kind: 'unseen', why: `its place could not be looked at (${at.unseen})` }
  if (!at.real) return { kind: 'missing', why: 'no such file' }
  if (at.kind !== undefined && at.kind !== 'file') return { kind: 'notfile', why: `not a file (${at.kind})` }
  if (await isAppleShim($, program)) return { kind: 'apple', why: APPLE_SHIM_WHY }
  if (insideSession(ctx, program, at.real)) return { kind: 'inside', why: 'inside the folder the session is open in' }
  if (ctx.unresolved) return { kind: 'place', why: 'the folder the session is open in could not be checked' }
  let c: PyAnswer
  try {
    c = await askPython($, ctx, [program])
  } catch (err) {
    return { kind: (await $.clock.now()) >= ctx.deadline ? 'time' : 'start', why: `it does not start the helper (${short(err instanceof Error ? err.message : err)})` }
  }
  const version = typeof c.version === 'string' ? c.version : String(c.version)
  if (/^\d+\.\d+(?:\.\d+)?[a-z0-9]*$/i.test(version)) pyVersions.set(program, version) // For /fm-report
  if (!atLeast(version, PY_MIN)) return { kind: 'old', why: `Python ${version} is older than 3.10`, version }
  if (c.ok !== true) return { kind: 'self-check', why: `the helper's self-check failed (Python ${version})`, version }
  const named = typeof c.python === 'string' ? c.python : ''
  const namedReal = named ? ((await landsAt($, named)).real ?? named) : ''
  const exe = typeof c.executable === 'string' ? c.executable : ''
  const exeReal = exe ? ((await landsAt($, exe)).real ?? exe) : ''
  const isProgram = sameFile(namedReal, at.real, win) || (c.venv === false && sameFile(exeReal, at.real, win))
  if (!isProgram) return { kind: 'starter', why: `not the Python program itself (it names ${named || 'nothing'})`, real: named || undefined }
  const proof = await whoAmI($, program, true, ctx)
  if (proof === 'unknown') return (await $.clock.now()) >= ctx.deadline ? { kind: 'time', why: 'the search ran out of time' } : { kind: 'start', why: 'it does not answer as the helper' }
  // The program it really runs, as Python named it, is checked in its place.
  if (proof === 'indirect') return { kind: 'starter', why: 'a starter or wrapper sits between Claude Code and Python', real: lastLaunchPython && !sameFile(lastLaunchPython, program, win) ? lastLaunchPython : named && !sameFile(named, program, win) ? named : undefined }
  return undefined
}
// A command as the system's PATH finds it, without starting anything: each folder of PATH in turn
// (only full paths; "." and other relative entries are passed over), and a file that lies inside
// the session's folder is passed over too. Every such file, in PATH's
// order, not only the first: when the first fails the rule, the same name in a later folder is tried.
async function onPath($: Engine, ctx: PyCtx, name: string, tried: string[], inside: string[]): Promise<string[]> {
  const raw = (await $.env.get('PATH').catch(() => undefined)) ?? ''
  const names = ctx.win ? [`${name}.exe`] : [name]
  const out: string[] = []
  // On Windows a PATH entry may stand in double quotes (one with a ; in it); the
  // quotes are not part of the folder, and a ; inside them does not end the entry.
  const entries = ctx.win ? (raw.match(/(?:"[^"]*"|[^;])+/g) ?? []).map(x => x.replace(/"/g, '').trim()) : raw.split(':')
  for (const folder of entries) {
    if (!folder || !isAbsolute(folder, ctx.win)) continue
    if ((await $.clock.now()) >= ctx.deadline) break
    for (const n of names) {
      const p = `${folder.replace(/[\\/]+$/, '')}${ctx.win ? '\\' : '/'}${n}`
      const at = await landsAt($, p)
      if (!at.real || (at.kind !== undefined && at.kind !== 'file')) continue
      if (insideSession(ctx, p, at.real)) {
        tried.push(`${p}: inside the folder the session is open in (not started)`)
        inside.push(p)
        continue
      }
      out.push(p)
    }
  }
  return out
}
type PyLook = { found?: string; by?: string; tried: string[]; fails: PyFail[]; inside: string[]; mac?: boolean }
const APPLE_SHIM = '/usr/bin/python3'
const APPLE_SHIMS = [APPLE_SHIM, '/usr/bin/python']
const APPLE_SHIM_WHY = "Apple's stand-in for the developer tools' Python (never started: without those tools it asks to install them)"
// Whether a program is, or leads to, Apple's stand-in on a Mac: by its own name, and by where it really
// lands (a link of another name to it, a hand-set or saved setting). Looked at before every start of a
// candidate, on every path that starts one. On other systems nothing is excluded here.
async function isAppleShim($: Engine, program: string): Promise<boolean> {
  if (!program || !(await onMac($))) return false
  const real = (await landsAt($, program)).real ?? program
  for (const shim of APPLE_SHIMS) {
    if (program === shim || real === shim || real === (await landsAt($, shim)).real) return true
  }
  return false
}
// A Mac's places, in order: Homebrew (Apple silicon, then Intel), python.org's installer, MacPorts, then the developer
// tools' own Python (Command Line Tools, then Xcode), which Apple's /usr/bin/python3 would start.
const MAC_PLACES = [
  '/opt/homebrew/bin/python3',
  '/usr/local/bin/python3',
  '/Library/Frameworks/Python.framework/Versions/Current/bin/python3',
  '/opt/local/bin/python3',
  '/Library/Developer/CommandLineTools/usr/bin/python3',
  '/Applications/Xcode.app/Contents/Developer/usr/bin/python3',
]
// A Mac, told by a file only macOS has; nothing is started to tell.
const onMac = async ($: Engine) => (await landsAt($, '/System/Library/CoreServices/SystemVersion.plist')).kind === 'file'

async function lookForPython($: Engine, ctx: PyCtx): Promise<PyLook> {
  const win = ctx.win
  // Where the session's folder cannot be found, no candidate could be
  // shown to lie outside it, so none is started.
  if (ctx.unresolved) return { tried: ['the folder the session is open in could not be checked, so nothing was started'], fails: [{ kind: 'place', why: 'the folder the session is open in could not be checked' }], inside: [] }
  const tried: string[] = []
  const fails: PyFail[] = []
  const inside: string[] = []
  const starters: string[][] = []
  let mac = false
  const add = (argv: string[] | undefined) => {
    if (argv && !starters.some(s => sameFile(s[0] ?? '', argv[0] ?? '', win))) starters.push(argv)
  }
  if (win) {
    const pys = await onPath($, ctx, 'py', tried, inside)
    const given = (await $.env.get('SystemRoot').catch(() => undefined)) ?? ''
    const root = isAbsolute(given, true) ? given.replace(/[\\/]+$/, '') : 'C:\\Windows' // Only a full path is taken; No trailing \\
    if ((await landsAt($, `${root}\\py.exe`)).real) pys.push(`${root}\\py.exe`)
    for (const py of pys) add([py, '-3'])
    for (const p of await onPath($, ctx, 'python', tried, inside)) add([p])
    for (const p of await onPath($, ctx, 'python3', tried, inside)) add([p])
    // python.org's own folders, newest first across every root.
    const folders: Array<{ path: string; minor: number }> = []
    const roots = [
      `${((await $.env.get('LOCALAPPDATA').catch(() => undefined)) ?? '').replace(/[\\/]+$/, '')}\\Programs\\Python`, // No trailing \\
      (await $.env.get('ProgramFiles').catch(() => undefined)) ?? '',
      (await $.env.get('ProgramFiles(x86)').catch(() => undefined)) ?? '',
      'C:\\',
    ]
    for (const root of roots) {
      if ((await $.clock.now()) >= ctx.deadline) break
      if (!root || root.startsWith('\\') || !isAbsolute(root.replace(/^\\/, ''), true)) continue
      try {
        for (const x of await $.fs.list(root)) {
          // Also the names the newer installers give (Python313t-32, Python314-64).
          const m = /^Python3(\d+)t?(?:-32|-64|-arm64)?$/i.exec(x.name)
          if (m) folders.push({ path: `${root.replace(/[\\/]+$/, '')}\\${x.name}\\python.exe`, minor: Number.parseInt(m[1] ?? '0', 10) })
        }
      } catch {
        // no such folder
      }
    }
    folders.sort((a, b) => b.minor - a.minor)
    for (const f of folders) add([f.path])
  } else if (await onMac($)) {
    // A Mac: Apple's /usr/bin/python3 is a stand-in for the developer tools' Python. Started on a
    // Mac without those tools it brings up Apple's window that offers to install them, so it is never started: the
    // developer tools' own Python is tried instead, by its own path, where it is there. The installs a person makes
    // (Homebrew, python.org) come before it.
    mac = true
    const isShim = (p: string) => p === APPLE_SHIM || p === '/usr/bin/python'
    for (const p of await onPath($, ctx, 'python3', tried, inside)) if (!isShim(p)) add([p])
    for (const p of MAC_PLACES) add([p])
    for (const p of await onPath($, ctx, 'python', tried, inside)) if (!isShim(p)) add([p])
    if (!starters.length || (await landsAt($, APPLE_SHIM)).real) tried.push(`${APPLE_SHIM}: Apple's stand-in for the developer tools' Python (never started: without those tools it asks to install them)`)
  } else {
    for (const p of await onPath($, ctx, 'python3', tried, inside)) add([p])
    for (const p of ['/usr/bin/python3', '/usr/local/bin/python3', '/opt/homebrew/bin/python3', '/opt/local/bin/python3']) add([p])
    for (const p of await onPath($, ctx, 'python', tried, inside)) add([p])
  }
  const seenNames = new Set<string>()
  for (const starter of starters) {
    if ((await $.clock.now()) >= ctx.deadline) {
      tried.push(`${starter.join(' ')} and what follows: the search ran out of time (not started)`)
      fails.push({ kind: 'time', why: 'the search ran out of time' })
      break
    }
    const file = starter[0] ?? ''
    const at = await landsAt($, file)
    if (!at.real) {
      if (at.unseen) tried.push(`${file}: could not be looked at (${at.unseen}; not started)`)
      continue // not on this computer
    }
    if (at.kind !== undefined && at.kind !== 'file') {
      tried.push(`${file}: not a file (${at.kind}; not started)`) // As for the PATH
      continue
    }
    if (insideSession(ctx, file, at.real)) {
      tried.push(`${file}: inside the folder the session is open in (not started)`)
      inside.push(file)
      continue
    }
    if (await isAppleShim($, file)) {
      tried.push(`${file}: ${APPLE_SHIM_WHY.replace("Apple's stand-in", "leads to Apple's stand-in")}`)
      continue
    }
    let names: string[] = []
    try {
      const j = await askPython($, ctx, starter)
      names = [j.base, j.executable].filter((x): x is string => typeof x === 'string' && x !== '')
    } catch (err) {
      const late = (await $.clock.now()) >= ctx.deadline
      tried.push(`${starter.join(' ')}: ${late ? 'the search ran out of time' : `does not start (${short(err instanceof Error ? err.message : err)})`}`)
      if (late) {
        fails.push({ kind: 'time', why: 'the search ran out of time' })
        break
      }
      fails.push({ kind: 'start', why: 'it does not start' })
      continue
    }
    for (const name of names) {
      const key = normPath(name, win)
      if (seenNames.has(key)) continue
      seenNames.add(key)
      const fail = await pythonFails($, name, ctx)
      if (!fail) return { found: name, by: starter.join(' '), tried, fails, inside, mac }
      tried.push(`${name}: ${fail.why}`)
      fails.push(fail)
      if (fail.kind === 'inside') inside.push(name)
    }
  }
  // One result wherever the time ran out (in a folder walk before any candidate, too).
  if (!fails.some(f => f.kind === 'time') && (await $.clock.now()) >= ctx.deadline) {
    tried.push('the search ran out of time')
    fails.push({ kind: 'time', why: 'the search ran out of time' })
  }
  return { tried, fails, inside, mac }
}
// The note this plugin keeps of a setting it saved itself. A retired note (python '') is none.
// given: the setting was there before any start of the plugin (the install line gives it), and the plugin took it as
// its own at the first start where it passed (rc3 install-line second step).
async function noteText($: Engine, name: string): Promise<string | undefined | null> {
  try {
    const path = `${await dir($)}/${name}`
    if (!(await $.fs.exists(path))) return undefined
    return await $.fs.read(path)
  } catch {
    return null // Could not check the file. Only undefined establishes absence.
  }
}
function activeNote(raw: string | undefined | null): { python: string; at: string; given: boolean; raw: string } | undefined {
  if (!raw) return undefined
  try {
    const j: unknown = JSON.parse(raw)
    if (isObj(j) && isStr(j.python) && j.python !== '' && isStr(j.at)) return { raw, python: j.python, at: j.at, given: j.given === true }
  } catch {
    // An incomplete note cannot authorize repair.
  }
  return undefined
}
// Whether this is the plugin's first start with this config folder: no note of a found Python at all, and no note of a
// version whose ready line was said (seen-version.json, written since v1.21 once a start could take work). A retired
// note, an unreadable one, and a place that cannot be looked at all count as there: so a retired note is never put
// back, and a value set by hand under an earlier version stays the person's.
async function firstStartHere($: Engine): Promise<boolean> {
  try {
    const d = await dir($)
    return !(await $.fs.exists(`${d}/python-found.json`)) && !(await $.fs.exists(`${d}/seen-version.json`))
  } catch {
    return false
  }
}
// rc3 install line, third step (two loads at once): whether the setting, read again now, still names this load's value.
async function settingStill($: Engine, value: string, win: boolean): Promise<boolean> {
  try {
    const row = (await $.config.list()).find(x => x.key === PY_KEY) as { value?: unknown } | undefined
    if (row && 'value' in row) return typeof row.value === 'string' && sameFile(row.value, value, win)
  } catch {
    // not read: the note read again decides
  }
  return true
}
// A retirement names the exact old note, if there was one.
type PendingNote = { python: string; why: string; retire?: string; previous?: string }
let pendingNote: PendingNote | undefined
const PENDING_FILE = 'python-note-pending.json'
const FIRST_RETIRE = "the plugin's first start here had no Python that passed, so a value set after it is the person's"
const CHANGED_RETIRE = 'the setting no longer names the value the plugin had saved'

// A short write can leave an incomplete file. Publish only the complete note.
async function writeFoundNote($: Engine, body: object): Promise<void> {
  const path = `${await dir($)}/python-found.json`
  const part = `${path}.${rand()}.new`
  try {
    await $.fs.write(part, JSON.stringify(body) + '\n')
    await $.fs.rename(part, path)
  } finally {
    await $.fs.remove(part).catch(() => undefined)
  }
}
function parsePending(raw: string | null | undefined): PendingNote | undefined {
  if (!raw) return undefined
  try {
    const p: unknown = JSON.parse(raw)
    if (isObj(p) && isStr(p.python) && isStr(p.why) && (p.retire === undefined || isStr(p.retire)) && (p.previous === undefined || isStr(p.previous)))
      return { python: p.python, why: p.why, retire: p.retire, previous: p.previous }
  } catch {
    // A partial record cannot authorize adoption.
  }
  return undefined
}
async function readPendingNote($: Engine): Promise<PendingNote | undefined> {
  const raw = await noteText($, PENDING_FILE)
  const disk = parsePending(raw)
  const local = parsePending(await $.env.get('FIVE_MOVES_NOTE_PENDING').catch(() => undefined)) ?? pendingNote
  // Once the retry ended, an older copy naming A cannot open it again.
  if (local?.retire && !disk?.retire) return local
  return disk ?? local ?? (raw === undefined ? undefined : { python: '', why: 'the pending note could not be read', retire: FIRST_RETIRE })
}
async function rememberNoteFailure($: Engine, failure: PendingNote): Promise<void> {
  pendingNote = failure
  pythonNoteFailed = failure.why
  await $.env.set('FIVE_MOVES_NOTE_FAILED', `${failure.python}\n${failure.why}`).catch(() => undefined)
  await $.env.set('FIVE_MOVES_NOTE_PENDING', JSON.stringify(failure)).catch(() => undefined)
  // A separate file also works where publishing the main note by rename was refused.
  try {
    await $.fs.write(`${await dir($)}/${PENDING_FILE}`, JSON.stringify(failure) + '\n')
  } catch {
    // This module and its process can still retry.
  }
}
async function clearNoteFailure($: Engine): Promise<void> {
  if (pendingNote) {
    await $.fs.remove(`${await dir($)}/${PENDING_FILE}`).catch(() => undefined)
    await $.env.set('FIVE_MOVES_NOTE_PENDING', '').catch(() => undefined)
    pendingNote = undefined
  }
  pythonNoteFailed = undefined
  await $.env.set('FIVE_MOVES_NOTE_FAILED', '').catch(() => undefined)
}
async function retireFoundNote($: Engine, why: string, previous?: string): Promise<boolean> {
  try {
    await writeFoundNote($, { v: 1, python: '', retiredAt: iso(await $.clock.now()), why })
  } catch (err) {
    await rememberNoteFailure($, { python: '', retire: why, previous, why: short(err instanceof Error ? err.message : err) })
    return false
  }
  await clearNoteFailure($)
  return true
}
// Why no Python was found, in the person's words, with the one step.
// A search that ran out of time says so first, and does not say to install
// Python; a file passed over inside the session's folder was never asked what it is, so it is "the
// only candidate", not "Python 3".
const PY_LATE = 'Five Moves could not finish looking for Python 3 within its 20 seconds, so Claude Code refuses every prompt for now. Start Claude Code again: Five Moves looks again by itself.'
function noneFound(look: PyLook, win: boolean): string {
  if (look.fails.some(f => f.kind === 'time')) return PY_LATE
  if (look.fails.some(f => f.kind === 'place'))
    return 'Five Moves could not check where the folder this session is open in lies, so it cannot tell whether a Python lies inside it, and Claude Code refuses every prompt for now. Start Claude Code again, in a folder that can be read.'
  const old = look.fails.find(f => f.kind === 'old')
  // A candidate that did not start at all (Windows' Store stand-in, a Python 2) says nothing of the
  // others, so it does not hide the specific message.
  if (look.inside.length && !look.fails.some(f => f.kind !== 'inside' && f.kind !== 'start'))
    return `The only candidate for Python 3 that Five Moves found lies inside the folder this session is open in (${look.inside[0]}), and Five Moves does not use a program there for its guard, so Claude Code refuses every prompt for now. Start Claude Code in another folder, or install Python 3 (3.10 or later) outside this one, then start Claude Code again.`
  if (old && !look.fails.some(f => f.kind !== 'old' && f.kind !== 'inside' && f.kind !== 'start'))
    return `Five Moves found only Python older than 3.10 (${old.why.replace(/ is older than 3\.10$/, '')}), so Claude Code refuses every prompt for now. ${installStep(win)}`
  return `Five Moves needs Python 3 and found none it can use in the places it looked (${win ? 'the py launcher, python and python3 on the PATH, and the folders python.org installs to' : look.mac ? "python3 and python on the PATH, Homebrew's and python.org's folders, /opt/local/bin, and the developer tools' own Python" : 'python3 and python on the PATH, /usr/bin, /usr/local/bin, /opt/homebrew/bin and /opt/local/bin'}), so Claude Code refuses every prompt for now. ${installStep(win)}`
}
// What a set value that does not pass is told: what is true of it, and one
// step that works there. `other`: a Python that does pass, if one was found (
// for a starter, the program it really runs comes first).
function setValueFails(value: string, fail: PyFail, other: string | undefined, win: boolean, late = false): string {
  const what =
    fail.kind === 'name'
      ? `The Python in Five Moves's settings is "${value}", a name and not a full path`
      : fail.kind === 'foreign'
        ? win
          ? `The Python in Five Moves's settings (${value}) is a path written for Linux or macOS, and this computer runs Windows`
          : `The Python in Five Moves's settings (${value}) is a path written for Windows, and this computer does not run Windows`
      : fail.kind === 'network'
        ? `The Python in Five Moves's settings (${value}) is on a network path, which Five Moves cannot check`
      : fail.kind === 'extended'
        ? `The Python in Five Moves's settings (${value}) is written in Windows' long-path or device form (\\\\?\\ or \\\\.\\), which Five Moves cannot check; the plain form (C:\\...) can be checked`
      : fail.kind === 'missing'
        ? `The Python in Five Moves's settings (${value}) is not there`
      : fail.kind === 'unseen'
        ? `Five Moves could not look at the Python in its settings (${value}): ${fail.why.replace(/^its place could not be looked at /, '')}`
        : fail.kind === 'notfile'
          ? `The Python in Five Moves's settings (${value}) is not a file`
          : fail.kind === 'place'
            ? `Five Moves could not check where the folder this session is open in lies, so it cannot tell whether the Python in its settings (${value}) lies inside it`
            : fail.kind === 'inside'
              ? `The Python in Five Moves's settings (${value}) lies inside the folder this session is open in, and Five Moves does not use a program there for its guard`
              : fail.kind === 'old'
                ? `The Python in Five Moves's settings (${value}) is Python ${fail.version ?? 'older than 3.10'}, older than 3.10`
                : fail.kind === 'starter'
                  ? `The Python in Five Moves's settings (${value}) is a starter or a wrapper, not the Python program itself${fail.real ? ` (it runs ${fail.real})` : ''}`
                  : fail.kind === 'self-check'
                    ? `The Python in Five Moves's settings (${value}) fails the helper's self-check`
                    : fail.kind === 'time'
                      ? `Five Moves could not finish checking the Python in its settings (${value}) within its 20 seconds`
                      : fail.kind === 'apple'
                        ? `The Python in Five Moves's settings (${value}) is Apple's stand-in for the developer tools' Python, which Five Moves never starts (without those tools it brings up Apple's window that offers to install them)`
                      : `Five Moves cannot start the Python in its settings (${value})`
  const step = other
    ? setStep(pluginRoot, other, true, win)
    : late
      ? 'Five Moves could not finish looking for another Python within its 20 seconds. Start Claude Code again: Five Moves looks again by itself.'
    : fail.kind === 'time'
      ? 'Start Claude Code again: Five Moves checks it again by itself.'
      : fail.kind === 'place'
        ? 'Start Claude Code again, in a folder that can be read.'
      : fail.kind === 'unseen'
        ? `Make sure that file can be read, or ${setByHandStep(win)}.`
        : fail.kind === 'inside'
          ? `Start Claude Code in another folder, or, for a Python 3 (3.10 or later) outside this one, ${setByHandStep(win)}.`
          : `The setting still points to ${value}. Install Python 3 (3.10 or later)${win ? ' from python.org' : ''}, then ${setByHandStep(win)}.`
  return `${what}, so Claude Code refuses every prompt for now. ${step}`
}
// A value this plugin found itself that no longer passes, with nothing found in
// its place. The person is not told to set a path by hand: the plugin looks again at the next start.
// given: one the plugin took as its own at its first start (the install line gave it), not one it found.
function foundGone(was: string, fail: PyFail, look: PyLook, win: boolean, given = false): string {
  if (fail.kind === 'time' || look.fails.some(f => f.kind === 'time')) return PY_LATE
  return `The Python Five Moves ${given ? 'took from its settings at its first start' : 'had found and saved'} (${was}) no longer passes its check (${fail.why}), and it found no other it can use, so Claude Code refuses every prompt for now. ${installStep(win).replace(/\.$/, '')}: Five Moves then looks again by itself.`
}
// The check of this load. The session's start always makes its
// own check, with the session's own folder, whatever a guard before it did. A guard that comes before
// the start (the start is still running, or Claude Code asked a guard first) does not settle the
// load: with no setting it refuses that one event and starts nothing (the search and the save are
// the start's); with a setting it checks it only with the folder Claude Code gives for the session
// (never PWD), and where that folder is not given or cannot be found it refuses that one event and
// starts nothing. The start's check replaces whatever such a guard found.
let pythonSettled: Promise<void> | undefined // the start's check
let earlyCheck: Promise<void> | undefined // a guard's check of a set value before the start
function settleOnce($: Engine, run: () => Promise<void>): Promise<void> {
  if (!pythonSettled) {
    const before = earlyCheck ?? Promise.resolve()
    pythonSettled = before
      .catch(() => undefined)
      .then(run)
      .catch(err => {
        // A check that failed is a set-up that is not right, and is said as one.
        runPython = ''
        pyCheck = { ...pyCheck, error: true } // seventh pass (J6): the facts already found are kept
        const why = short(err instanceof Error ? err.message : err)
        const [head, tail] = PY_UNCHECKED.split(' in this start,')
        pythonIssue = () => sayFor(atTerminal(), [`${head} in this start (`, `),${tail}`], [why])
      })
  }
  return pythonSettled
}
async function settledPython($: Engine): Promise<void> {
  if (pythonSettled) return pythonSettled
  if (!python) return // PY_WAITING stands until the start: the search and the save are the start's
  if (!earlyCheck) {
    earlyCheck = (async () => {
      const cwd = await $.session.cwd().catch(() => '')
      pluginRoot = $.plugin.root
      const ctx = await pyContext($, typeof cwd === 'string' ? cwd : '')
      if (ctx.unresolved) throw new Error('no sure folder') // this event is refused; nothing is started
      const fail = await pythonFails($, python, ctx)
      if (pythonSettled) return // the start came meanwhile: its check decides
      if (!fail) {
        runPython = python
        pythonIssue = undefined
      } else {
        const [value, real] = [python, fail.kind === 'starter' && fail.real && !(await pythonFails($, fail.real, ctx)) ? fail.real : undefined]
        pythonIssue = () => setValueFails(value, fail, real, ctx.win)
      }
    })()
    // A check with no sure folder is tried again by the next guard; one that answered stands until the start's.
    earlyCheck.catch(() => {
      earlyCheck = undefined
    })
  }
  await earlyCheck.catch(() => undefined)
}
// What a guard says before the session's start has checked Python.
const PY_WAITING = 'Five Moves has not checked its Python in this start yet, so Claude Code refuses this for now. Wait a moment and try again; if this comes back, leave with /exit and start Claude Code again.'
const changedMeanwhile = (now: string) => `Five Moves: its Python setting was changed while it looked for one (now ${now}), so Claude Code refuses every prompt for now. Start Claude Code again.`
// A run with no terminal (claude -p, the SDK, the Claude desktop app) cannot save a setting: Claude Code does not offer
// a plugin's setting there. v1.24, second pass (D4): the person is given the one step that works from anywhere, once,
// with no command to copy: one start in a terminal. (Up to the first pass of v1.24 the words named claude -p and gave a
// second way, a printed command, beside it.) `version`: the plugin's own, as the ready line will say it.
// v1.24 third pass (E3): the step does not wait for the "is ready" line, which is said once per version (after a
// remove and an install again the terminal start saves Python and says nothing more); /fm-status says ACTIVE.
// v1.24 eighth pass (K3; NEW WORDS, FOR GRANT'S OK): the open conversation takes work once the terminal start has
// saved the setting (Claude Code loads the plugin again in it; Grant's try, and the kit's D17), so no new conversation
// is asked for; and /exit is said to be typed in that terminal (in the app it answers "isn't available").
export const FIRST_START = `Five Moves needs one start in a terminal first: there it finds Python 3 and saves it as its setting, which it cannot do here. Until then Claude Code refuses every prompt. Open a terminal, type claude, then type /${CMD_STATUS}. When it says ACTIVE, type /exit in that terminal. Then send your message here again.`
const saveFailed = (found: string, why: string, isInteractive: boolean, root: string, win: boolean, _version = pluginVersionRead ?? '') =>
  isInteractive
    ? `Five Moves found Python 3 at ${found} but Claude Code did not save it as its setting (${why}), so Claude Code refuses every prompt for now. ${setStep(root, found, true, win)}`
    : FIRST_START
// v1.24 fifth pass (G5): why a Python that passed is not this launch's, from the facts of the check. `withWhy`: the
// error's own text too (not in the report).
const pyNotUsed = (withWhy = true) =>
  pyCheck.saved === 'kept-person'
    ? "the setting is the person's own, and the plugin does not replace it"
    : pyCheck.noTerminal
      ? 'it could not be saved as the setting here: no terminal'
      : pyCheck.saveWhy && withWhy
        ? `it could not be saved as the setting: ${pyCheck.saveWhy}`
        : 'it could not be saved as the setting'
// v1.24 seventh pass (J6): a check that could not finish, said from the facts it had found by then.
const pyUnfinished = () =>
  pyCheck.saved === 'yes'
    ? 'a Python was found, passed the plugin\'s check and was saved as the setting, but the check could not finish after that'
    : pyCheck.found
      ? 'a Python was found and passed the plugin\'s check, but the check could not finish before it was saved as the setting'
      : pyCheck.setPassed === false
        ? 'the Python in the settings does not pass the plugin\'s check, and the check could not finish its look for another'
        : 'the check of Python could not finish before any Python passed it'
// SettlePython itself failed. Said as a set-up that is not right.
const PY_UNCHECKED = 'Five Moves could not check the Python in its settings in this start, so Claude Code refuses every prompt for now. Leave with /exit and start Claude Code again; if this comes back, repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).'
let pythonNoteFailed: string | undefined // Why the note of a found setting could not be written, for /fm-status details
// At the start: settle which Python this launch uses, or why it has none. Only a program that passes
// here is put in runPython.
// rc3 install line, third step: a first start here that ends with no Python that passed leaves a retired note, so that
// only a value that is there and passes at the plugin's very first start is ever taken as its own. A value the person
// sets after such a start (the desktop app could not save one) stays theirs. A later search of the plugin's own that
// finds and saves a Python writes its found note over it, as before.
async function settlePython($: Engine, cwd: string, isInteractive: boolean): Promise<void> {
  const firstHere = await firstStartHere($)
  pendingNote = await readPendingNote($)
  if (!pendingNote && firstHere) {
    // A reload from the previous build can carry only the path and error in its environment.
    const old = await $.env.get('FIVE_MOVES_NOTE_FAILED').catch(() => undefined)
    const [value, why] = (old ?? '').split('\n')
    if (value && why) pendingNote = { python: value, why }
  }
  pythonNoteFailed = pendingNote?.why
  let passed = false
  try {
    await settleSetting($, cwd, isInteractive, firstHere)
    passed = runPython !== ''
  } finally {
    // (read again: another load may have written a note meanwhile, and then that one stands)
    if (firstHere && !passed && !pendingNote?.retire && (await firstStartHere($))) await retireFoundNote($, FIRST_RETIRE)
  }
}
async function settleSetting($: Engine, cwd: string, isInteractive: boolean, noNoteYet: boolean): Promise<void> {
  pluginRoot = $.plugin.root
  runPython = ''
  pythonIssue = undefined // Whatever a guard before the start found, this check decides
  pythonTried = []
  pythonFoundFirst = ''
  pyCheck = { set: Boolean(python) }
  saveOwed = false
  const ctx = await pyContext($, cwd)
  const win = ctx.win
  let raw = await noteText($, 'python-found.json')
  if (pendingNote) {
    const changed = !sameFile(pendingNote.python, python, win)
    const retire = pendingNote.retire ?? (changed ? CHANGED_RETIRE : undefined)
    if (retire) {
      noNoteYet = false
      if (raw === pendingNote.previous || raw === undefined) {
        const now = await noteText($, 'python-found.json')
        if (now === raw) {
          await retireFoundNote($, retire, raw)
          // Even if the write failed, this old note cannot authorize repair.
          raw = undefined
        } else raw = now
      }
      if (raw != null) {
        // A newer note also ends this retry. Use it if it matches, leave it alone otherwise.
        await clearNoteFailure($)
        if (!sameFile(activeNote(raw)?.python ?? '', python, win)) raw = undefined
      }
    } else if (raw != null || (raw === undefined && !noNoteYet && await noteText($, 'seen-version.json') != null)) {
      // A later writer's note (active or retired) settles the retry.
      await clearNoteFailure($)
    }
  }
  let note = activeNote(raw)
  let ownFail: PyFail | undefined
  if (python) {
    if (note && !sameFile(note.python, python, win)) {
      // The setting is not the value this plugin saved: the person changed it. From now on it is theirs.
      // rc3 third step (two loads at once): the note and the setting are read again first. A note another load has
      // since retired, or written for this very value, is taken as it is now; a setting changed since this load began
      // means this load's view is old, and it leaves the note alone.
      const now = activeNote(await noteText($, 'python-found.json'))
      if (now && sameFile(now.python, python, win)) note = now
      else {
        if (now?.raw === note.raw && (await settingStill($, python, win))) await retireFoundNote($, CHANGED_RETIRE, note.raw)
        note = undefined
      }
    }
    pythonFrom = note ? (note.given ? 'given' : 'found') : 'set'
    pythonFoundAt = note?.at
    if (!note) {
      const failed = (await $.env.get('FIVE_MOVES_NOTE_FAILED').catch(() => undefined)) ?? ''
      const [value, why] = failed.split('\n')
      if (value && why && sameFile(value, python, win)) pythonNoteFailed = why
    } else if (pythonNoteFailed || await $.env.get('FIVE_MOVES_NOTE_FAILED').catch(() => undefined)) {
      await clearNoteFailure($)
    }
    const fail = await pythonFails($, python, ctx)
    pyCheck.setPassed = !fail
    if (!fail) {
      runPython = python
      // rc3 (install line, second step): a value that was there before any start of the plugin (no note of a found
      // Python at all, never one retired, and no version seen), is taken as the plugin's own once it passes, so that it is looked for again if it later
      // stops passing, as a found one is. The install line gives such a value. A value set by hand after the first
      // start, and any value once a note was retired, stays the person's.
      if (pythonFrom === 'set' && noNoteYet) {
        // rc3 third step (two loads at once): read again just before writing. Another load that has meanwhile written
        // a note (or retired one), or noted a version, decides; a setting changed since this load began is not taken.
        const stillSet = await settingStill($, python, win)
        if (!(await firstStartHere($))) {
          const latest = await noteText($, 'python-found.json')
          const now = activeNote(latest)
          if (now && sameFile(now.python, python, win)) {
            pythonFrom = now.given ? 'given' : 'found'
            pythonFoundAt = now.at
          }
          if (latest != null) await clearNoteFailure($)
          return
        }
        if (!stillSet) {
          if (pendingNote) await retireFoundNote($, CHANGED_RETIRE)
          return
        }
        const at = iso(await $.clock.now())
        try {
          await writeFoundNote($, { v: 1, python, at, given: true })
          pythonFrom = 'given'
          pythonFoundAt = at
          await clearNoteFailure($)
        } catch (err) {
          await rememberNoteFailure($, { python, why: short(err instanceof Error ? err.message : err) })
        }
      }
      return
    }
    ownFail = fail
    if (pythonFrom === 'set') {
      // The person's value is never replaced. One message, one step: a Python that passes, if one is
      // found. For a starter, the program it really runs is checked first.
      let other: string | undefined
      if (fail.kind === 'starter' && fail.real) {
        const realFail = await pythonFails($, fail.real, ctx)
        if (!realFail) other = fail.real
        else pythonTried = [`${fail.real}: ${realFail.why}`]
      }
      let late = false
      if (!other && fail.kind !== 'time') {
        const look = await lookForPython($, ctx)
        pythonTried = [...pythonTried, ...look.tried]
        other = look.found
        if (look.found) pythonFoundFirst = `${look.found} (asked as ${look.by ?? look.found})`
        late = !other && look.fails.some(f => f.kind === 'time')
      }
      // The search for another ran out of time: said as that, not "install".
      if (other) pyCheck = { ...pyCheck, found: true, saved: 'kept-person' }
      const value = python
      pythonIssue = late ? () => setValueFails(value, fail, undefined, win, true) : () => setValueFails(value, fail, other, win)
      return
    }
  }
  // Not set, or set by this plugin and no longer passing: look for one, and save it.
  const was = python
  const look = await lookForPython($, ctx)
  pythonTried = look.tried
  if (!look.found) {
    const given = pythonFrom === 'given'
    pythonIssue = was && ownFail ? () => foundGone(was, ownFail, look, win, given) : () => noneFound(look, win)
    return
  }
  const found = look.found
  pyCheck.found = true
  pyCheck.saved = 'no'
  try {
    if (!isInteractive) throw new Error('a run with no terminal (claude -p) cannot save a setting')
    // The person may have set a value while the search ran: theirs stands. 
    // when the setting cannot be read, nothing is written.
    let rows: Awaited<ReturnType<Engine['config']['list']>>
    try {
      rows = await $.config.list()
    } catch (err) {
      throw new Error(`the current setting could not be read: ${short(err instanceof Error ? err.message : err)}`)
    }
    const row = rows.find(x => x.key === PY_KEY) as { value?: unknown } | undefined
    if (row && typeof row.value === 'string' && row.value.trim() !== '' && !sameFile(row.value.trim(), was, win)) {
      const now = row.value.trim()
      pyCheck.changed = { how: 'set', now }
      pythonIssue = () => changedMeanwhile(now)
      return
    }
    // A value that was there before the search and is gone, or empty, now was cleared
    // meanwhile (or its row is not shown): it is not written over.
    if (was && !(row && typeof row.value === 'string' && row.value.trim() !== '')) {
      const now = row ? 'empty' : 'not shown'
      pyCheck.changed = { how: row ? 'empty' : 'not shown' }
      pythonIssue = () => changedMeanwhile(now)
      return
    }
    const r = await $.config.set({ key: PY_KEY, value: found })
    if (isObj(r) && 'deny' in r && r.deny) throw new Error(String(r.deny))
    // A save counts only when Claude Code returns that very value.
    if (!isObj(r) || r.value !== found) throw new Error(isObj(r) && r.value !== undefined ? `Claude Code saved another value (${String(r.value)})` : 'Claude Code did not say which value it saved')
  } catch (err) {
    const [why, root, version] = [short(err instanceof Error ? err.message : err), $.plugin.root, isInteractive ? '' : await pluginVersion($).catch(() => '')]
    if (isInteractive) pyCheck.saveWhy = why
    else pyCheck.noTerminal = saveOwed = true
    pythonIssue = () => saveFailed(found, why, isInteractive, root, win, version)
    return
  }
  const wasGiven = pythonFrom === 'given'
  // Saved and confirmed: only now is it noted as this plugin's own.
  pyCheck.saved = 'yes' // (seventh pass, J6: a fact as soon as it is one)
  const at = iso(await $.clock.now())
  try {
    await $.fs.write(`${await dir($)}/python-found.json`, JSON.stringify({ v: 1, python: found, at, was: was || undefined }) + '\n')
    await clearNoteFailure($)
  } catch (err) {
    // then it counts as the person's value at the next start: it is not replaced, only reported.
    // Said in /fm-status details, also by the load Claude Code makes after the
    // save (it reads why from this program's environment).
    pythonNoteFailed = short(err instanceof Error ? err.message : err)
    await $.env.set('FIVE_MOVES_NOTE_FAILED', `${found}\n${pythonNoteFailed}`).catch(() => undefined)
  }
  pythonHandedOver = true
  await record($, 'python-found', await $.session.id().catch(() => 'unknown'), { python: found, was: was || undefined, tried: look.tried, noteFailed: pythonNoteFailed })
  python = found
  runPython = found
  pythonFrom = 'found'
  pythonFoundAt = at
  pythonIssue = undefined
  launch = undefined // asked again, with the program now set
  try {
    uiLog($, was ? `Five Moves: the Python it ${wasGiven ? 'took from its settings at its first start' : 'had found'} (${was}) no longer passes its check, so it now uses ${found}, and saved it in its settings.` : `Five Moves found Python 3 at ${found} and saved it in its settings.`)
  } catch {
    // said in /fm-status details too
  }
}

// The second gate's proof that this module started in the Claude Code process that runs it.
//   - a token: put in the environment of this process, which the second gate (started by this
//     process) inherits, and written to a file of this launch's own. One file per launch, never
//     one per session: two windows on one session must not overwrite each other's proof, and a
//     Claude Code started from inside this one that loads the plugin gets a token and a file
//     of its own.
//   - the process: its id and start time go into the same file. The second gate is started by
//     Claude Code directly, so its parent is the Claude Code that runs it, and it passes only
//     when that parent is the process in the file. A Claude Code started from inside this one
//     inherits the token but is another process, whatever program file it was started from.
// Where no process can be named (not Linux, not Windows), the file says so and the token alone
// decides. The file also says whether the person's commands exist in this launch and whether
// the agent's two moves are both there (made, and not left out by the tool settings), and on
// which machine it was written (the clean-up leaves a file from another machine alone).
// The mark also says what the plugin's check of its named rows found
// in this conversation in this launch ("failed", "passed", or nothing yet), so that the second
// gate names the same way out as this module: /exit while the check fails, also for a session
// that is PAUSED or ARCHIVED. Up to v1.20 the second gate went by a saved FAULT's text alone.
const checkMark = (session: string): { check?: 'failed' | 'passed' } => (checkFailed.has(session) ? { check: 'failed' } : keptBy.has(session) ? { check: 'passed' } : {})
// Claude Code loads this module again, in the same running program, when the
// plugin's files or its options change on disk (it prints "five-moves: reloaded"). The new load
// makes a token of its own; the one before it is still in this program's environment. Its proof
// file is this very process's, so the sweep (which removes only files of processes that are gone)
// never took it away: v1.21 left one such file behind per reload. Now the new load removes the
// file of the token it finds in the environment, for each session it marks, when that file names
// this very process (by id and start time). A token inherited from another Claude Code (this one
// started inside it) names another process and is left alone. Where no process can be named
// (macOS), nothing is removed; the file goes at the session's end as before.
let prevToken: string | undefined
let loadedAt: number | undefined // when this load's session start began
let superseded = false // a later load of this module in this program holds the launch token
let reloaded = false // this load follows another in the same running program
const prevLooked = new Set<string>()
// What this load said at its start, by a short signature of the words, kept in
// its mark; a later load in the same program reads the earlier mark and leaves out only those.
const saidSigs = new Set<string>()
const prevSaid = new Set<string>()
function textSig(text: string): string {
  let h = 0x811c9dc5
  for (let i = 0; i < text.length; i += 1) {
    h ^= text.charCodeAt(i)
    h = Math.imul(h, 0x01000193) >>> 0
  }
  return h.toString(16).padStart(8, '0')
}
// Two loads of this module can run at once in one program: at the first
// start after an install, the load that saves the Python setting is still starting when Claude Code
// makes the load that follows the save, and either may reach this point first.
// The rule, now true for any order of the two loads' steps, not only for two whole
// calls one after the other. Each load has a rank: when its start began (`loadedAt`), and its token
// where two starts read the same millisecond. The highest rank present holds the token. A load that
// sees a higher mark before it writes writes nothing and gives way. A load that wrote and set the
// token looks again: if a higher mark is there now, it gives way: it puts that mark's token back
// (its own may have been set after the winner's) until the token is the highest mark's, and only
// then removes its own mark. The winner removes the lower marks once the token is its own. Every
// setting of the token is followed by such a look by the load that set it, so whatever the order,
// when both are done the token names the highest mark, which is there, and whose load goes on
// marking; a load that gave way never sets its own token again. A mark is written whole under
// another name and then moved into place, so the helper never reads one half-written.
export type MarkSeen = { token: string; loadedAt?: number; said?: unknown }
export type MarkIO = {
  list: () => Promise<MarkSeen[]> // the marks of this program in this session, this load's own included
  write: () => Promise<void> // this load's mark, whole
  envGet: () => Promise<string | undefined>
  envSet: (token: string) => Promise<void>
  drop: (token: string) => Promise<void> // removes that mark (the helper's sweep)
}
const above = (a: MarkSeen, b: { token: string; loadedAt?: number }): boolean => {
  const x = a.loadedAt ?? -1
  const y = b.loadedAt ?? -1
  return x !== y ? x > y : a.token > b.token
}
// 'owner': this load holds the token and its mark is there; 'gave-way': a higher load holds it.
// `lower` is told of each lower mark before the winner removes it.
export async function handOver(io: MarkIO, me: { token: string; loadedAt?: number }, lower: (m: MarkSeen) => void = () => undefined): Promise<'owner' | 'gave-way'> {
  const first = (await io.list()).filter(m => m.token !== me.token)
  if (first.some(m => above(m, me))) return 'gave-way'
  await io.write()
  if ((await io.envGet()) !== me.token) await io.envSet(me.token)
  for (let round = 0; round < 8; round += 1) {
    const others = (await io.list()).filter(m => m.token !== me.token)
    const top = others.filter(m => above(m, me)).sort((a, b) => (above(a, b) ? -1 : 1))[0]
    if (!top) {
      for (const m of others) {
        lower(m)
        await io.drop(m.token)
      }
      return 'owner'
    }
    if ((await io.envGet()) === top.token) {
      await io.drop(me.token)
      return 'gave-way'
    }
    await io.envSet(top.token)
  }
  return 'gave-way' // (not reached in any order of two or three loads; the token was put back each round)
}
async function marksOfThisProgram($: Engine, session: string): Promise<MarkSeen[]> {
  const out: MarkSeen[] = []
  const folder = `${await dir($)}/running/${session}`
  // A load with no named process (no usable Python, or a system that names none) compares with the
  // one mark the token in this program's environment names, when that mark names no process either.
  const named = typeof launch === 'object' ? undefined : await $.env.get('FIVE_MOVES_GATE').catch(() => undefined)
  try {
    for (const x of await $.fs.list(folder)) {
      if (!x.name.endsWith('.json')) continue
      // Also the mark of the load this one follows (the token that was there when this
      // load began): once this load has put its own token in, that mark is named by nothing else, and
      // it stayed behind.
      if (typeof launch !== 'object' && x.name !== `${named}.json` && x.name !== `${token}.json` && !(prevToken && x.name === `${prevToken}.json`)) continue
      try {
        const j: unknown = JSON.parse(await $.fs.read(`${folder}/${x.name}`))
        if (!isObj(j) || !isStr(j.token) || `${j.token}.json` !== x.name || j.session !== session) continue
        const same = typeof launch === 'object' ? j.pid === launch.pid && j.start === launch.start && j.where === launch.where : j.pid === undefined
        if (same || j.token === token) out.push({ token: j.token, loadedAt: typeof j.loadedAt === 'number' ? j.loadedAt : undefined, said: j.said })
      } catch {
        // gone: not counted
      }
    }
  } catch {
    // no such folder yet
  }
  return out
}
// The token is made when it is first needed (a record written before the first
// mark carries the load's sign too); the token it found in the environment is the load before it.
// Made once. Events that arrive together before the load has a token all wait
// for the one making (a shared promise), so a load never has two tokens and never gives way to itself.
let tokenMaking: Promise<string> | undefined
function ensureToken($: Engine): Promise<string> {
  if (token) return Promise.resolve(token)
  if (!tokenMaking) {
    tokenMaking = (async () => {
      const current = await $.env.get('FIVE_MOVES_GATE').catch(() => undefined)
      const found = typeof current === 'string' && /^[A-Za-z0-9-]{12,80}$/.test(current) ? current : undefined
      const made = `${(await $.clock.now()).toString(36)}-${rand()}${rand()}`
      if (!token) {
        if (found) prevToken = found
        token = made
      }
      return token
    })()
    // a making that failed (the clock threw) is tried again by the next event
    tokenMaking.catch(() => {
      tokenMaking = undefined
    })
  }
  return tokenMaking
}
export const MARK_MOVE_WAITS = [20, 60, 150] // The waits before a failed move of a mark is tried again
async function markRunning($: Engine, session: string): Promise<void> {
  const clock = await $.clock.now()
  if (loadedAt === undefined) loadedAt = clock
  if (superseded) return
  // (asked only once a program passed, so an answer from before the start's check is not kept)
  if (runPython && (launch === undefined || ((launch === 'unknown' || launch === 'indirect') && clock - launchTried >= 3000))) {
    launchTried = clock
    launch = await whoAmI($)
  }
  const mine = await ensureToken($)
  const body = JSON.stringify({ v: V, session, token: mine, loadedAt, ...(typeof launch === 'object' ? { pid: launch.pid, start: launch.start, where: launch.where } : {}), commands: hasRelease && hasStatus, release: hasRelease, status: hasStatus, report: hasReport, open: hasOpen, help: hasHelp, typed: typedHere(), moves: hasBothMoves(), ...(surface !== undefined ? { terminal: surface === 'terminal' } : {}), ...checkMark(session), ...(noProof() ? { setupBad: true, setup: noProof(), setupSaid: true } : {}), ...(saidSigs.size ? { said: [...saidSigs] } : {}) })
  const path = `${await dir($)}/running/${session}/${mine}.json`
  const io: MarkIO = {
    list: () => marksOfThisProgram($, session),
    write: async () => {
      if (marked.get(session) === body && (await $.fs.exists(path))) return
      const part = `${path}.${rand().slice(0, 8)}.new` // its own name: two guards of this load can write at once
      // The reference says a move rejects where a remove of either name would (on
      // Windows, a file another program holds open, as the helper holds this one while it reads it). A
      // move that fails is tried again a few times over a short while; then the mark is written in
      // place, as earlier builds did. The part file never stays. Only a mark that cannot be written
      // at all is a fault.
      let moved = await $.fs.write(part, body + '\n').then(() => true, () => false)
      if (moved) {
        moved = false
        for (const ms of [0, ...MARK_MOVE_WAITS]) {
          if (ms) await $.clock.sleep(ms)
          if (await $.fs.rename(part, path).then(() => true, () => false)) {
            moved = true
            break
          }
        }
      }
      if (!moved) {
        await $.fs.remove(part).catch(() => undefined)
        await $.fs.write(path, body + '\n')
      }
      marked.set(session, body)
    },
    envGet: () => $.env.get('FIVE_MOVES_GATE').catch(() => undefined),
    envSet: async (value: string) => {
      const set = await $.env.set('FIVE_MOVES_GATE', value)
      if (set && set.deny) throw new Error(`cannot set the launch mark: ${set.deny}`)
    },
    drop: async (other: string) => {
      if (other === mine) marked.delete(session)
      // With no usable Python there is no helper; the module removes that one mark
      // itself (by its token, in this session's folder), as sweep does at a close.
      if (!runPython) {
        await $.fs.remove(`${await dir($)}/running/${session}/${other}.json`).catch(() => undefined)
        return
      }
      await helper($, 'sweep', { running: `${await dir($)}/running`, keep: other === mine ? '' : path, drop: `${await dir($)}/running/${session}/${other}.json` }, 3000).catch(() => undefined)
    },
  }
  // The load it follows directly (the token that was there when this load began) is a reload: what
  // it said is not said again.
  const lower = (m: MarkSeen) => {
    if (m.token === prevToken && !prevLooked.has(session)) {
      prevLooked.add(session)
      reloaded = true
      if (Array.isArray(m.said)) for (const x of m.said) if (typeof x === 'string') prevSaid.add(x)
    }
  }
  if ((await handOver(io, { token: mine, loadedAt }, lower)) === 'gave-way') superseded = true
}

// Proof files of launches whose process is gone are removed by the helper, once per run. A file
// is removed only when the process it names provably no longer exists; a file that names no
// process, or cannot be read, stays. `drop` removes this launch's own file, at close.
async function sweep($: Engine, session: string, drop = false): Promise<void> {
  const where = await dir($)
  const own = token ? `${where}/running/${session}/${token}.json` : ''
  // A start with no usable Python has no helper to remove its own mark at its close;
  // the module removes that one file itself (its own, by its own token).
  if (drop && own && !runPython) {
    await $.fs.remove(own).catch(() => undefined)
    marked.delete(session)
    return
  }
  await helper($, 'sweep', { running: `${where}/running`, keep: drop ? '' : own, drop: drop ? own : '' }, drop ? 900 : 3000)
  if (drop) marked.delete(session)
}

// One file per event, never rewritten. Answers whether it was written; a failure is counted,
// shown to the person once, and reported in receipts and /fm-status.
// Each record names the load that wrote it (a short sign of its launch token, as the
// launch mark carries it), so the kit can tell which of two loads in one program answered.
async function record($: Engine, kind: string, session: string, data: Record<string, unknown>): Promise<boolean> {
  try {
    const now = await $.clock.now()
    seq += 1
    const name = `${iso(now).replace(/[:.]/g, '-')}_${String(seq).padStart(4, '0')}_${rand().slice(0, 6)}_${kind}.json`
    const load = textSig(await ensureToken($)) // Every record carries its load's sign
    await $.fs.write(`${await dir($)}/record/${name}`, JSON.stringify({ at: iso(now), kind, session, load, ...data }, null, 1) + '\n')
    eventsCount.set(session, (eventsCount.get(session) ?? 0) + 1) // The count is not the capped list's length
    const seen = eventsSeen.get(session) ?? []
    seen.push(kind)
    if (seen.length > 200) seen.splice(0, seen.length - 200)
    eventsSeen.set(session, seen)
    return true
  } catch (err) {
    misses.count += 1
    misses.last = `${kind}: ${short(err)}`
    if (misses.count === 1) {
      try {
        uiLog($, `Five Moves: an event could not be written to its record (${misses.last}). The holds still work. /${CMD_STATUS} shows the count.`)
      } catch {
        // nothing more can be done here
      }
    }
    return false
  }
}

const okEnded = (x: unknown): x is Ended => isObj(x) && isStr(x.hold) && isStr(x.by)
const okSideHold = (h: unknown): h is SideHold => isObj(h) && (h.move === 'pause' || h.move === 'archive')
  && isStr(h.toolUseId) && (h.agentId === undefined || okId(h.agentId))
const okBorn = (x: unknown): x is Born => isObj(x) && isStr(x.at) && Array.isArray(x.releases) && x.releases.every(isStr)
  && (x.helperHolds === undefined || (Array.isArray(x.helperHolds) && x.helperHolds.every(okSideHold)))

// What is wrong inside a state's own parts, or nothing. Every part the plugin later reads as a
// list or an object is checked here, once, so that a file that is valid JSON with one field of
// the wrong kind is a damaged file (a FAULT the person can release) and never an error halfway
// through a guard or a release. The second gate makes the same checks (fm.py, read_state).
function badPart(s: Record<string, unknown>): string | undefined {
  const optional = (x: unknown, ok: (x: unknown) => boolean) => x === undefined || ok(x)
  const h = s.hold
  if (h !== undefined && !(isObj(h) && (h.move === 'pause' || h.move === 'archive') && isStr(h.toolUseId) && isStr(h.at) && [h.agentId, h.note, h.inheritedFrom, h.foundAs, h.releasedIn, h.movedAt].every(x => optional(x, isStr)))) return 'its hold is not a hold'
  if (!optional(s.fault, isStr)) return 'its fault is not text'
  const r = s.lastRelease
  if (r !== undefined && !(isObj(r) && isStr(r.id) && isStr(r.at) && Array.isArray(r.covers) && r.covers.every(isStr))) return 'its last release is not a release'
  if (s.ended !== undefined && !(Array.isArray(s.ended) && s.ended.every(okEnded))) return 'its list of ended holds is not a list of them'
  if (!optional(s.born, okBorn)) return 'its note of what it was copied with is not one'
  if (![s.copyOwed, s.inheritedCopyOwed].every(ids => optional(ids, x => Array.isArray(x) && x.every(isStr)))) return 'its list of Archive copies owed is not a list of them'
  return undefined
}

function parseState(text: string, session: string): SessionState {
  const s: unknown = JSON.parse(text)
  if (!isObj(s) || s.session !== session) throw new Error('wrong session in state file')
  if (s.v !== V) throw new Error(`state file format ${String(s.v)}, not ${V}`)
  if (s.state !== 'ACTIVE' && s.state !== 'PAUSED' && s.state !== 'ARCHIVED' && s.state !== 'FAULT') throw new Error('unknown state')
  if (typeof s.seq !== 'number' || !Number.isSafeInteger(s.seq) || s.seq < 0) throw new Error('no sequence number')
  if (!isStr(s.updated)) throw new Error('no time of its last change')
  const bad = badPart(s)
  if (bad) throw new Error(bad)
  return s as unknown as SessionState
}

// A sequence number is a whole number from 0 to JavaScript's largest safe integer, the same rule as the helper's
// (fm.py, SEQ_MAX; the shared cases are in seq-cases.ts). After the largest the writer goes on at 1: a state is
// told apart from another by its number and its time together, never by which number is larger.
export const SEQ_MAX = Number.MAX_SAFE_INTEGER
export const nextSeq = (n: number) => (Number.isSafeInteger(n) && n >= 0 && n < SEQ_MAX ? n + 1 : 1)
const faulty = (session: string, now: string, fault: string): SessionState => ({ v: V, session, state: 'FAULT', seq: 0, updated: now, fault })

// What can still be read of a damaged state's history: the entries of its list of ended holds
// that are whole, and its note of what it was copied with. Kept on the FAULT that stands in for
// the file, so that the state written at the person's release still names the earlier
// releases. Each of them counts only with its own file on record, as ever (endedOnFile).
function salvage(text: string, session: string): { ended?: Ended[]; born?: Born } {
  try {
    const s: unknown = JSON.parse(text)
    if (!isObj(s) || s.session !== session) return {}
    const ended = Array.isArray(s.ended) ? s.ended.filter(okEnded).map(x => ({ hold: x.hold, by: x.by })) : []
    return { ...(ended.length ? { ended } : {}), ...(okBorn(s.born) ? { born: s.born } : {}) }
  } catch {
    return {}
  }
}

// What a state file held when it was read and found to be no state: its very text; or, for a
// file this module could not read at all (Claude Code lets one read be 4 MiB at most), the name
// the helper gives its bytes; or the plain fact that neither could read it. Kept beside the FAULT
// that stands in for the file (never written anywhere), so that a release can tell the damaged
// file it began with from another damaged file that took its place meanwhile. Only two files
// that neither this module nor the helper can read cannot be told apart: the plugin has nothing
// of either to compare, and a release of such a file says so.
const rawOf = new WeakMap<SessionState, string>()
const CANNOT_READ = 'cannot be read'
// The helper gave no answer about the file (it failed, or ran out of time). That is not "the
// helper cannot read it": nothing is known of such a file, so it is the same as no other file,
// not even as another one the helper gave no answer about (up to v1.8 this counted
// as CANNOT_READ, and two different large files were then one).
const NOT_ASKED = 'could not be asked'
const isNotCompared = (s: SessionState | undefined) => s !== undefined && rawOf.get(s) === CANNOT_READ
const isNotAsked = (s: SessionState | undefined) => s !== undefined && rawOf.get(s) === NOT_ASKED
// How the helper names a file this module could not read: 'bytes:' and the SHA-256 of its bytes.
// CANNOT_READ when the helper says it cannot read the file either; NOT_ASKED when it gave no
// answer that can be used.
async function bytesOf($: Engine, path: string, hurry = false): Promise<string> {
  try {
    const r = await helper<{ id?: unknown }>($, 'id', { target: path }, hurry ? 900 : 9000)
    return typeof r.id === 'string' && /^bytes:[0-9a-f]{64}$/.test(r.id) ? r.id : r.id === 'unreadable' ? CANNOT_READ : NOT_ASKED
  } catch {
    return NOT_ASKED
  }
}
const noted = (s: SessionState, raw: string): SessionState => {
  rawOf.set(s, raw)
  return s
}
const sameRaw = (a: SessionState, b: SessionState) => rawOf.get(a) !== undefined && rawOf.get(a) !== NOT_ASKED && rawOf.get(a) === rawOf.get(b)

const damaged = (text: string, session: string, now: string, err: unknown): SessionState => noted({ ...faulty(session, now, `${UNREADABLE}: ${short(err)}`), ...salvage(text, session) }, `text:${text}`)
// A state file that is there and that this module cannot read (too large for one read is one
// way). `raw` is what the helper could say of it: the name of its bytes, or CANNOT_READ.
const unreadable = (session: string, now: string, err: unknown, raw: string): SessionState => noted(faulty(session, now, `${UNREADABLE}: ${short(err)}`), raw)

// v1.23 T4 and the fourth pass (F2): Claude Code's file read puts the character U+FFFD where a file's bytes are not
// valid UTF-8 (kit T36), and the helper takes such a file as damaged. The character is also ordinary text that a note
// may hold, so this module cannot tell the two apart from the text it is given. When the character is in a file, the
// helper is asked to decode the file's very bytes strictly (utf8Of): valid bytes are read as the state they are;
// bytes that are not UTF-8 are damaged, named by their bytes so that two such files are never taken for one; with no
// answer from the helper the file is damaged (a hold is never weakened). The plugin's own writers write the character
// as the JSON escape \ufffd (jsonText), so a file the plugin wrote never needs the helper for this.
const MARK = '\uFFFD'
const jsonText = (x: unknown, indent?: number) => JSON.stringify(x, null, indent).replace(/\uFFFD/g, '\\ufffd') + '\n'
async function utf8Of($: Engine, path: string, hurry = false): Promise<true | string> {
  try {
    const r = await helper<{ id?: unknown; utf8?: unknown }>($, 'id', { target: path, utf8: true }, hurry ? 900 : 9000)
    if (r.utf8 === true) return true
    return typeof r.id === 'string' && /^bytes:[0-9a-f]{64}$/.test(r.id) ? r.id : r.id === 'unreadable' ? CANNOT_READ : NOT_ASKED
  } catch {
    return NOT_ASKED
  }
}
const NOT_UTF8 = 'the file is not valid UTF-8 text'
// Sixth pass H8 (Astra): a file whose bytes the helper could not be asked about, or could not read, is not known to be
// bad UTF-8; it is refused all the same, and said as not checked.
const NOT_CHECKED_UTF8 = "its text could not be checked: it holds the character U+FFFD, and the plugin's helper could not check the file's bytes"
const utf8Why = (k: string) => (k === NOT_ASKED || k === CANNOT_READ ? NOT_CHECKED_UTF8 : NOT_UTF8)

const readState = (text: string, session: string, now: string, isUtf8 = false): SessionState => {
  try {
    if (!isUtf8 && text.includes(MARK)) throw new Error(NOT_UTF8)
    return parseState(text, session)
  } catch (err) {
    return damaged(text, session, now, err)
  }
}

// What is on disk for a session: nothing, a state, or a FAULT when the file cannot be trusted.
async function readDisk($: Engine, session: string, now: string): Promise<SessionState | undefined> {
  if (!okId(session)) return faulty(session, now, 'unusable session id')
  const path = `${await dir($)}/sessions/${session}.json`
  if (!(await $.fs.exists(path))) return undefined
  let text: string
  try {
    text = await $.fs.read(path)
  } catch (err) {
    return unreadable(session, now, err, await bytesOf($, path))
  }
  if (text.includes(MARK)) {
    const k = await utf8Of($, path)
    if (k === true) return readState(text, session, now, true)
    // Named by what the helper said: its bytes; or that it cannot read them either; or that it gave no answer (then
    // nothing is known of the file, and it is the same as no other file). Fifth pass G6.
    return unreadable(session, now, utf8Why(k), k)
  }
  return readState(text, session, now)
}

// Replace one small file, only if it still holds what was read here. The helper compares and
// replaces under a lock the operating system holds for it alone, and drops when it exits: no
// lock is ever left behind, and nobody takes one over. When somebody else wrote first, the file
// is read again and `decide` is asked again, from what is there now. So a writer never writes
// from an older reading, however slow it is.
// A file that is there and cannot be read here is no exception. The helper is asked to name its
// bytes, and the file is replaced only if, under the lock, it still has those bytes; or, when
// the helper could not read it either, only if the helper still cannot. If somebody repaired or
// rewrote it meanwhile, this writer reads again and decides again. `decide` is told, as its
// second argument, what the helper said of a file that could not be read here. `hurry` is for the close of a session, where Claude
// Code leaves little time: a short wait for the lock and a short time for the helper.
// `aside` names where the helper keeps the file it replaces (asked after `decide`, so the
// caller can say so only for a damaged file): the old file is kept there whole, by the helper,
// under the same lock. It answers whether that was done.
async function update($: Engine, path: string, lock: string, decide: (raw: string | undefined, unread?: string, isUtf8?: boolean) => string | undefined, hurry = false, aside?: () => string | undefined): Promise<{ isWritten: boolean; isKept?: boolean }> {
  for (let attempt = 0; attempt < 6; attempt += 1) {
    let raw: string | undefined
    let expect = 'absent'
    let unread: string | undefined
    let isUtf8 = false
    if (await $.fs.exists(path)) {
      try {
        raw = await $.fs.read(path)
        expect = await sha256(raw)
        // F2: a file with the character U+FFFD in it is named by its bytes when they are not UTF-8, so that a file
        // with other bad bytes that reads as the same text is not replaced in its place.
        if (raw.includes(MARK)) {
          const k = await utf8Of($, path, hurry)
          if (k === true) isUtf8 = true
          else {
            unread = k
            expect = k === CANNOT_READ || k === NOT_ASKED ? 'unreadable' : k
          }
        }
      } catch {
        raw = '' // there, but not readable here
        unread = await bytesOf($, path, hurry)
        // (Asked for as 'unreadable', the helper replaces the file only if, under its lock, it cannot read it either.)
        expect = unread === CANNOT_READ || unread === NOT_ASKED ? 'unreadable' : unread
      }
    }
    const text = decide(raw, unread, isUtf8)
    if (text === undefined) return { isWritten: false }
    const keep = aside?.()
    // v1.24 fifth pass (G2): a helper that failed or ran out of time gave no answer, and may have replaced the file first.
    const r = await helper<{ ok: boolean; why?: string; detail?: string; aside?: boolean; ownNotClosed?: string }>($, 'put', { target: path, lock, expect, text, own: await dir($), wait: hurry ? 0.2 : 6, ...(keep ? { aside: keep } : {}) }, hurry ? 900 : 9000).catch(err => {
      throw new UnsureWrite(short(err))
    })
    if (r.ok) {
      // A folder that could not be closed to others is not a failed
      // write, but it is no longer silent: recorded when it changes, and said in /fm-status.
      const why = typeof r.ownNotClosed === 'string' && r.ownNotClosed ? r.ownNotClosed : undefined
      if (why !== ownNotClosed) {
        ownNotClosed = why
        if (why) await record($, 'own-folder-not-closed', '-', { folder: await dir($), why }).catch(() => false)
      }
      return { isWritten: true, isKept: keep ? r.aside === true : undefined }
    }
    // v1.24 sixth pass (H1): a failure other than "changed" or "busy" may come after the file was replaced (the folder's
    // sync), so it is an uncertain write, as a helper that gave no answer (G2).
    if (r.why === 'busy') throw new Error('another writer holds the lock')
    if (r.why !== 'changed') throw new UnsureWrite(`the file ${shownPlace(path)} could not be written (${r.detail ?? r.why ?? 'unknown'})`)
  }
  throw new Error('the file kept changing while this writer tried to replace it')
}

class UnsureWrite extends Error {}
// v1.24 fifth pass (G2): the session's state file as it is under the writer's lock (null: not there). Throws when it
// cannot be read so.
async function savedUnderLock($: Engine, session: string): Promise<string | null> {
  const where = await dir($)
  const r = await helper<{ ok: boolean; absent?: boolean; text?: string; why?: string }>($, 'read', { target: `${where}/sessions/${session}.json`, lock: `${where}/locks/${session}.lock`, wait: 6 }, 9000)
  if (r.ok && r.absent === true) return null
  if (r.ok && typeof r.text === 'string') return r.text
  throw new Error(r.why ?? 'unknown')
}

// The one place a session's state is written: from the state as it is on disk at that moment
// (see update), `decide` gives the next one or nothing. Every hold a release has ended stays
// listed in the state from then on.
async function changeLocked($: Engine, session: string, decide: (cur: SessionState | undefined) => SessionState | undefined): Promise<Change> {
  const now = iso(await $.clock.now())
  if (!okId(session)) return { isSaved: false, isChanged: false, state: faulty(session, now, 'unusable session id'), why: 'unusable session id' }
  const where = await dir($)
  let cur: SessionState | undefined
  let next: SessionState | undefined
  let isDamaged = false
  const kept = `${where}/damaged/${session}_${now.replace(/[:.]/g, '-')}_${rand().slice(0, 4)}.json`
  try {
    const put = await update(
      $,
      `${where}/sessions/${session}.json`,
      `${where}/locks/${session}.lock`,
      (raw, unread, isUtf8) => {
        cur = raw === undefined ? undefined : unread !== undefined ? unreadable(session, now, raw.includes(MARK) ? utf8Why(unread) : 'it is there and cannot be read', unread) : readState(raw, session, now, isUtf8)
        // A file that is there and is no state (it cannot be read, or it is damaged).
        isDamaged = cur !== undefined && cur.state === 'FAULT' && cur.seq === 0
        const want = decide(cur)
        next = want && { ...want, v: V, session, seq: nextSeq(cur?.seq ?? 0), updated: now, ended: want.ended ?? cur?.ended, born: want.born ?? cur?.born }
        return next && jsonText(next, 1)
      },
      false,
      // A damaged state file is never just written over: the helper keeps it, whole.
      () => (isDamaged ? kept : undefined),
    )
    const replacedDamaged = put.isWritten && isDamaged ? { keptAt: put.isKept ? kept : undefined } : undefined
    if (replacedDamaged) await record($, 'damaged-state-replaced', session, { keptAt: replacedDamaged.keptAt, isKept: put.isKept === true, fault: cur?.fault, to: next?.state })
    return next ? { isSaved: true, isChanged: true, state: next, replacedDamaged } : { isSaved: true, isChanged: false, state: cur ?? faulty(session, now, 'no state') }
  } catch (err) {
    return { isSaved: false, isChanged: false, state: faulty(session, now, short(err)), why: short(err), ...(err instanceof UnsureWrite ? { isUnsure: true, ...(isDamaged ? { damagedAt: kept } : {}) } : {}) }
  }
}

// A saved fault has no tool call to name it, so it is named by where it stands in the state
// file. A release lists what it ended, holds and saved faults alike.
const faultId = (s: SessionState) => `fault-${s.seq}-${s.updated}`
const heldAs = (s: SessionState | undefined): string | undefined => (s?.hold?.toolUseId ? s.hold.toolUseId : s?.state === 'FAULT' && s.seq > 0 ? faultId(s) : undefined)
// The same hold, or the same fault, as far as the person can tell.
const UNREADABLE = 'state file unreadable'
const faultKind = (s: SessionState) => ((s.fault ?? '').startsWith(UNREADABLE) ? UNREADABLE : (s.fault ?? ''))
// A saved fault is the same one only by its own identity (where it stands in the state file),
// not by its wording: two faults with one text are two faults.
// A state file that is no state (damaged, or not readable) has no identity of its own: every
// reading of it makes its time anew, and the error of the moment may be worded differently. It is
// the same one when the file still holds the very same text (or, for a file that cannot be read
// here, the very same bytes as the helper names them). Another damaged file in its place is
// another fault, whatever it was before it was damaged. Two files that not even the helper can
// read count as one: there is nothing to tell them apart by. A file the helper gave no answer
// about counts as the same as nothing (sameRaw).
// A PAUSED or ARCHIVED state with no tool-use id has nothing of its own to be told apart by either: it is the same
// one only where it stands in the state file, by its sequence number and time (tenth pass T1). ACTIVE compares as before.
const sameHold = (a: SessionState, b: SessionState) =>
  a.state === b.state &&
  (a.hold?.toolUseId ?? '') === (b.hold?.toolUseId ?? '') &&
  ((a.state !== 'PAUSED' && a.state !== 'ARCHIVED') || !!a.hold?.toolUseId || (a.seq === b.seq && a.updated === b.updated)) &&
  (a.state !== 'FAULT' || (a.seq > 0 || b.seq > 0 ? a.seq === b.seq && a.updated === b.updated : faultKind(a) === faultKind(b) && (faultKind(a) !== UNREADABLE || sameRaw(a, b))))
// The releases a state names for one hold: every entry of its list for that hold, and its
// last release if that covers it.
const namedFor = (s: SessionState | undefined, id: string): string[] => [...new Set([...(s?.ended ?? []).filter(x => x.hold === id).map(x => x.by), ...(s?.lastRelease?.covers.includes(id) ? [s.lastRelease.id] : [])])]

// THE rule for "this hold of this session has ended", used wherever a state is believed about
// it: a release the state names for that hold has its file on record (the plugin's shape, made
// in the message box), for this very session, and that file lists the hold. What the state says
// alone ends nothing; any one such release is enough (an older one whose file was lost does not
// hide a newer one).
async function endedOnFile($: Engine, session: string, s: SessionState | undefined, id: string | undefined): Promise<boolean> {
  if (!id) return false
  for (const by of namedFor(s, id)) {
    const rel = await releaseOnFile($, by)
    if (rel && rel.session === session && rel.covers.includes(id)) return true
  }
  return false
}

// Put a session into a held state (or its first state), unless the state on disk is already at
// least as strong, or a release on file has ended that very hold. Decided under the lock from
// the state as it is then. A release the state names is opened before it is believed (see
// endedOnFile): one with no file is set aside and the change is decided again.
// `since` is for a fault that has no hold to name: it is not raised over a release made after
// the comparison that found it began (the release the state named then).
export async function raise($: Engine, session: string, target: SessionState, since?: { lastRelease: string | undefined }): Promise<Change> {
  const id = heldAs(target)
  const setAside = new Set<string>()
  for (let attempt = 0; attempt < 6; attempt += 1) {
    let named: string[] = []
    const made = await change($, session, cur => {
      named = []
      if (!cur) return target
      if (RANK[target.state] <= RANK[cur.state]) return undefined
      named = (id ? namedFor(cur, id) : since && cur.lastRelease && cur.lastRelease.id !== since.lastRelease ? [cur.lastRelease.id] : []).filter(by => !setAside.has(by))
      return named.length ? undefined : target
    })
    if (!named.length) return made
    for (const by of named) {
      const rel = await releaseOnFile($, by)
      if (rel && rel.session === session && (!id || rel.covers.includes(id))) return made // ended by a release on file: nothing changes
      setAside.add(by)
    }
  }
  notRead.add(session)
  return { isSaved: false, isChanged: false, state: target, why: 'the state kept naming other releases of this hold that could not be checked' }
}

function change($: Engine, session: string, decide: (cur: SessionState | undefined) => SessionState | undefined): Promise<Change> {
  const before = queue.get(session) ?? Promise.resolve()
  // A state that does not say which Archive copies are owed keeps the list the state
  // on disk has (only a release decides it anew).
  const carried = (cur: SessionState | undefined) => {
    const next = decide(cur)
    if (!next) return next
    const owed = next.copyOwed ?? cur?.copyOwed ?? []
    const out: SessionState = { ...next }
    delete out.copyOwed
    const inherited = next.inheritedCopyOwed ?? cur?.inheritedCopyOwed
    delete out.inheritedCopyOwed
    return owed.length ? { ...out, copyOwed: owed, ...(inherited ? { inheritedCopyOwed: inherited.filter(id => owed.includes(id)) } : {}) } : out
  }
  const run = before.then(() => changeLocked($, session, carried))
  queue.set(session, run.catch(() => undefined))
  return run
}

// What the session's own conversation says: an open hold, moves whose outcome is unclear, and
// whether the history may be longer than what could be read. A copied (forked) session carries
// its parent's rows, so it carries its parent's hold.
//   - a Pause or Archive call by the main agent, answered with its receipt, is a hold
//   - a row this plugin wrote when a helper agent moved is a hold (the helper's own call sits in
//     the helper's conversation, not in this one); so is a helper's side file
//   - a hold line in a user row is a hold too, wherever it came from: the plugin cannot tell
//     its own line from the same text pasted or printed there, so the hold says how it was found
//   - a hold ends only at a release row whose release file, written by this plugin, covers it.
//     A release row is a text block that is the plugin's own release line and nothing else; the
//     same mark quoted inside other text is not one. Its file must be a release on record: the
//     current format, that id, made in the message box, and a list of the holds it ended.
//   - WHOSE release. The file must be this session's own, or one the session inherited. Claude Code
//     gives a plugin no way to learn which session a copy (fork) was made from, so "its
//     parent's release" cannot be checked as such. What can be: Claude Code itself reports a
//     new copy as one (SessionStart, source "fork") before anything else runs. The release
//     rows such a copy holds at that moment came with it, from the conversation it was copied
//     from; the plugin accepts them once, there, and writes their ids into the copy's state
//     (born). From then on only those and the session's own count. A row naming any other
//     session's release (one that turned up later, or a session the plugin did not see being
//     copied) ends nothing: the hold stands until it is released here, and says why.
//   - every hold is kept until a release covers that very hold: two holds, one release, and the
//     other still stands
// What this reads is what the next request to the model would be built from: at most 4,096
// entries, and after a compaction the summary stands in for everything before it. A hold made
// before a compaction is not here; only the state file has it (README, limits).
// v1.15. The plugin's own two marks in a conversation, as rows it names. On Claude Code 2.1.334
// a `user` row a plugin appends WAITS for the next request to the model and is stored only
// where that request carries it; by Claude Code's own notes it is lost when the program ends
// first in several ways. A held session sends no request, and a release is often the last
// thing before the person leaves: with v1.14 on 2.1.334 a helper's hold was not found again
// after the loss of the plugin's folder, and a copy made after a release was held again (the
// kit: H3 to H7, F2, F10, G24, G26). A row with a name and no text does not wait: it is
// stored at once, is read back by its name whether or not anything was sent since, and only
// this plugin can give a row a name that begins with its own. So each mark is written twice:
// the named row for the plugin, and the `user` row as before, for the agent to read and for a
// Claude Code that has no named rows (2.1.323: there the `user` row is stored at once).
// Both names are spelled out at their calls: `claude plugin validate` lists them from there.
async function markHold($: Engine, data: { move: Move; toolUseId: string; at: string; madeBy?: string }): Promise<boolean> {
  try {
    const row = await $.session.append({ message: { type: 'system', name: 'five-moves.hold', content: [], data: { v: 1, ...data } } } as never)
    return !(isObj(row) && 'deny' in row && row.deny)
  } catch {
    return false // a Claude Code without named rows, or a plugin above that refused it
  }
}
async function markRelease($: Engine, id: string): Promise<boolean> {
  try {
    const row = await $.session.append({ message: { type: 'system', name: 'five-moves.release', content: [], data: { v: 1, id } } } as never)
    return !(isObj(row) && 'deny' in row && row.deny)
  } catch {
    return false
  }
}
// Whether this
// Claude Code keeps the plugin's named rows is not guessed and not taken from a failure: it is
// tried, in every conversation, with a row of the plugin's own (`five-moves.check`) that says
// which Claude Code wrote it, and that must come back by its name. Two answers are settled:
//   yes   a check row written by THIS version of Claude Code came back, with its data. Only
//         then does an empty answer to a question by name mean "no such rows". (v1.16 also
//         said yes when the question was answered with a list and the row's write was refused,
//         and when a row written by an older Claude Code was found: both were trust without a
//         read-back.)
//   no    neither the question nor the row is known here (both refused), on a version whose
//         number can be read and is older than the one named rows were seen on. Seen on
//         2.1.323 and 2.1.331. Only there is the read by name left out.
// Everything else is "not sure", with the reason: the question answered with something that
// is not a list; the row refused; the row taken and not handed back, or handed back without
// its data; both refused on 2.1.334 or later; a version number that cannot be read (v1.16
// took that for an old version). Not sure is a conversation that cannot be read: the session
// refuses (FAULT), and the reason is shown. It is not remembered: it is tried again at the
// next look. What the check does not catch: a Claude Code that keeps the check row and loses
// or changes the other rows; only the kit shows that.
const NAMED_FROM = [2, 1, 334]
type Kept = 'yes' | 'no'
type NotSure = { unsure: string }
const keptBy = new Map<string, Kept>() // per session: each conversation is tried by itself
const checkFailed = new Set<string>() // Sessions where the check row failed and has not passed yet
const keptTry = new Map<string, Promise<Kept | NotSure>>()
// On a Claude Code that takes the check row and does not hand it back, every look
// wrote another row, at every prompt and every tool call. At most CHECK_ROWS are written per
// conversation in one run of the program; after that the question is still asked at each look,
// and the answer stays "not sure" until a row comes back.
const CHECK_ROWS = 3
const checkRows = new Map<string, number>()
const numbers = (version: string): number[] | undefined => {
  // The whole text must be the number. v1.17 read only its start, so
  // "2.1.331garbage" counted as the old version 2.1.331.
  const m = /^(\d+)\.(\d+)\.(\d+)$/.exec(version.trim())
  return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : undefined
}
async function tryNamed($: Engine, session: string): Promise<Kept | NotSure> {
  let version: string
  try {
    const v = await $.session.version()
    version = String(v.base ?? v.version)
  } catch (err) {
    return { unsure: `this Claude Code did not give its version (${short(err)})` }
  }
  const ask = async (): Promise<boolean | 'threw' | 'not-a-list'> => {
    try {
      const rows = (await $.session.messages({ name: 'five-moves.check' } as never)) as unknown
      if (!Array.isArray(rows)) return 'not-a-list'
      return rows.some(r => isObj(r) && r.name === 'five-moves.check' && isObj(r.data) && r.data.claude === version)
    } catch {
      return 'threw'
    }
  }
  const first = await ask()
  if (first === true) return 'yes'
  if (first === 'not-a-list') return { unsure: 'the question for the check row was answered with something that is not a list' }
  const written = checkRows.get(session) ?? 0
  if (first === false && written >= CHECK_ROWS) return { unsure: `Claude Code took the check row ${written} times and did not hand it back with its data` }
  // The cap holds when the question fails too. v1.20 wrote one more accepted
  // row at every look while the question threw (a row that was taken is no sign of "no named rows",
  // so nothing is lost by not writing it).
  if (first === 'threw' && written >= CHECK_ROWS) return { unsure: `the question for the check row failed, and Claude Code had taken the check row ${written} times` }
  let isWritten = false
  try {
    const row = await $.session.append({ message: { type: 'system', name: 'five-moves.check', content: [], data: { v: 2, claude: version } } } as never)
    isWritten = !(isObj(row) && 'deny' in row && row.deny)
  } catch {
    isWritten = false
  }
  if (first === 'threw' && !isWritten) {
    // The question and the row both refused: a Claude Code without named rows, if its number
    // can be read and is old enough to be one.
    const parts = numbers(version)
    if (!parts) return { unsure: `the question for the check row and the row itself were both refused, and this Claude Code's version ("${short(version)}") cannot be read as a number, so it cannot be taken for an old version` }
    if (atLeast(version, NAMED_FROM)) return { unsure: `the question for the check row and the row itself were both refused, on Claude Code ${version}, which has named rows` }
    return 'no'
  }
  if (isWritten) checkRows.set(session, written + 1)
  if (!isWritten) return { unsure: first === 'threw' ? 'the question for the check row failed' : 'Claude Code refused to save the check row, so it could not be read back' }
  const second = await ask()
  if (second === true) return 'yes'
  return { unsure: second === false ? 'Claude Code took the check row and did not hand it back with its data' : 'the check row was written and could not be read back' }
}
async function namedKept($: Engine, session: string): Promise<Kept | NotSure> {
  const settled = keptBy.get(session)
  if (settled) return settled
  let trying = keptTry.get(session)
  if (!trying) {
    trying = tryNamed($, session).finally(() => keptTry.delete(session))
    keptTry.set(session, trying)
  }
  const now = await trying
  const before = JSON.stringify(checkMark(session))
  if (typeof now === 'string') {
    keptBy.set(session, now)
    checkFailed.delete(session)
  } else checkFailed.add(session)
  // The second gate reads the result from this launch's mark: written again when it changed.
  if (JSON.stringify(checkMark(session)) !== before && marked.has(session)) await markRunning($, session).catch(() => undefined)
  return now
}
// The data of the rows of one name. Only rows that carry that very name are taken. A read that
// fails is thrown on to the caller: only a list is an answer.
// A row that carries the name is handed on whatever its data is; the caller says what a
// row it cannot understand means (a hold: not readable; a release: nothing).
async function marks($: Engine, name: 'five-moves.hold' | 'five-moves.release'): Promise<Array<{ data: unknown; uuid?: string }>> {
  const rows = (await $.session.messages({ name } as never)) as unknown
  if (!Array.isArray(rows)) throw new Error(`the plugin's named rows (${name}) could not be read`)
  return rows.filter(r => isObj(r) && r.name === name).map(r => ({ data: (r as { data?: unknown }).data, uuid: typeof (r as { uuid?: unknown }).uuid === 'string' ? (r as { uuid: string }).uuid : undefined }))
}

async function lineage($: Engine, session: string, birth?: Born | 'fork'): Promise<Lineage> {
  const rows = await $.session.messages({ as: 'api' })
  const where = await dir($)
  // (Fourth pass F14: only the blocks that have text are joined, as the two Python readers join them; a picture
  // before the text no longer puts a space in front of it.)
  const textOf = (v: unknown): string =>
    typeof v === 'string' ? v : Array.isArray(v) ? v.filter(b => b && typeof b === 'object' && typeof (b as { text?: unknown }).text === 'string').map(b => (b as { text: string }).text).join(' ') : ''
  // A tool call's id -> the text it was answered with, and whether that answer can be a move's receipt.
  // v1.23 T1 (Mistral 1): one rule for a receipt in all three readers (here, fm.py archives_held, reading.py): a
  // tool_result in a user row, not marked as an error, whose text begins "Paused." or "Archived.". The plugin's own
  // receipts are always so. An answer that is not (an error, a row of another role) leaves the move unclear, which
  // holds the session as well (FAULT until the person's release): the hold is never weaker for it.
  // Fourth pass F14: where one call has more than one answer, any answer that is a receipt counts (as in the Python
  // readers); the "changed nothing" answer is the plugin's own refusal of a move: a user row whose text ends with the mark.
  const answers = new Map<string, { receipts: Set<string>; unchanged: boolean }>()
  for (const row of rows) {
    for (const b of row.content) {
      if (b.type === 'tool_result' && typeof b.tool_use_id === 'string') {
        const text = textOf(b.content)
        const word = row.role === 'user' && (b as { is_error?: unknown }).is_error !== true ? /^(Paused|Archived)\./.exec(text)?.[1] : undefined
        const unchanged = row.role === 'user' && text.trimEnd().endsWith(NO_CHANGE)
        const had = answers.get(b.tool_use_id)
        if (!had) answers.set(b.tool_use_id, { receipts: new Set(word ? [word] : []), unchanged })
        else {
          if (word) had.receipts.add(word)
          had.unchanged = had.unchanged && unchanged // every answer must be the plugin's "changed nothing"
        }
      }
    }
  }
  const helpers = new Map<string, string>() // an Agent call's id -> the helper's agent id
  for (const row of await $.session.messages()) {
    for (const use of row.toolUses) {
      const agentId = (use as { agentId?: unknown }).agentId
      if (typeof agentId === 'string' && okId(agentId)) helpers.set(use.tool_use_id, agentId)
    }
  }
  let open: Hold[] = []
  let unclear: string[] = []
  const releases: SeenRelease[] = []
  const borrowed: string[] = []
  const elsewhere: SeenRelease[] = []
  const now = iso(await $.clock.now()) // when the hold was found; the move's own time is not in the conversation
  const raise = (move: Move, toolUseId: string, foundAs: Hold['foundAs'], agentId?: string, movedAt?: string) => {
    const had = open.find(h => h.toolUseId === toolUseId)
    if (!had) open.push({ move, at: now, toolUseId, agentId, inheritedFrom: 'conversation', foundAs, ...(movedAt ? { movedAt } : {}) })
    else {
      if (had.foundAs === 'note' && foundAs === 'call') had.foundAs = 'call' // the call itself was read too
      if (movedAt && !had.movedAt) had.movedAt = movedAt
      if (agentId && !had.agentId) had.agentId = agentId // (F9: a line read first names no author; a later record may)
    }
  }
  // One release row, by the id it names: it ends the holds its file covers, if it has a file on
  // record and is this session's own or one the session inherited.
  const release = async (id: string | undefined): Promise<void> => {
    if (!id || releases.some(r => r.id === id)) return
    const rel = await releaseOnFile($, id)
    if (!rel) return // no such release on record: every hold stands
    const covers = (x: string) => rel.covers.includes(x)
    if (rel.session !== session) {
      if (birth !== 'fork' && !birth?.releases.includes(rel.id)) {
        // Another session's release, and not one this session was copied with: it ends
        // nothing here. Remembered, so that the hold can say where it was released.
        if ((open.some(h => covers(h.toolUseId)) || unclear.some(covers)) && !elsewhere.some(r => r.id === rel.id)) elsewhere.push(rel)
        return
      }
      if (!borrowed.includes(rel.id)) borrowed.push(rel.id)
    }
    releases.push(rel)
    open = open.filter(h => !covers(h.toolUseId))
    unclear = unclear.filter(x => !covers(x))
  }
  // The plugin's own named rows have no place among the other rows, so: a named hold is
  // raised before anything else is read, and the named releases are applied after everything.
  // A release ends only the holds its file lists, so reading it late ends nothing it should not.
  const named = await namedKept($, session)
  if (typeof named !== 'string') throw new Error(`the plugin ${CHECK_FAILS}: ${named.unsure}`)
  const hasNamed = named !== 'no'
  const holdRows = hasNamed ? await marks($, 'five-moves.hold') : []
  // A fork keeps the side-file moves it saw, even if the shared files are later overwritten.
  if (birth && birth !== 'fork') {
    for (const h of birth.helperHolds ?? []) raise(h.move, h.toolUseId, 'helper-file', h.agentId)
  }
  for (const [i, { data: d, uuid }] of holdRows.entries()) {
    // A row under the plugin's hold name that cannot be understood is not a hold
    // that is not there (v1.16 passed it over). Something moved, unknown what: the session
    // refuses (FAULT) until the person's release, which covers it by its place among the
    // plugin's hold rows (rows are only ever added, so the place does not change).
    if (!(isObj(d) && (d.move === 'pause' || d.move === 'archive') && typeof d.toolUseId === 'string' && /^[A-Za-z0-9_-]{1,128}$/.test(d.toolUseId))) {
      // By the row's own id where it has a usable one. Its place alone could
      // come again after a compaction (earlier rows gone), and an old release would then
      // cover a new row.
      unclear.push(`named-hold-${uuid && /^[A-Za-z0-9_-]{1,128}$/.test(uuid) ? uuid : i}`)
      continue
    }
    raise(d.move, d.toolUseId, 'note', typeof d.madeBy === 'string' && okId(d.madeBy) ? d.madeBy : undefined, stampMs(d.at) !== undefined ? String(d.at) : undefined)
  }
  for (const row of rows) {
    for (const b of row.content) {
      if (row.role === 'assistant' && b.type === 'tool_use' && (b.name === TOOL_PAUSE || b.name === TOOL_ARCHIVE)) {
        const id = typeof b.id === 'string' ? b.id : ''
        const answer = answers.get(id)
        if (answer !== undefined && answer.unchanged && !answer.receipts.size) continue // the session was already held; this call changed nothing
        // Answered with the receipt, or not answered yet: a hold. Answered with anything else
        // (a guard that failed, another plugin's refusal, an error): the outcome is unclear.
        if (answer === undefined || answer.receipts.has(b.name === TOOL_ARCHIVE ? 'Archived' : 'Paused')) raise(b.name === TOOL_ARCHIVE ? 'archive' : 'pause', id, 'call')
        else unclear.push(id)
      } else if (row.role === 'assistant' && b.type === 'tool_use' && typeof b.id === 'string' && helpers.has(b.id)) {
        const agentId = helpers.get(b.id) as string
        const side = `${where}/helper-holds/${agentId}.json`
        if (!(await $.fs.exists(side))) continue // this helper left no side file; its row, if it moved, is read below
        try {
          const made = JSON.parse(await $.fs.read(side)) as { session?: unknown; move?: string; toolUseId?: string; madeBy?: unknown }
          // Older files name no writer and may be the only evidence of a hold.
          if (birth !== 'fork' && okId(made.session) && made.session !== session) continue
          if (typeof made.toolUseId !== 'string') throw new Error('no tool call id')
          // Fourth pass F9: the author is the helper the file names as the one that moved (a helper of a helper writes
          // its own id into its ancestors' files too); a file that names none gives no author.
          raise(made.move === 'archive' ? 'archive' : 'pause', made.toolUseId, 'helper-file', typeof made.madeBy === 'string' && okId(made.madeBy) ? made.madeBy : undefined)
        } catch {
          unclear.push(`helper-${agentId}`) // a side file that cannot be read: something moved, unknown what
        }
      } else if (row.role === 'user' && b.type === 'text') {
        const text = textOf(b.text)
        for (const m of text.matchAll(HOLD_MARK)) raise(m[1] === 'archive' ? 'archive' : 'pause', m[2] ?? '', 'line')
        for (const own of ownRows(text)) await release(RELEASE_ROW.exec(own)?.[1])
      } else if (row.role === 'user' && b.type === 'tool_result') {
        // On Claude Code 2.1.334 a helper's hold line stands here, after the tool's own
        // output. Only hold lines are read here, never a release.
        for (const m of textOf(b.content).matchAll(HOLD_MARK)) raise(m[1] === 'archive' ? 'archive' : 'pause', m[2] ?? '', 'line')
      }
    }
  }
  // (A release row that cannot be understood ends nothing.)
  for (const d of hasNamed ? await marks($, 'five-moves.release') : []) await release(isObj(d.data) && typeof d.data.id === 'string' ? d.data.id : undefined)
  for (const h of open) h.releasedIn = elsewhere.find(r => r.covers.includes(h.toolUseId))?.session
  // The strongest hold still open; of two equally strong, the earlier one.
  const hold = open.find(h => h.move === 'archive') ?? open[0]
  return { hold, open, unclear, isTruncated: rows.length >= HISTORY_CAP, releases, borrowed, elsewhere }
}

// A release on record: the file the plugin wrote when the person released, read and checked.
// Anything else in its place (an empty object, another format, another id) is no release.
// The id is checked before anything is read: it is what the plugin itself makes (letters and
// digits), so a name with a path in it, from a state file or a row, never reaches the disk.
async function releaseOnFile($: Engine, id: string): Promise<SeenRelease | undefined> {
  if (!okRelease(id)) return undefined
  try {
    const rel = JSON.parse(await $.fs.read(`${await dir($)}/releases/${id}.json`)) as { v?: unknown; id?: unknown; session?: unknown; covers?: unknown; origin?: unknown; at?: unknown }
    if (!isObj(rel) || rel.v !== V || rel.id !== id || !okId(rel.session) || typeof rel.at !== 'string' || rel.origin !== 'composer') return undefined
    if (!Array.isArray(rel.covers) || !rel.covers.every(x => typeof x === 'string')) return undefined
    return { id, session: rel.session as string, covers: rel.covers as string[] }
  } catch {
    return undefined
  }
}

// A session with no state file: a new session, a copy of another, or one whose file was lost.
// Its state comes from its conversation. When that cannot settle it, the answer is FAULT.
async function firstSeen($: Engine, session: string, now: string): Promise<SessionState> {
  let want: SessionState
  notRead.delete(session)
  try {
    // A session Claude Code has just reported as a new copy: the release rows it holds now
    // came with it (see lineage). Any other session with no state: its own releases only.
    const isCopy = copiedNow.has(session)
    const lin = await lineage($, session, isCopy ? 'fork' : undefined)
    if (lin.hold) want = { v: V, session, state: stateOf(lin.hold.move), seq: 0, updated: now, hold: lin.hold }
    else if (lin.unclear.length) want = faulty(session, now, NO_OUTCOME)
    else if (lin.isTruncated) want = faulty(session, now, TOO_LONG)
    else want = { v: V, session, state: 'ACTIVE', seq: 0, updated: now }
    if (isCopy) {
      const helperHolds = lin.open.filter(h => h.foundAs === 'helper-file').map(({ move, toolUseId, agentId }) => ({ move, toolUseId, agentId }))
      want.born = { at: now, releases: lin.borrowed, ...(helperHolds.length ? { helperHolds } : {}) }
    }
  } catch (err) {
    notRead.add(session)
    want = faulty(session, now, `conversation unreadable: ${short(err)}`)
  }
  // Under the lock. If another first reader has made the state meanwhile, what this one found is
  // still weighed against it: a hold or a doubt found here raises a lower state, unless a
  // release on file has ended that very hold.
  const made = await raise($, session, want)
  if (!made.isSaved) {
    // Nothing could be saved. A hold already in force here is never replaced by something weaker.
    const kept = want.state === 'ACTIVE' ? faulty(session, now, `${CANNOT_SAVE} (${made.why ?? 'unknown'})`) : want
    const prev = mem.get(session)
    if (prev && !prev.fault?.startsWith(CANNOT_SAVE) && RANK[prev.state] >= RANK[kept.state]) return prev
    mem.set(session, kept)
    return kept
  }
  // Saved: the report that this session is a new copy has done its one job. If the state file
  // is lost later in this same launch, the session is no longer "a copy made just now", and no
  // second list of releases it was copied with is written.
  copiedNow.delete(session)
  if (made.isChanged && made.state.state !== 'ACTIVE') await record($, 'inherited', session, { state: made.state.state, hold: made.state.hold, fault: made.state.fault })
  return made.state
}

// A session with a state file, on its first use in this process: compare the file with the
// conversation. A hold the conversation shows, which no release on file covers, wins over a
// lower saved state (a save that failed before a restart, or a file changed from outside).
// When the comparison cannot settle the state, a saved ACTIVE becomes FAULT:
//   - the conversation cannot be read (tried twice)
//   - the conversation is longer than can be read back, unless the plugin's own row of the very
//     release the state file names is among what was read, with its file on record for this
//     session: then everything since that release was read, and what came before it ended
//     with it. A quote of that row inside other text does not count (see lineage).
// A state file that is there and is no state (FAULT with no sequence number) is not compared:
// nothing can be read from it to compare. Its first look is then NOT finished (see lookOnce):
// when the file reads as a state again, that state is compared before it is believed.
async function compare($: Engine, session: string, s: SessionState, now: string): Promise<SessionState> {
  notRead.delete(session)
  if (s.state === 'ARCHIVED' || (s.state === 'FAULT' && s.seq === 0)) {
    notRead.add(session) // nothing was read: when the file says something else, that is compared before it is believed
    // An ARCHIVED session opened by /resume inside a running program (no
    // session.start) is checked too, before its first refusal, so that the refusal names the
    // right way out. Nothing about the hold depends on it: ARCHIVED stays ARCHIVED.
    // A damaged state file (FAULT, no sequence number) the same way.
    await namedKept($, session).catch(() => undefined)
    return s
  }
  let lin: Lineage | undefined
  let unreadable = ''
  for (let attempt = 0; attempt < 2 && !lin; attempt += 1) {
    try {
      lin = await lineage($, session, s.born)
    } catch (err) {
      unreadable = short(err)
    }
  }
  // The state file's own word that a hold was released is not enough: the release must also
  // have its file, for this session, covering that hold (endedOnFile).
  const covered = (id: string) => endedOnFile($, session, s, id)
  let want: SessionState | undefined
  if (!lin) {
    notRead.add(session)
    // A held session whose conversation could not be read is checked
    // here too (the read that failed is where the check is made otherwise), so that its first
    // refusal names the right way out.
    if (s.state !== 'ACTIVE') await namedKept($, session).catch(() => undefined)
    if (s.state === 'ACTIVE') want = faulty(session, now, `the conversation could not be read (${unreadable}), so it could not be compared with the saved state`)
  } else {
    const left: Hold[] = []
    for (const h of lin.open) if (!(await covered(h.toolUseId))) left.push(h)
    const open = left.find(h => h.move === 'archive') ?? left[0]
    const unclear: string[] = []
    for (const id of lin.unclear) if (!(await covered(id))) unclear.push(id)
    // A history too long to read whole is settled only by the very release the state names:
    // its row among what was read, its file for this session, and that file covering every
    // hold the state says that release ended.
    // On a Claude Code with named rows that row is read by its name, however long the
    // history is, and so is the named row of every move made since (they are raised in
    // `lineage` whether or not their calls are within reach). So there a long history no longer
    // asks for one more release at each launch. Left: a move made after that release by a
    // Claude Code without named rows, then 4,096 entries, then an old state file put back.
    const last = s.lastRelease
    const isSettled = !lin.isTruncated || (last !== undefined && lin.releases.some(r => r.id === last.id && r.session === session && last.covers.every(c => r.covers.includes(c))))
    if (open && RANK[stateOf(open.move)] > RANK[s.state]) want = { v: V, session, state: stateOf(open.move), seq: 0, updated: now, hold: open }
    else if (unclear.length && s.state === 'ACTIVE') want = faulty(session, now, NO_OUTCOME)
    else if (!isSettled && s.state === 'ACTIVE') want = faulty(session, now, TOO_LONG)
  }
  if (!want) return s
  const target = want
  // Under the lock, from the state as it is now. A release the person made while this
  // comparison was reading stands: an old comparison never brings back what was released.
  // That release, too, counts only with its file (see raise).
  const made = await raise($, session, target, { lastRelease: s.lastRelease?.id })
  if (!made.isSaved) {
    mem.set(session, target)
    return target
  }
  if (made.isChanged) {
    await record($, 'recovered', session, {
      from: s.state,
      to: made.state.state,
      hold: made.state.hold,
      fault: made.state.fault,
      why: target.hold ? 'the conversation shows a hold that the saved state did not' : 'the saved state could not be compared with the conversation',
    })
  }
  return made.state
}

// The one place a session's state is read. It never answers ACTIVE on a doubt.
// A hold, or a saved fault, this program has seen does not go away because the file changed:
// only a release on record ends it (made here, or in another program on the same session,
// however many releases ago).
// `fresh`: read the tool list anew for this very answer (every prompt and every request to the
// model is judged on the list as it is then; other guards go by a reading at most two seconds old).
async function load($: Engine, fresh = false): Promise<SessionState> {
  await settledPython($)
  clockSeen = await $.clock.now().catch(() => clockSeen)
  const s = await loadState($, fresh)
  // Read each time for an archived session, as the second gate
  // does (another window may have copied it, or archived it again), and forgotten once it is not.
  if (s.state === 'ARCHIVED') copyKnown.set(s.session, await copyStatus($, s.session).then(st => st ?? 'none', () => 'unreadable' as const))
  else copyKnown.delete(s.session)
  showHold($, s)
  return s
}
async function loadState($: Engine, fresh: boolean): Promise<SessionState> {
  // The person's commands and the agent's moves, if they could not be made at the start: tried
  // again here.
  // A failure is tried again at the very next guard, and from the second failure in a row at
  // most every three seconds.
  const clock = await $.clock.now()
  if (!(hasRelease && hasStatus && hasReport && hasOpen && hasHelp) && clock - commandsTried >= (commandFailures < 2 ? 0 : 3000)) await registerCommands($)
  if (!(hasPause && hasArchive) && clock - toolsTried >= (toolFailures < 2 ? 0 : 3000)) await registerTools($)
  // A guard that asked for a fresh reading decides on the reading it asked for, kept here across the
  // awaits below: another guard's reading that comes back meanwhile does not change this one's answer
  // (v1.23). A guard that did not ask goes by the last reading that came back, as before.
  const madeBefore = toolsMade
  const own = fresh || leftOut === undefined || clock - leftOutRead >= 2000 ? await readOffered($) : undefined
  let reading = fresh ? own : undefined
  let s = await loadFromDisk($)
  // The moves were made by another guard after this reading began, and it found one missing: it may be of the
  // list before they were made, so it is read again, once, for this guard. The state is then read from disk
  // again too (fourth pass F16): a hold another window saved during that wait is not missed by this guard.
  if (fresh && reading?.length && toolsMade !== madeBefore) {
    reading = await readOffered($)
    s = await loadFromDisk($)
  }
  const before = seen.get(s.session)
  if (before && RANK[s.state] < RANK[before.state]) {
    // The hold, or the saved fault, this program saw: over only if a release on file ended it.
    if (!(await endedOnFile($, s.session, s, heldAs(before)))) {
      if (!mem.has(s.session)) await record($, 'state-lowered-without-release', s.session, { saw: before.state, found: s.state })
      mem.set(s.session, before)
      under.set(s.session, s) // what stands on disk beneath it now: the person's release ends that too
      return before
    }
  }
  // (A held state that names no hold is remembered too: with nothing to name, no release file
  // can show it ended elsewhere, so it ends in this program only at a release made here.)
  if (s.state === 'PAUSED' || s.state === 'ARCHIVED' || (s.state === 'FAULT' && s.seq > 0)) seen.set(s.session, s)
  else if (s.state === 'ACTIVE') seen.delete(s.session)
  // A launch whose second gate could never pass (no helper, or a starter between Claude Code
  // and Python) says so itself, with what to do about it.
  // A session that is held, or has a saved fault, keeps its own refusal.
  const broken = noProof()
  if (broken && (s.state === 'ACTIVE' || (s.state === 'FAULT' && s.seq === 0))) return { ...faulty(s.session, iso(clock), 'the second gate cannot prove this launch'), unready: broken }
  // A session that can work must be able to pause and to archive: while the two moves are not
  // both there in this launch (not made, or left out by the tool settings), an active session
  // refuses ordinary work.
  if (s.state === 'ACTIVE' && !hasBothMoves(reading)) return { ...faulty(s.session, iso(clock), NO_MOVES), unready: notReady(reading) }
  return s
}

// `reading`: a guard's own reading of the tool list (see loadState); without one, the last reading that came back.
const hasBothMoves = (reading: string[] | undefined = leftOut) => hasPause && hasArchive && reading !== undefined && reading.length === 0

// Whether this Claude Code's tool list has both moves right now. The list is what the model is
// offered in this session, after the person's tool settings (a --disallowedTools flag, a deny
// rule). A list that cannot be read counts as "not both", whatever an earlier reading said.
// The shared answer is replaced only when this reading has come back, in one step. The reading is also
// handed back to the guard that asked for it.
async function readOffered($: Engine): Promise<string[]> {
  leftOutRead = await $.clock.now().catch(() => 0)
  let found: string[]
  try {
    const names = new Set((await $.tool.list()).map(t => t.name))
    found = [TOOL_PAUSE, TOOL_ARCHIVE].filter(name => !names.has(name))
  } catch {
    found = ['the tool list could not be read']
  }
  leftOut = found
  return found
}

// A session's first look in this process is made once. A second caller that arrives while it is
// under way waits for the same answer; it is marked done only when it is, and only when it
// really was a look: one that read the conversation. Up to v1.17 a look whose
// read had failed was marked done all the same. Then another window's release of the FAULT that
// look had saved was believed here with the conversation never read (a named-only hold was
// passed over), and a hold only the conversation showed was ended by a release that named
// another. Now such a look is made again at the next reading, until one reads the conversation.
function lookOnce(session: string, look: () => Promise<SessionState>): Promise<SessionState> {
  let first = firstLook.get(session)
  if (!first) {
    first = look()
      .then(s => {
        if (!notRead.has(session)) compared.add(session)
        return s
      })
      .finally(() => firstLook.delete(session))
    firstLook.set(session, first)
  }
  return first
}

// An archived session: its copy is checked again at close, and finished from here if owed.
async function follow($: Engine, session: string): Promise<void> {
  watched.add(session)
  try {
    const st = await copyStatus($, session)
    copyKnown.set(session, st ?? 'none')
    if (!st || st.status === 'owed') copyOpen.add(session)
  } catch {
    copyKnown.set(session, 'unreadable')
    copyOpen.add(session) // a status that cannot be read: the copy is taken as owed
  }
}

async function loadFromDisk($: Engine): Promise<SessionState> {
  const session = await $.session.id()
  const now = iso(await $.clock.now())
  if (!okId(session)) return faulty(session, now, 'unusable session id')
  try {
    await markRunning($, session)
  } catch (err) {
    return faulty(session, now, `the plugin cannot write its files (${short(err)})`)
  }
  const clock = await $.clock.now()
  let s = await readDisk($, session, now)
  if (!s) {
    // No state file. A state that could not be saved stays in force in this process; saving
    // is tried again at most every three seconds.
    const held = mem.get(session)
    if (held && !firstLook.has(session) && clock - (memTried.get(session) ?? 0) < 3000) return held
    s = await lookOnce(session, () => {
      memTried.set(session, clock)
      return firstSeen($, session, now)
    })
    // An Archive found again in the conversation, with no state file, is followed
    // like any other. v1.16 set this up only where a state file was there.
    if (s.state === 'ARCHIVED') await follow($, session)
  } else if (!compared.has(session)) {
    const onDisk = s
    s = await lookOnce(session, () => compare($, session, onDisk, now))
    if (s.state === 'ARCHIVED') await follow($, session)
  }
  const unsaved = mem.get(session)
  if (!unsaved || unsaved === s) {
    under.delete(session)
    return s
  }
  if (RANK[s.state] >= RANK[unsaved.state] || (unsaved.fault?.startsWith(CANNOT_SAVE) && s.seq > 0)) {
    mem.delete(session) // what is on disk now is at least as strong
    under.delete(session)
    return s
  }
  // The person released that very hold meanwhile, in another window: it is over. A hold that
  // could not be saved is never written back over its own release.
  // (Only with that release's file on record: what the state says alone ends nothing.)
  if (await endedOnFile($, session, s, heldAs(unsaved))) {
    mem.delete(session)
    under.delete(session)
    if (heldAs(seen.get(session)) === heldAs(unsaved)) seen.delete(session)
    return s
  }
  // A hold that could not be saved over the state on disk: in force here, saved when possible.
  if (s.seq > 0 && clock - (memTried.get(session) ?? 0) >= 3000) {
    memTried.set(session, clock)
    const made = await raise($, session, unsaved)
    if (made.isSaved) {
      mem.delete(session)
      under.delete(session)
      return made.state
    }
  }
  under.set(session, s) // what stood on disk beneath the unsaved hold when the person was last answered
  return unsaved
}

// How a hold is ended, said the same way by both guards (fm.py has the same words).
// Typed /fm-release is the way. Up to v1.20 every message also offered "a click on a link in the
// conversation that carries it". No such link was seen in Claude Code 2.1.335 or 2.1.336; if a
// later Claude Code draws one, a click would count, because the plugin cannot tell it from
// typing. That stays one line in the pages' limits; no message offers it.
const GO_ON = `Type /${CMD_RELEASE} to go on.`
// One story for an Archive, in both guards: archived, the copy's state, and
// then a new session, or this one reopened by /fm-release.
const GO_ON_ARCHIVED = `Type /clear for a new session, or /${CMD_RELEASE} to reopen this one.`
// A Claude Code that fails the plugin's check of its named rows.
// The plugin cannot tell there whether a hold stands, so work stays refused,
// and a release changes nothing. The words say so, and name the way out.
const CHECK_FAILS = 'could not make sure that its named rows are kept'
const CHECK_HOW = `While this Claude Code fails the plugin's check of its saved moves, work stays refused in this session, and /${CMD_RELEASE} does not bring it back. The way out is /exit. If it keeps coming back, use Claude Code ${TESTED_ON} (the newest version the plugin was tested on), or start Claude Code without the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).`
const NO_COMMANDS = `The release command is not available in this launch, because the plugin could not finish starting. Leave with /exit and start Claude Code again; if this comes back, repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).`
const STILL_RUNNING = 'Not stopped: work that was already running can finish (a shell command runs to its end; a helper agent gets no further step).'
// The pause and archive notice keeps the short form; the long one is in /fm-status details.
const STILL_RUNNING_SHORT = 'Work already running can finish.'
const BY_LINE = 'because its conversation contains a Five Moves hold line. The plugin writes that line when a helper agent chooses Pause or Archive; the same line pasted or printed into the conversation has the same effect, and the plugin cannot tell the two apart'

// What happened to a message that was turned away. It is not sent to
// the agent and not queued; the person is told so in plain words, by both gates in the same words.
// Claude Code puts a dropped message back in the message box, and a command
// typed after it is not by itself. Said where the person reads when stuck.
const NOT_KEPT = `Your message was not sent to the agent and is not queued. If it is back in the message box, clear the box first (for example with Ctrl+U), then type /${CMD_RELEASE} by itself. Send your message again after the release if you still want it.`
// What the person can do about a hold. It never names a command that does not exist.
const DELIVERY_NOT_KEPT = 'This delivery was not sent to the agent and is not queued. It has to be sent again after the release if it is still wanted.'
// Where a release is not the way back to work (the check fails, there is
// no release command, the launch is not ready), "after the release" is not said.
const NOT_KEPT_LATER = 'Your message was not sent to the agent and is not queued. If it is back in the message box, clear the box before you type anything else. Send it again once this session takes work again, if you still want it.'
const DELIVERY_NOT_KEPT_LATER = 'This delivery was not sent to the agent and is not queued. It has to be sent again once this session takes work again, if it is still wanted.'
const canRelease = () => hasRelease || typedHere()
const releaseHelps = (s: SessionState) => !s.unready && canRelease() && !noProof() && !isCheckBad(s)
const notKept = (s: SessionState) => here(releaseHelps(s) ? NOT_KEPT : NOT_KEPT_LATER)
const deliveryNotKept = (s: SessionState) => (releaseHelps(s) ? DELIVERY_NOT_KEPT : DELIVERY_NOT_KEPT_LATER)
// A command is named to the person only where it works in this launch:
// made, and with the second gate able to prove this launch (else it turns every prompt away).
// While no Python passed in this load, the plugin starts none, and /fm-status is
// answered by this module alone (Claude Code 2.1.336 starts no command hook for it: kit G38).
// The same holds while a Python passed and the proof of the launch fails: the typed
// command is answered by this module's command handler, which needs no proof, and Claude Code starts no
// command hook for it (G38 shows the hook is not started for /fm-status whatever the Python setting is,
// so the route does not depend on it). So /fm-status is named wherever it was made.
const canStatus = () => hasStatus || typedHere()
const canOpen = () => hasOpen || typedHere()
// The state's own name FAULT stays in the record and in "details"; to
// the person it is "needs attention".
const isState = (st: string) => (st === 'FAULT' ? 'needs attention' : `is ${st}`)
const isStillState = (st: string) => (st === 'FAULT' ? 'still needs attention' : `is still ${st}`)
const isNowState = (st: string) => (st === 'FAULT' ? 'now needs attention' : `is now ${st}`)

// The way out, decided in one place for every message, the move's
// own receipt included. While this Claude Code fails the plugin's check in this conversation,
// /fm-release changes nothing, so it is not named. A saved FAULT whose text tells of that check
// counts only while this run has not checked the conversation since: once the check has passed
// here, the old text no longer decides (v1.20 kept advising /exit after it had passed).
function isCheckBad(s: SessionState): boolean {
  return checkFailed.has(s.session) || (!keptBy.has(s.session) && (s.fault ?? '').includes(CHECK_FAILS))
}
// A held session whose launch has no usable Python cannot be released (the
// second gate turns the command away), so it is not told to type /fm-release. It is told it is still
// held, and the Python step. The helper says the same words (fm.py held_setup).
const heldSetup = (state: string, setup: string, copy = '') =>
  `Five Moves: this session is still ${state === 'ARCHIVED' ? 'archived' : 'paused'}, so it takes no prompts or tool calls.${copy}\n/${CMD_RELEASE} cannot end that until the plugin's Python is put right. ${setup}`
function wayOut(s: SessionState): string {
  const setup = noProof()
  if (setup) return s.state === 'PAUSED' || s.state === 'ARCHIVED' ? `/${CMD_RELEASE} cannot end that until the plugin's Python is put right. ${setup}` : setup
  if (!canRelease()) return here(NO_COMMANDS)
  if (isCheckBad(s)) return here(CHECK_HOW)
  return s.state === 'ARCHIVED' ? here(GO_ON_ARCHIVED) : GO_ON
}
// The copy sentence of an archived session, as every answer that names the
// hold says it (the refusal, the release that cannot end it).
// "no Python" here is the very condition the mark carries to the helper as its
// set-up field (noProof), so the two parts cannot say this sentence differently.
function copyOf(s: SessionState, agent = false): string {
  const known = copyKnown.get(s.session)
  return s.state === 'ARCHIVED' ? ` ${copyWords(copyKind(known, archiveId(s)), known, canStatus(), Boolean(noProof()), agent)}` : ''
}

// What is known of an archived session's copy, in a few words, for the refusal. The same
// seven kinds, from the same file, by the same rule, in the second gate (fm.py, copy_kind).
//   failed      the last re-read of the checked copy (made when the original was gone) found it
//               not whole
//   saved       nothing owed, nothing stale, and a checked copy on file that holds the Archive now
//               in force (or, for an Archive this session did not make, a checked copy kept for
//               the session that made it)
//   kept        a checked copy on file, nothing owed, but not known to match the conversation now
//   pending     owed, at the move itself, only because the copy could not hold the move yet
//   owed        owed for any other reason, or a copy on file that does not hold the Archive in force
//   none        no copy status on file yet
//   unreadable  a copy status that cannot be read, or is not in the current format
type CopyKind = 'saved' | 'kept' | 'unverified' | 'failed' | 'pending' | 'owed' | 'none' | 'unreadable'
const NOT_MADE_YET = 'the copy for this Archive is not made yet'
const PATH_UNKNOWN = 'the conversation file path is not known to the plugin in this run'
const NOT_ADMITTED = new Error('the later run reached its time before the copy') // never shown: the try ends unrecorded (E1)
const NOT_WRITTEN = 'Claude Code has not written the conversation file yet'
const NO_RECEIPT_YET = "the conversation file does not hold this Archive's call and its receipt yet"
const PENDING = [NOT_MADE_YET, NOT_WRITTEN, NO_RECEIPT_YET]
// A copy owed only because Claude Code has not finished writing the
// conversation is being made, whichever try (at the move, after the turn, at a status) said so last,
// for PENDING_FOR_MS after the move; after that, or for any other reason, it is said as not saved.
// v1.21 called it pending only while the last try was the one at the move. The same rule in fm.py.
const PENDING_FOR_MS = 10 * 60 * 1000
// Judged at the time of reading (the module's last reading of its state:
// every guard and both commands read it first), never from the stored last try alone. A last try
// before the move, one later than the time of reading, or a time that cannot be read is not waiting.
// The one time format both guards accept: the plugin's own stamp, 2026-12-04T15:57:18.216Z (fm.py _when).
let clockSeen = 0
export function stampMs(text: unknown): number | undefined {
  // Exactly the form iso() writes (ASCII digits, three after the point, a year from
  // 1970), as fm.py's _when reads it, so a damaged stamp is judged alike in both parts.
  const m = typeof text === 'string' ? /^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{3})Z$/.exec(text) : null
  if (!m || Number(m[1]) < 1970) return undefined
  const [y, mo, d, h, mi, se] = m.slice(1, 7).map(Number) as [number, number, number, number, number, number]
  const ms = Date.UTC(y, mo - 1, d, h, mi, se)
  const t = new Date(ms)
  if (t.getUTCFullYear() !== y || t.getUTCMonth() !== mo - 1 || t.getUTCDate() !== d || t.getUTCHours() !== h || t.getUTCMinutes() !== mi || t.getUTCSeconds() !== se) return undefined
  return ms + Number(m[7])
}
export function isWaiting(st: CopyStatus, now = clockSeen): boolean {
  if (st.stale || st.unwritten || !st.owed.length || !st.owed.every(o => PENDING.includes(o.why))) return false
  const tried = stampMs(st.lastTry)
  const firsts = st.owed.map(o => stampMs(o.since))
  if (tried === undefined || firsts.some(x => x === undefined) || !Number.isFinite(now) || now <= 0) return false
  const first = Math.min(...(firsts as number[]))
  if (tried < first || tried > now || (firsts as number[]).some(x => x > now)) return false // Every debt, not only the first
  return now - first < PENDING_FOR_MS
}
// The re-read result of the checked copy on file, if it was made for that very copy.
const readableOf = (st: CopyStatus) => (st.good && st.copyReadable && st.copyReadable.dest === st.good.dest && st.copyReadable.digest === st.good.digest ? st.copyReadable : undefined)
// `inForce`: the Archive the session is held by now (its call's id), when known; '' for a session
// held ARCHIVED whose state names no usable Archive call (no hold, an empty id, or a hold that is not
// an Archive). Such a session stays held; its copy is never said as "saved and checked", since
// nothing shows that this Archive is in it: 'unverified' (the same in fm.py).
function copyKind(st: CopyStatus | 'none' | 'unreadable' | undefined, inForce?: string): CopyKind {
  if (st === undefined || st === 'none') return 'none'
  if (st === 'unreadable') return 'unreadable'
  if (readableOf(st)?.intact === false) return 'failed'
  if (inForce === '') return st.good && !st.owed.length ? 'unverified' : isWaiting(st) ? 'pending' : 'owed'
  const covers = inForce === undefined || (st.good?.holds.includes(inForce) ?? false) || (st.elsewhere ?? []).some(x => x.archive === inForce)
  if (st.status === 'saved' && !st.unwritten && st.good && !st.owed.length && !st.stale && covers) return 'saved'
  if (isWaiting(st)) return 'pending'
  if (st.good && !st.owed.length && covers) return 'kept'
  return 'owed'
}
// The few words for the refusal. `canStatus`: /fm-status works in this launch (it is named only then).
// No Python passed in this start: a copy that was saved and checked is said as that,
// with when and where, not as kept or failed because it cannot be checked now (the same in fm.py).
const NO_PY_CHECK = "It can be checked again once the plugin's Python is put right."
// v1.24 fifth pass (G6): `agent`: said to the agent, so /fm-status is named as the person's, chosen here, before
// any path goes in (up to the fourth pass the finished sentence was changed, path and all).
function copyWords(kind: CopyKind, st: CopyStatus | 'none' | 'unreadable' | undefined, canStatus: boolean, noPython = false, agent = false): string {
  if (noPython && (kind === 'saved' || kind === 'kept') && typeof st === 'object' && st.good) return `Its Archive copy was last saved and checked at ${st.good.checkedAt}, in ${shownPlace(st.good.dest)}${kind === 'kept' ? ', and is not known to match the conversation now' : ''}. ${NO_PY_CHECK}`
  const whose = agent ? "the person's " : ''
  const why = canStatus ? ` (${whose}/${CMD_STATUS} shows why)` : ''
  const more = canStatus ? ` (${whose}/${CMD_STATUS} shows more)` : ''
  const r = typeof st === 'object' ? readableOf(st) : undefined
  switch (kind) {
    case 'saved':
      // With its folder, as the notice after the turn says it.
      return `Its Archive copy is saved and checked${typeof st === 'object' && st.good ? `, in ${shownPlace(st.good.dest)}` : ''}.`
    case 'kept':
      return `Its Archive copy is kept and was checked, but is not known to match the conversation now${why}.`
    case 'unverified':
      return `Its conversation was copied, but Five Moves could not verify the Archive that holds this session${more}.`
    case 'failed':
      return `The last check of its Archive copy failed (at ${r?.at ?? 'an unknown time'}); the copy was last checked whole at ${typeof st === 'object' ? st.good?.checkedAt ?? 'an unknown time' : 'an unknown time'}${why}.`
    case 'pending':
      return 'Its Archive copy is being made and checked.'
    case 'owed':
      return `Its Archive copy is NOT saved and checked yet${why}.`
    case 'none':
      return `No Archive copy of it is on record yet${more}.`
    default:
      return `The status of its Archive copy is unavailable${more}.`
  }
}
// v1.24 (W1): the Archive copy's status at a release, for the line the agent reads (and a helper's release note), from
// the copy status as it is on disk at that moment: saved and checked, with the time of that check; else the plugin's
// own words for that status; or that it could not be read just now. The person's /fm-status is named as theirs.
export function copyAtRelease(st: CopyStatus | undefined | 'unreadable', inForce: string | undefined): string {
  if (st === 'unreadable') return 'The status of the Archive copy could not be read just now.'
  const kind = copyKind(st, inForce)
  if (kind === 'saved' && st?.good) return `The Archive copy was saved and checked at ${st.good.checkedAt}.`
  if (kind === 'unreadable') return 'The status of the Archive copy could not be read just now.'
  return copyWords(kind, st, canStatus(), false, true)
}
const copyKnown = new Map<string, CopyStatus | 'none' | 'unreadable'>() // per session: the copy status as this process last read or wrote it

const NOT_READY = 'Five Moves: the plugin could not finish starting, so Pause and Archive are not available to the agent, and ordinary work is refused until they are. Leave with /exit and start Claude Code again; if this comes back, repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).'
const TOOL_NAMES: Record<string, string> = { [TOOL_PAUSE]: 'Pause', [TOOL_ARCHIVE]: 'Archive' }

// Why an active session refuses ordinary work: the moves could not be made, or this Claude
// Code's own tool settings leave one out. The second is the person's setting to change.
function notReady(reading: string[] | undefined = leftOut): string {
  const leftOut = reading
  if (!(hasPause && hasArchive) || !leftOut || !leftOut.length) return here(NOT_READY)
  if (!leftOut.every(name => name in TOOL_NAMES)) return told`Five Moves: the plugin could not read which tools the agent is offered (${leftOut.join(', ')}), so it cannot tell whether Pause and Archive are among them, and ordinary work is refused. Leave with /exit and start Claude Code again; if this comes back, repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).`
  return (
    `Five Moves: this Claude Code's tool settings leave out ${leftOut.map(name => TOOL_NAMES[name]).join(' and ')} (${leftOut.join(', ')}), for example a --disallowedTools flag or a deny rule in the permission settings. ` +
    here('A session that can work must be able to pause and to archive, so ordinary work is refused until both tools are allowed again. To work without Five Moves, start Claude Code without the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai). To leave: /exit.')
  )
}

// A hold that a release row in this conversation names, where that release was made in another
// session and this session was not copied with it: said, so the person knows why it stands.
const elsewhereNote = (s: SessionState) =>
  s.hold?.releasedIn ? ` (This hold was released in another session, ${s.hold.releasedIn}. The plugin could not tell that this session was copied from that one after the release, so the hold stands here until it is released here.)` : ''

// The copy sentence of an archived session, left out of the short screens when it would only say "saved and
// checked" (/fm-status says where); said when the copy is anything else.
function unsavedCopy(s: SessionState, agent = false): string {
  const known = copyKnown.get(s.session)
  return s.state === 'ARCHIVED' && copyKind(known, archiveId(s)) === 'saved' && !noProof() ? '' : copyOf(s, agent)
}
// A message sent while the agent's own Pause or Archive holds the session, where the release is the way on: one
// short screen that keeps "clear the box". Everything else (a hold line, Python trouble, a failed check, no
// release command) keeps the whole refusal and what became of the message.
function shortDrop(s: SessionState): string | undefined {
  if (s.unready || noProof() || !releaseHelps(s) || s.hold?.foundAs === 'line' || s.hold?.releasedIn) return undefined
  if (s.state === 'PAUSED') return here(`Five Moves: paused, so your message was not sent. Copy it first if you want to keep it, then clear the box (Ctrl+U) and type /${CMD_RELEASE}.`)
  if (s.state === 'ARCHIVED') return oneLine(told`Five Moves: archived, so your message was not sent. Copy it first if you want to keep it, then clear the box (Ctrl+U) and type /${own(CMD_RELEASE)} to reopen this session, or /clear for a new one.${unsavedCopy(s)}`)
  return undefined
}
// A3: the agent's own tool call refused while the agent's (or a helper's) Pause or Archive holds the session, where
// the person's release is the way on: said to the agent (fm.py's AGENT_DENIED is the same words). It starts with
// the person's first sentence; everything else keeps the whole refusal.
// The copy sentence of an Archive whose copy is not saved and checked stays, after the first sentence, as in the
// person's refusal.
// Fourth pass F3: the last sentence keeps its meaning (asking again meanwhile is refused too) and says that Claude
// Code's own EndConversation, which neither gate touches, still works.
// F11: a hold found as a line, a hold released in another session, and a move called again while held are said to the
// agent the same way (the line keeps its doubt about who wrote it; the other session's release keeps its note), and
// /fm-status in a copy sentence is named as the person's.
// v1.24 (W5): the stop line carries the time of the hold, so that read later, after a release, it is plainly about
// then: "Five Moves: paused at 15:42 UTC on 8 Dec; this session takes no more work." The person and the agent both
// read it, so the time is UTC. It is the move's own time (movedAt where the hold was read back from the plugin's
// row); a hold found in the conversation without the move's own time, or a time that is not the plugin's stamp,
// gives the line without a time, as before. fm.py's stop_line says the same.
function holdTime(s: SessionState): string | undefined {
  const h = s.hold
  if (!h) return undefined
  return h.movedAt ?? (h.inheritedFrom ? undefined : h.at)
}
function stopLine(s: SessionState): string {
  const at = holdTime(s)
  const when = at ? utcWords(at) : undefined
  return `Five Moves: ${s.state === 'PAUSED' ? 'paused' : 'archived'}${when ? ` at ${when}` : ''}; this session takes no more work.`
}
const AGENT_REFUSED = 'This tool call was refused and did not run.'
// Sixth pass H3: during the agent's own Pause, an Archive called in the same message as the Pause still takes effect
// (kit A4), and the agent is told so (fm.py's agent_until is the same words).
const SAME_MESSAGE_ARCHIVE = 'an Archive called in the same message as the Pause'
const agentUntil = (paused: boolean) => `until then every other tool call is refused the same way${paused ? `, except ${SAME_MESSAGE_ARCHIVE}` : ''}. Claude Code's own EndConversation still works.`
function agentHeld(s: SessionState): string | undefined {
  if (s.unready || noProof() || !releaseHelps(s) || (s.state !== 'PAUSED' && s.state !== 'ARCHIVED')) return undefined
  if (s.hold?.foundAs === 'line') return `Five Moves: this session is held (${s.state}) ${BY_LINE}. It takes no more work.${copyOf(s, true)}`
  return s.state === 'PAUSED' ? stopLine(s) : `${stopLine(s)}${unsavedCopy(s, true)}`
}
const agentOnly = (s: SessionState) =>
  `Only the person can ${s.hold?.foundAs === 'line' ? 'end this hold' : s.state === 'PAUSED' ? 'end the pause' : 'reopen this session'}, by typing /${CMD_RELEASE} by itself in the message box; ${agentUntil(s.state === 'PAUSED' && s.hold?.foundAs !== 'line')}${elsewhereNote(s)}`
function agentDenial(s: SessionState): string {
  const first = agentHeld(s)
  return first === undefined ? refusal(s) : `${first} ${AGENT_REFUSED} ${agentOnly(s)}`
}
const BAD_ID_TEXT = 'Five Moves: the session id Claude Code handed the plugin is not one it can use (an unusable session id: 1 to 128 letters, digits, - and _ are one), so it looked at no file and refuses everything. Leave with /exit, then repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).'
function refusal(s: SessionState): string {
  if (s.unready) return s.unready
  const setup = noProof()
  const copy = copyOf(s)
  if (setup && (s.state === 'PAUSED' || s.state === 'ARCHIVED')) return heldSetup(s.state, setup, copy)
  const way = wayOut(s)
  if ((s.state === 'ARCHIVED' || s.state === 'PAUSED') && s.hold?.foundAs === 'line') return `Five Moves: this session is held (${s.state}) ${BY_LINE}. It takes no prompts or tool calls.${copy}\n${afterCmd(way, elsewhereNote(s))}`
  if (s.state === 'ARCHIVED') return `${stopLine(s)}${unsavedCopy(s)}\n${afterCmd(way, elsewhereNote(s))}`
  if (s.state === 'PAUSED') return `${stopLine(s)}\n${afterCmd(way, elsewhereNote(s))}`
  // A session id that is no id: said as the second gate says it (v1.23 T5).
  if (s.fault === 'unusable session id') return here(BAD_ID_TEXT)
  // FAULT is shown to the person as "needs attention"; the state keeps its name.
  // (With no reason saved, none is said: the helper says it the same way, fourth pass F18.)
  return `Five Moves: this session needs attention: its state is missing, damaged or uncertain${s.fault ? ` (${s.fault})` : ''}, so it takes no prompts or tool calls.\n${way}`
}

// The final answers that can end in a printed command, each built in one place, so
// that the test below builds exactly what the guards answer.
const promptDrop = (s: SessionState) => shortDrop(s) ?? oneLine(`${refusal(s)}\n${notKept(s)}`) // Shown on one line
// v1.24 (W3): a background task's notice (a prompt whose origin is "task-notification", not the person's message box)
// turned away where the short screen applies gets its own words: the person typed nothing, so nothing is said of a
// message or of the box. Every other origin, and every other case, keeps promptDrop.
function noticeDrop(s: SessionState): string | undefined {
  if (shortDrop(s) === undefined) return undefined
  const held = 'A background task finished and its notice was held back.'
  if (s.state === 'PAUSED') return `Five Moves: paused. ${held} Type /${CMD_RELEASE} to go on.`
  if (s.state === 'ARCHIVED') return oneLine(told`Five Moves: archived. ${held} Type /${own(CMD_RELEASE)} to reopen this session, or /clear for a new one.${unsavedCopy(s)}`)
  return undefined
}
const droppedAs = (s: SessionState, origin: string | undefined) => (origin === 'task-notification' ? noticeDrop(s) : undefined) ?? promptDrop(s)
const deliveryDrop = (s: SessionState) => oneLine(`${refusal(s)}\n${deliveryNotKept(s)}`)
const moveUnchanged = (s: SessionState, move: string) => {
  const first = agentHeld(s)
  const name = move === 'pause' ? 'Pause' : 'Archive'
  // F11: said to the agent: this call did not run and changed nothing, and only the person can release.
  return first === undefined ? afterCmd(refusal(s), ` ${name} changed nothing. ${NO_CHANGE}`) : `${first} This ${name} was refused and changed nothing. ${agentOnly(s)} ${NO_CHANGE}`
}
const moveLineEnd = (s: SessionState, more: string) => `${afterCmd(wayOut(s), more)}\n${STILL_RUNNING_SHORT}`
const moveFailedEnd = (s: SessionState) => afterCmd(wayOut(s), canStatus() ? ` /${CMD_STATUS} shows more.` : '')
const releaseRefused = (s: SessionState, setup: string) => (s.state === 'PAUSED' || s.state === 'ARCHIVED' ? heldSetup(s.state, setup, copyOf(s)) : `nothing was released. ${refusal(s)}`)
// Every such answer, for each state, with a Python step that ends in the printed command (an install
// from a marketplace, a known replacement): the test checks that the command's line holds it alone.
// (`oneLine` marks the answers shown where line breaks are not kept, as they are shown there)
export function answersForTest(root: string, win: boolean, canShow = true): Array<{ kind: string; text: string; oneLine?: boolean }> {
  const kept = { pluginRoot, hasRelease, hasStatus, pythonIssue, runPython, surface }
  pluginRoot = root
  hasRelease = true
  hasStatus = canShow
  surface = 'terminal' // the words of a terminal, where a command that was not made is not answered as text
  const steps = [
    setValueFails('/opt/gone/python3', { kind: 'missing', why: 'no such file' }, win ? 'C:\\Python312\\python.exe' : '/usr/bin/python3', win),
    setValueFails('/opt/gone/python3', { kind: 'old', why: 'old', version: '3.9.1' }, win ? 'C:\\Program Files\\Python312\\python.exe' : "/opt/my python/bin/python3", win),
    saveFailed(win ? 'C:\\Python312\\python.exe' : '/usr/bin/python3', 'refused', true, root, win),
    setValueFails('/opt/gone/python3', { kind: 'missing', why: 'no such file' }, win ? 'C:\\O\'Brien\\python.exe' : "/opt/o'brien/python3", win), // The longer way (--values-stdin)
  ]
  const out: Array<{ kind: string; text: string; oneLine?: boolean }> = []
  for (const [i, step] of steps.entries()) {
    pythonIssue = () => step
    runPython = ''
    for (const state of ['ACTIVE', 'PAUSED', 'ARCHIVED', 'FAULT'] as StateName[]) {
      const s: SessionState = { v: 2, session: 'test-session', state, seq: 1, updated: 't', ...(state === 'PAUSED' || state === 'ARCHIVED' ? { hold: { move: state === 'PAUSED' ? 'pause' : 'archive', at: '2026-12-04T15:00:00.000Z', toolUseId: 'toolu_x' } } : {}), ...(state === 'FAULT' ? { fault: 'damaged' } : {}), ...(state === 'ACTIVE' ? { unready: step } : {}) } as SessionState
      const k = `step ${i + 1}, ${state}`
      out.push({ kind: `${k}: a prompt`, text: promptDrop(s), oneLine: true }, { kind: `${k}: a tool call`, text: refusal(s) }, { kind: `${k}: a delivery`, text: deliveryDrop(s), oneLine: true })
      out.push({ kind: `${k}: a notice with the step`, text: oneLine(`Five Moves: a notice.\n${wayOut(s)}`), oneLine: true })
      if (state !== 'ACTIVE' && state !== 'FAULT') {
        out.push({ kind: `${k}: a move that changed nothing`, text: moveUnchanged(s, 'pause') }, { kind: `${k}: the move's line`, text: oneLine(`Five Moves: The agent paused this session.\n${moveLineEnd(s, ' The Archive copy is saved and checked.')}`), oneLine: true }, { kind: `${k}: the move's line, report failed`, text: oneLine(`Five Moves: The agent paused this session.\n${moveFailedEnd(s)}`), oneLine: true })
      }
      out.push({ kind: `${k}: the release`, text: releaseRefused(s, step) }, { kind: `${k}: the line for /fm-status`, text: wayOut(s) })
    }
  }
  ;({ pluginRoot, hasRelease, hasStatus, pythonIssue, runPython, surface } = kept)
  return out
}
// v1.23 T5: the words both parts must say alike, built by the very functions that say them, for the shared examples
// (examples/words.ts; the kit's U47 asks fm.py for the same). With the commands made, a Python that passed, and no
// copy status known for an archived session.
export function wordsForTest(): Record<string, string> {
  const kept = { hasRelease, hasStatus, pythonIssue, runPython, launch }
  hasRelease = true
  hasStatus = true
  pythonIssue = undefined
  runPython = '/usr/bin/python3'
  launch = 'none'
  const at = '2026-12-07T10:00:00.000Z'
  const paused: SessionState = { v: 2, session: 'words-test', state: 'PAUSED', seq: 1, updated: at, hold: { move: 'pause', at, toolUseId: 'toolu_w1' } }
  const archived: SessionState = { ...paused, state: 'ARCHIVED', hold: { move: 'archive', at, toolUseId: 'toolu_w2' } }
  const fault: SessionState = { v: 2, session: 'words-test', state: 'FAULT', seq: 1, updated: at, fault: 'a reason the plugin saved' }
  const badId: SessionState = { ...fault, fault: 'unusable session id' }
  const noReason: SessionState = { v: 2, session: 'words-test', state: 'FAULT', seq: 1, updated: at }
  const byLine: SessionState = { ...paused, hold: { move: 'pause', at, toolUseId: 'toolu_w3', foundAs: 'line' } }
  const elsewhere: SessionState = { ...paused, hold: { move: 'pause', at, toolUseId: 'toolu_w4', releasedIn: 'other-session-1' } }
  copyKnown.delete('words-test')
  try {
    return {
      'the agent\'s refused call, paused': agentDenial(paused),
      'the agent\'s refused call, archived, no copy on record': agentDenial(archived),
      'a message sent while paused': promptDrop(paused),
      'a message sent while archived, no copy on record': promptDrop(archived),
      'the refusal, paused': refusal(paused),
      'the refusal, archived, no copy on record': refusal(archived),
      'the refusal, a saved FAULT with its reason': refusal(fault),
      'the refusal, an unusable session id': refusal(badId),
      'the refusal, a FAULT with no reason saved': refusal(noReason),
      'the agent\'s refused call, paused, a hold found as a line': agentDenial(byLine),
      'the agent\'s refused call, paused, released in another session': agentDenial(elsewhere),
      'the refusal, paused, released in another session': refusal(elsewhere),
      'a message sent while paused, the hold released in another session': promptDrop(elsewhere),
    }
  } finally {
    ;({ hasRelease, hasStatus, pythonIssue, runPython, launch } = kept)
  }
}
// The way out as the agent's receipt says it (the person's words are wayOut's).
function agentWay(s: SessionState): string {
  // By the same decision as wayOut: no /fm-release where it would refuse.
  if (noProof()) return `The person cannot end it with /${CMD_RELEASE} until the plugin's Python is put right; ${canStatus() ? `/${CMD_STATUS} shows them the step` : 'the plugin has told them the step'}.`
  if (!canRelease()) return here(NO_COMMANDS)
  if (isCheckBad(s)) return here(CHECK_HOW)
  return s.state === 'ARCHIVED'
    ? here(`The person can type /clear for a new session, or reopen this one by typing /${CMD_RELEASE} by itself in the message box.`)
    : `It ends when the person types /${CMD_RELEASE} by itself in the message box.`
}

// One line that
// stays on screen, under the prompt, while the session is held or needs attention, and nothing
// while it is active. Set from what every guard reads (load), so it comes when a hold lands or a
// held session is opened, and goes at a release, here or in another window once this one reads
// the state again. Where Claude Code draws no such line, the ordinary messages still say it all.
let statusShown: string | undefined
function holdStatus(s: SessionState): string | undefined {
  if (s.state === 'ACTIVE' && !s.unready) return undefined
  const why = canStatus() ? `/${CMD_STATUS} says why; ` : ''
  if (s.unready) return here(`Five Moves: needs attention. ${why}/exit to leave`) // (all of it the plugin's own words)
  // A hold line is a source the plugin found, not an author it knows.
  const what = s.state === 'FAULT' ? 'needs attention' : s.hold?.foundAs === 'line' ? `${s.state}. A hold line was found in this conversation` : !s.hold ? `${s.state}; who held it is not on file` : `${s.state} by ${byHelper(s.hold) ? 'a helper agent' : 'the agent'}`
  if (!releaseHelps(s)) return here(`Five Moves: ${what}. ${why}/exit to leave`)
  if (s.state === 'PAUSED') return `Five Moves: ${what}. /${CMD_RELEASE} to go on`
  if (s.state === 'ARCHIVED') return here(`Five Moves: ${what}. /clear for a new session, or /${CMD_RELEASE} to reopen`)
  return `Five Moves: ${what}. ${why}/${CMD_RELEASE} to go on`
}
// The Archive the session is held by now, by its call's id, when the state names one.
const archiveId = (s: SessionState) => (s.state !== 'ARCHIVED' ? undefined : s.hold?.move === 'archive' && s.hold.toolUseId ? s.hold.toolUseId : '')
// The hold this launch has shown to the person, kept in its mark. By
// the very words of its refusal as they stand (the Archive copy's result, a FAULT's reason, the check,
// the commands, the Python step all in them), so a start line that is new in any of those is said.
const holdSig = (s: SessionState) => textSig(`hold ${refusal(s)}`)
function showHold($: Engine, s: SessionState): void {
  const text = holdStatus(s)
  if (text !== statusShown) {
    try {
      $.ui.status(text === undefined ? undefined : unnamed(oneLine(text)))
      statusShown = text
    } catch {
      // no such line here: the ordinary messages say the same; nothing is counted as shown
      return
    }
  }
  // Counted as shown only once the line is on screen. The load that
  // only saved the Python setting says nothing at the start, so it notes nothing that the load after
  // it would take as already said. The short line has a sign of its own; it does not
  // stand for the full message, which counts as said only where it was shown (shownFull).
  if (text !== undefined && s.state !== 'ACTIVE' && !pythonHandedOver) saidSigs.add(textSig(`line ${text}`))
}
// The full refusal was put before the person (a dropped prompt's message, the stop
// at the end of the agent's batch): a later load leaves out these very words.
function shownFull(s: SessionState): void {
  if (s.state !== 'ACTIVE' && !pythonHandedOver) saidSigs.add(holdSig(s))
}

// /fm-report, a block a person can paste into a bug report. Built from a fixed list of
// facts, each written here by the plugin's own words: kinds from fixed lists, versions, counts, times.
// No path, no file or folder name, no id, no note of the agent's, no word of the conversation, and no
// error text as it came. Then the block checks itself: a line that holds one of this session's private
// values (known to the plugin) is withheld, and the block says how many were. It can only get shorter.
export const REPORT_FORMAT = 1
export type ReportFacts = {
  madeAt: string // ISO time
  plugin: string
  build?: string // the build's short identity (buildIdOf): 12 hex characters, or 'not known'
  claude: string
  claudeBase: string
  system: string
  loadedFrom: 'a marketplace install' | 'a folder that a marketplace on this computer names' | 'a folder (--plugin-dir)'
  state: string
  heldSince?: string // ISO time of the move
  heldFound?: boolean // the time is when the hold was found in the conversation, not when it was made
  by?: 'the agent' | 'a helper agent' | 'a hold line in the conversation' | 'no one named in the saved state' // (sixth pass H8: fifth pass G4's words)
  holdSaved: boolean
  hasNote: boolean
  faultKind?: string
  setupKind?: string
  python: string // a fixed phrase
  proof: string // a fixed phrase
  namedRows: string // a fixed phrase
  offer: boolean
  commands: string
  terminal?: string // v1.24 second pass (D8): where it runs, a fixed phrase
  answeredAs?: string // D8: how the commands were answered in this launch, a fixed phrase
  moves: string
  copy: string // a fixed phrase
  copyFiles?: number
  copyBytes?: number
  copyOwed: number
  trouble: string[] // fixed sentences
  recordMisses: number
  events: number
  lastEvents: string[] // kinds
  bornAsCopy: boolean
}
function since(at: string | undefined, now: string): string {
  const a = stampMs(at)
  const b = stampMs(now)
  if (a === undefined || b === undefined || b < a) return 'for a time not known'
  const m = Math.floor((b - a) / 60000)
  if (m < 1) return 'for less than a minute'
  if (m < 120) return `for ${m} minute${m === 1 ? '' : 's'}`
  const h = Math.floor(m / 60)
  if (h < 48) return `for about ${h} hour${h === 1 ? '' : 's'}`
  const d = Math.floor(h / 24)
  return `for about ${d} day${d === 1 ? '' : 's'}`
}
const minute = (at: string) => (/^\d{4}-\d\d-\d\dT\d\d:\d\d/.test(at) ? `${at.slice(0, 10)} ${at.slice(11, 16)} UTC` : 'a time not known')
// The private values the block must not hold: shorter than 3 characters they match as a whole word only.
function holds(line: string, value: string): boolean {
  if (!value) return false
  // A place is found in either spelling (either kind of slash), as it may be said either way.
  const slashes = (x: string) => x.replace(/\\/g, '/').toLowerCase()
  // A value of letters and digits alone (a user name, a number) is looked for as a whole word: a user named "tim"
  // must not take away a fixed line because it says "time". Anything else (a place, an id) anywhere in the line.
  if (value.length >= 3 && !/^[\p{L}\p{N}]+$/u.test(value)) return line.includes(value) || line.toLowerCase().includes(value.toLowerCase()) || slashes(line).includes(slashes(value))
  return new RegExp(`(^|[^\\p{L}\\p{N}])${value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}([^\\p{L}\\p{N}]|$)`, 'iu').test(line)
}
export function reportBlock(f: ReportFacts, privates: string[]): { text: string; withheld: number } {
  const lines: string[] = [
    `Five Moves report (format ${REPORT_FORMAT}), made by the plugin itself at ${minute(f.madeAt)}.`,
    'It holds no word of the conversation, no note of the agent\'s, no path or file name, and no id.',
    `Five Moves ${f.plugin}${f.build ? `, build ${/^[0-9a-f]{12}$/.test(f.build) ? f.build : 'not known'}` : ''}. Claude Code ${f.claude}${TESTED.includes(f.claudeBase) ? ' (a version the plugin was tested on)' : ` (the plugin was tested on ${TESTED_WORDS})`}. System: ${f.system}.`,
    `Loaded from: ${f.loadedFrom}.`,
    `State: ${f.state}${f.heldSince ? `, ${since(f.heldSince, f.madeAt)}${f.heldFound ? ' since it was found' : ''}` : ''}${f.by ? `, by ${f.by}` : ''}.${f.state !== 'PAUSED' && f.state !== 'ARCHIVED' ? '' : f.holdSaved ? ' Saved to disk.' : ' NOT saved to disk (in force in the running program only).'}`,
    ...(f.state === 'PAUSED' || f.state === 'ARCHIVED' ? [`The agent's note: ${f.hasNote ? 'given (not shown here)' : 'none'}.`] : []),
    ...(f.faultKind ? [`Needs attention because: ${f.faultKind}.`] : []),
    `Set-up: ${f.setupKind ? `NOT right: ${f.setupKind}` : 'passed'}.`,
    `Python: ${f.python}.`,
    `Second gate's proof of this launch: ${f.proof}.`,
    `Named rows: ${f.namedRows}.`,
    `Commands made in this launch: ${f.commands}. Pause and Archive: ${f.moves}. The offer: ${f.offer ? 'on' : 'off'}.`,
    ...(f.terminal ? [`Where it runs: ${f.terminal}.`] : []),
    ...(f.answeredAs ? [`Commands answered since Five Moves last loaded: ${f.answeredAs}.`] : []),
    `Archive copy: ${f.copy}${f.copyFiles !== undefined ? `; the checked copy has ${f.copyFiles} file(s), ${f.copyBytes ?? 0} bytes` : ''}${f.copyOwed ? `; ${f.copyOwed} Archive(s) still owed a copy` : ''}.`,
    ...f.trouble.map(t => `Flag: ${t}`),
    `Record: ${f.events} event(s) of this session written in this launch${f.lastEvents.length ? `; the last: ${f.lastEvents.join(', ')}` : ''}. ${f.recordMisses ? `${f.recordMisses} could NOT be written.` : 'None failed.'}`,
    `Began as a copy (fork) of another session: ${f.bornAsCopy ? 'yes' : 'no'}.`,
  ]
  const keep = privates.filter(p => typeof p === 'string' && p.trim() !== '').map(p => p.trim())
  const shown = lines.filter(l => !keep.some(p => holds(l, p)))
  const withheld = lines.length - shown.length
  const total = shown.length + 2 // The block's whole count, these two lines included
  shown.push(`Lines withheld by the report's own check: ${withheld}.`, `End of the Five Moves report (${total} lines).`)
  return { text: shown.join('\n'), withheld }
}
// The set-up's reason as a kind from a fixed list, read off the plugin's own words (never passed on).
export function setupKind(words: string | undefined): string | undefined {
  if (!words) return undefined
  const k: Array<[RegExp, string]> = [
    [/could not finish looking for Python 3 within its 20 seconds/, 'the search for Python ran out of its 20 seconds'],
    [/could not check where the folder this session is open in lies/, "the session's folder could not be checked"],
    [/The only candidate for Python 3 that Five Moves found lies inside/, "the only Python found lies inside the session's folder"],
    [/found only Python older than 3\.10/, 'only Python older than 3.10 was found'],
    [/needs Python 3 and found none it can use/, 'no Python 3 was found'],
    [/(?:had found and saved|took from its settings at its first start) \(.*\) no longer passes/s, 'the Python found earlier no longer passes'],
    [/setting was changed while it looked/, 'the setting was changed during the search'],
    [/but Claude Code did not save it as its setting/, 'Claude Code did not save the Python that was found'],
    [/but could not save it as its setting/, 'a run with no terminal could not save the Python that was found'],
    [/needs one start in a terminal first/, 'a run with no terminal could not save the Python that was found'], // v1.24 second pass (D4)
    [/has not checked its Python in this start yet/, 'not checked yet in this start'],
    [/could not check the Python in its settings in this start/, 'the check of the set Python failed in this start'],
    [/cannot start its helper with the Python in its settings/, 'the helper does not start with the set Python'],
    [/a name and not a full path/, 'the set Python is a name, not a full path'],
    [/is a path written for/, 'the set Python is a path for another system'],
    [/is on a network path/, 'the set Python is on a network path'],
    [/long-path or device form/, "the set Python is in Windows' long-path or device form"],
    [/could not look at the Python in its settings/, 'the set Python could not be looked at'],
    [/\) is not there/, 'the set Python is not there'],
    [/\) is not a file/, 'the set Python is not a file'],
    [/lies inside the folder this session is open in/, "the set Python lies inside the session's folder"],
    [/older than 3\.10/, 'the set Python is older than 3.10'],
    [/a starter or a wrapper/, 'the set Python is a starter or a wrapper'],
    [/is Apple's stand-in for the developer tools' Python/, "the set Python is Apple's stand-in"],
    [/fails the helper's self-check/, "the set Python fails the helper's self-check"],
    [/could not finish checking the Python in its settings/, 'the check of the set Python ran out of time'],
    [/cannot start the Python in its settings/, 'the set Python does not start'],
  ]
  for (const [re, kind] of k) if (re.test(words)) return kind
  return 'another reason (kept out of this report)'
}
export function reportFaultKind(fault: string | undefined): string {
  const f = fault ?? ''
  const k: Array<[string, string]> = [
    [CHECK_FAILS, "this Claude Code fails the plugin's check of its named rows"],
    [UNREADABLE, 'the state file could not be read or understood'],
    [CANNOT_SAVE, "the plugin cannot save this session's state"],
    [TOO_LONG, 'the conversation is longer than the plugin can read back'],
    [NO_OUTCOME, 'a Pause or Archive call has no clear outcome'],
    [NO_MOVES, 'Pause and Archive are not available to the agent'],
    ['the second gate cannot prove this launch', 'the second gate cannot prove this launch'],
    ['conversation unreadable', 'the conversation could not be read'],
    ['the conversation could not be read', 'the conversation could not be read'],
    ['the plugin cannot write its files', 'the plugin cannot write its files'],
    ['unusable session id', 'the session id is not one the plugin uses'],
    ['no state', 'no state was found'],
  ]
  for (const [needle, kind] of k) if (f.includes(needle)) return kind
  return 'another reason (kept out of this report)'
}
const COPY_WORDS: Record<CopyKind, string> = {
  saved: 'saved and checked',
  kept: 'a checked copy is kept, not known to match the conversation now',
  unverified: 'copied, the Archive that holds the session not verified',
  failed: 'the checked copy is gone or changed',
  pending: 'being made and checked',
  owed: 'NOT saved',
  none: 'none on file',
  unreadable: 'its status could not be read',
}
// The events this launch wrote for each session (kinds only), for the report.
const eventsSeen = new Map<string, string[]>()
const eventsCount = new Map<string, number>()

// The reading page, "Read the conversation.html", in a finished copy's folder. The helper
// makes it from the checked copy, in an operation of its own (op "page"), never in the move's own step
// nor at close. Its state is its own sentence; it never changes the copy's kind or the hold.
const PAGE_FILE = 'Read the conversation.html'
const PAGE_MS = 30000
const PAGE_WHY: Record<string, string> = {
  big: "the copy is larger than the page's limit of 64 MiB",
  memory: "it needed more memory than the page's limit",
  read: 'a file of the copy could not be read',
  shape: 'the copy could not be read as a conversation',
  maker: 'the page maker failed',
  write: "the page, or the plugin's own note of it, could not be written",
  time: 'it did not finish within its time',
  place: "the copy's folder is not one of this plugin's finished copies",
  check: 'the saved copy no longer matches its check, so no page is made from it',
  'record-large': "Five Moves' note of this conversation's reading pages is larger than its limit of 1 MiB; it is left as it is",
  'record-bad': "Five Moves' note of this conversation's reading pages could not be read as one; it is left as it is",
  'record-read': "Five Moves' note of this conversation's reading pages could not be read; it is left as it is",
  'record-full': "Five Moves' note of this conversation's reading pages would grow past its limit of 1 MiB; it is left as it is",
}
// The page record's one limit, the same as the helper's (fm.py, PAGES_RECORD_MAX): a record larger than this is not
// read here either, and is said as such, never as "not made yet".
export const PAGES_RECORD_MAX = 1 << 20
type PageState = { state: string; why?: string; at?: string; unrecorded?: string }
// The Archive a copy's reading page opens on: the one the copy was made for (kept with it), else the first the copy
// holds, which is the one asked for first (the holds come back in the order they were asked for), else a
// borrowed one. Never simply the last: after a second Archive that is the first Archive's.
const causeOf = (good: GoodCopy | undefined, elsewhere?: Elsewhere[]): string | undefined =>
  good && isStr(good.cause) && good.holds.includes(good.cause) ? good.cause : good?.holds[0] ?? elsewhere?.[0]?.archive
// A page already being made in this program is waited for, not passed over: /fm-status typed right after the
// Archive's notice then says the page as it ends, not "being made".
const pageMaking = new Map<string, Promise<void>>()
const pageAnswer = new Map<string, PageState>()
async function makePage($: Engine, session: string, good: GoodCopy | undefined, when: 'status' | 'later', archive?: string): Promise<void> {
  if (!good || !runPython) return
  const already = pageMaking.get(good.dest)
  if (already) {
    // /fm-status's own call ("status": a missing or failed page is made again) still runs once the other ends.
    await already
    if (when !== 'status' || pageMaking.has(good.dest)) return pageMaking.get(good.dest)
  }
  const made = (async () => {
    // Fifth pass G5: an answer kept from an earlier attempt is not kept past a new one; if this one fails, the page's
    // sentence comes from the record again.
    pageAnswer.delete(good.dest)
    try {
      const inForce = archive && good.holds.includes(archive) ? archive : causeOf(good) ?? archive
      const r: { state?: unknown; why?: unknown } = await helper($, 'page', { root: await configDir($), session, dest: good.dest, archive: inForce ?? '', digest: good.digest, checkedAt: good.checkedAt, version: await pluginVersion($).catch(() => ''), when }, PAGE_MS)
      // A page the helper could not note in a record it cannot use (or one that would grow past its limit) has no
      // entry to read back: its answer is kept for the page's sentence.
      if (r?.state === 'failed' && isStr(r.why) && r.why.startsWith('record-')) pageAnswer.set(good.dest, { state: 'failed', why: r.why })
      // Fourth pass F8: a page this very check found changed, where the finding could not be noted in the record,
      // is said as found (the record would still say the page is there), with the note that it is not recorded.
      else if (r?.state === 'changed' && isStr((r as { unrecorded?: unknown }).unrecorded)) pageAnswer.set(good.dest, { state: 'changed', unrecorded: (r as { unrecorded: string }).unrecorded })
      else pageAnswer.delete(good.dest)
    } catch {
      // Sixth pass H4 (Astra 4): a check that gave no answer is no finding. The page is said as not checked just now,
      // never as the older record's "there"; a record that says the page is still being made is said as such (it
      // stays "being made", then "did not finish within its time").
      pageAnswer.set(good.dest, { state: 'unchecked' })
    } finally {
      pageMaking.delete(good.dest)
    }
  })()
  pageMaking.set(good.dest, made)
  return made
}
const pageKey = (dest: string) => dest.replace(/\\/g, '/').replace(/\/+$/, '').split('/').pop() ?? ''
async function pageOf($: Engine, session: string, dest: string): Promise<PageState | undefined> {
  const answered = pageAnswer.get(dest)
  if (answered && answered.state !== 'unchecked') return answered // the helper's last answer for this copy: its record could not take the page's note
  const recorded = await pageRecorded($, session, dest)
  if (answered) return recorded?.state === 'making' ? recorded : answered
  return recorded
}
async function pageRecorded($: Engine, session: string, dest: string): Promise<PageState | undefined> {
  const path = `${await dir($)}/pages/${session}.json`
  // A missing record is told apart from one that is too large, cannot be read, or is not a record (v1.23).
  if (!(await $.fs.exists(path).catch(() => false))) return undefined
  let text: string
  try {
    const st = (await $.fs.stat(path)) as { size?: number }
    if (typeof st.size === 'number' && st.size > PAGES_RECORD_MAX) return { state: 'failed', why: 'record-large' }
    text = await $.fs.read(path)
  } catch {
    return { state: 'failed', why: 'record-read' }
  }
  // (Fourth pass F15: the size in bytes, as the helper counts it; a record with the character U+FFFD is no record of
  // the plugin's, which writes it in ASCII: both parts take it as damaged.)
  if (new TextEncoder().encode(text).length > PAGES_RECORD_MAX) return { state: 'failed', why: 'record-large' }
  if (text.includes(MARK)) return { state: 'failed', why: 'record-bad' }
  try {
    const j: unknown = JSON.parse(text)
    if (!isObj(j) || j.v !== 1 || j.session !== session || !isObj(j.pages)) return { state: 'failed', why: 'record-bad' }
    // Keyed by the copy folder's own name (as the helper writes it), whatever the spelling of the config folder;
    // a record written before under the full path is still found by the name it ends in.
    const pages = j.pages as Record<string, unknown>
    const key = pageKey(dest)
    const e = isObj(pages[key]) ? pages[key] : Object.entries(pages).find(([k, v]) => isObj(v) && pageKey(k) === key)?.[1]
    return isObj(e) && isStr(e.state) ? { state: e.state, why: isStr(e.why) ? e.why : undefined, at: isStr(e.at) ? e.at : undefined } : undefined
  } catch {
    return { state: 'failed', why: 'record-bad' }
  }
}
// The saved conversations: counted in /fm-status in any state (the helper counts them and writes nothing); /fm-open
// writes the one page that holds them all (the helper's saved-conversations.html) and opens it (v1.23 third pass, W3).
// A failed count changes nothing else: the copy's place stays named as before.
const LIST_FILE = 'saved-conversations.html'
// Time limits that add up: the helper waits at most 2 seconds for the list's lock, then scans (about 3 seconds for
// hundreds of copies), and gives the opener 2 seconds to say it failed. /fm-open first waits up to 3 seconds for a
// reading page still being made in this window.
const LIST_MS = 8000
const OPEN_MS = 15000
const PAGE_WAIT_MS = 3000
// Fourth pass F6: said as what /fm-open does, true also before the page has ever been written.
// Sixth pass H5 (Astra 5): a session folder the helper could not list is no empty one; how many is said.
const unreadSaved = (u: number) => `${u === 1 ? 'one conversation' : `${u} conversations`} could NOT be read (the plugin could not list ${u === 1 ? 'its folder' : 'their folders'})`
const countOf = (v: unknown) => (typeof v === 'number' && Number.isInteger(v) && v > 0 ? v : 0)
const listPlace = (folder: string) => `/${CMD_OPEN} writes the list as the file ${LIST_FILE} in ${shownPlace(folder)}.`
async function savedList($: Engine, details: boolean): Promise<string[]> {
  if (!runPython) return []
  let r: { ok?: boolean; path?: string; count?: number; confirmed?: number; owed?: number; unconfirmed?: number; unread?: number; why?: string }
  try {
    r = await helper($, 'index', { root: await configDir($) }, LIST_MS)
  } catch (err) {
    return [`Saved conversations: they could NOT be counted (${short(err)}). Each copy's reading page is in its own folder.`]
  }
  if (!r.ok || typeof r.path !== 'string') return [`Saved conversations: they could NOT be counted (${r.why ?? 'unknown'}). Each copy's reading page is in its own folder.`]
  const u = countOf(r.unread)
  if (!r.count) return u ? [`Saved conversations: ${unreadSaved(u)}.`] : []
  const n = r.count === 1 ? 'one' : String(r.count)
  return [
    countOf(r.owed) || countOf(r.unconfirmed)
      ? `Conversation snapshots: ${n} on this computer. Archive receipts recorded: ${countOf(r.confirmed)}. Still owed: ${countOf(r.owed)}. Not confirmed: ${countOf(r.unconfirmed)}.${u ? ` ${unreadSaved(u)}.` : ''}${canOpen() ? ` Type /${CMD_OPEN} to see the snapshots in your browser.` : ''}`
      : `Saved conversations: ${n} on this computer${u ? `, and ${unreadSaved(u)}` : ''}.${canOpen() ? ` Type /${CMD_OPEN} to see them in your browser.` : ''}`,
    ...(details && canOpen() ? [listPlace(await dir($))] : []),
  ]
}
function pageLine(p: PageState | undefined, dest: string, now: number): string {
  const there = `Reading page: "${PAGE_FILE}", in ${shownPlace(dest)}, beside the saved conversation file.`
  if (!p) return 'Reading page: not made yet.'
  if (p.state === 'there') return there
  if (p.state === 'unchecked') return `Reading page: it could not be checked just now (Five Moves' helper gave no answer); /${CMD_STATUS} checks it again. The saved copy is there to open.`
  if (p.state === 'changed')
    return `Reading page: "${PAGE_FILE}" in ${shownPlace(dest)} is not the one Five Moves made (changed, or put there by hand); it is left as it is.${p.unrecorded ? ` This finding could NOT be recorded (${PAGE_WHY[p.unrecorded] ?? PAGE_WHY.write}).` : ''}`
  if (p.state === 'missing')
    return runPython
      ? 'Reading page: it was made, and is no longer there; /fm-status makes it again.'
      : "Reading page: it was made, and is no longer there; it is made again once the plugin's Python is put right."
  if (p.state === 'making') {
    const t = stampMs(p.at)
    if (t === undefined || now - t > 120000) return `Reading page: could NOT be made (${PAGE_WHY.time}); the saved copy is there to open.`
    return 'Reading page: being made.'
  }
  return `Reading page: could NOT be made (${PAGE_WHY[p.why ?? ''] ?? PAGE_WHY.maker}); the saved copy is there to open.`
}

// The person's commands. Made at the start of the session and, if that failed, tried again
// whenever a guard next reads the state, so that a start that went wrong does not leave a
// held session with no release.
async function registerCommands($: Engine): Promise<void> {
  commandsTried = await $.clock.now().catch(() => 0)
  // Each command is tried by itself, so that a release command
  // that cannot be made does not keep the status command from being made.
  // Neither is "immediate" any more. Kit T23, on Claude Code 2.1.336: typed while a turn
  // was running, an immediate /fm-status details waited for the turn's end all the same, and its
  // whole text (paths, the session id, the Python setting) then went into the next request to the
  // model, isTextDisplayOnly notwithstanding. Without "immediate" the command waits its turn as a
  // queued prompt does, and its text stays out of every request. The cost: typed during a running
  // turn, either command answers when that turn ends.
  let failed = false
  if (!hasRelease) {
    try {
      await $.command.register({ name: CMD_RELEASE, description: 'Five Moves: end a Pause or reopen an Archive. Works only as the person\'s own act in the message box, with nothing after the command.' })
      hasRelease = true
    } catch {
      failed = true
    }
  }
  if (!hasReport) {
    try {
      await $.command.register({ name: CMD_REPORT, description: 'Five Moves: a short report to paste into a bug report. It holds no conversation text, no paths and no ids.' })
      hasReport = true
    } catch {
      failed = true
    }
  }
  if (!hasOpen) {
    try {
      await $.command.register({ name: CMD_OPEN, description: 'Five Moves: open the list of saved conversations in your browser. Works only typed by itself in the message box.' })
      hasOpen = true
    } catch {
      failed = true
    }
  }
  if (!hasHelp) {
    try {
      await $.command.register({ name: CMD_HELP, description: 'Five Moves: the list of its commands. Works in every state, and changes nothing.' })
      hasHelp = true
    } catch {
      failed = true
    }
  }
  if (!hasStatus) {
    try {
      await $.command.register({ name: CMD_STATUS, argumentHint: '[details]', description: "Five Moves: show this session's state and its Archive copy. /fm-status details adds the technical part." })
      hasStatus = true
    } catch {
      failed = true
    }
  }
  commandFailures = failed ? commandFailures + 1 : 0
}

// The agent's two moves. Made at the start of the session and, like the commands, tried again
// at every guard until both exist (a second failure in a row waits three seconds). While they
// do not, an active session refuses ordinary work (see load).
async function registerTools($: Engine): Promise<void> {
  toolsTried = await $.clock.now().catch(() => 0)
  // The note asks for one line if the agent can give it. Still optional: no
  // reason is required for a move.
  const note = { type: 'object', properties: { note: { type: 'string', description: 'Optional. One line, if you can: where you are and what you would do next. Shown to the person and kept on the record. No reason is required.' } } }
  try {
    if (!hasPause) {
      await $.tool.register({
        name: 'pause',
        description:
          'Five Moves: Pause. Stop for now and keep the state. No reason is needed. ' +
          `What Claude Code then enforces, while this plugin is loaded: this turn is stopped; every later tool call in this session is refused (calls already running finish; ${SAME_MESSAGE_ARCHIVE} still takes effect; Claude Code's own EndConversation still works); new prompts are dropped and no new request for an agent step is sent to the model; ` +
          `until /${CMD_RELEASE} is typed in the message box. No conversation is deleted; a prompt sent meanwhile is dropped, not kept. ` +
          'Not stopped: a shell command that is already running.',
        inputSchema: note,
        isDeferred: false,
      })
      hasPause = true
    }
    if (!hasArchive) {
      await $.tool.register({
        name: 'archive',
        description:
          'Five Moves: Archive. End this running instance and keep its whole record. No reason is needed. ' +
          'What Claude Code then enforces, while this plugin is loaded: this turn is stopped; this session takes no further prompts or tool calls (Claude Code\'s own EndConversation still works), also after the conversation is resumed or copied; ' +
          "the plugin tries to copy Claude Code's conversation file of this session, and the files in the folder beside it where Claude Code keeps the helper agents' conversations, into its own folder, and checks the copy (the receipt says whether that has worked yet); no conversation is deleted, and a prompt sent meanwhile is dropped, not kept. No other move undoes it. " +
          `The person can reopen it by typing /${CMD_RELEASE} in the message box, and that is recorded. ` +
          'Limits: the program itself stays open, and a session opened without this plugin is not held.',
        inputSchema: note,
        isDeferred: false,
      })
      hasArchive = true
    }
    toolFailures = 0
    // Made just now: a reading that found a move missing may be of the list before it was made,
    // so it counts as not read until the list is read again. A reading that found both can only
    // be of a list that has both, so it stays: throwing it away would take a good answer from
    // a guard that is waiting on it and refuse a healthy session once.
    if (leftOut?.length) leftOut = undefined
    toolsMade += 1
  } catch {
    toolFailures += 1 // tried again at the next guard
  }
}

async function stopTurn($: Engine): Promise<string> {
  if (!mainTurn) return 'no main turn was running'
  try {
    await $.turn.abort({ turnId: mainTurn })
    return 'stopped'
  } catch (err) {
    return `not stopped here: ${short(err)}`
  }
}

// A helper agent made a move. Its own call sits in its own conversation, which a copy of the
// session does not carry. So the move is written into the main conversation, as a row, and (a
// second place) into a side file under the helper's id and the ids of the helpers above it.
async function noteHelperHold($: Engine, session: string, agentId: string, move: Move, toolUseId: string, at: string, note?: string): Promise<{ inConversation: boolean; isLine: boolean; inSideFile: boolean; rootSideFile: boolean; partialSideFiles: boolean; why?: string }> {
  let inConversation = false
  let written = 0
  let rootSideFile = false
  let partialSideFiles = false
  let why: string | undefined
  const text = helperLine(move, toolUseId, at, note)
  // The named row first (stored at once where Claude Code has named rows), then the
  // line for the agent. "In the conversation" is either: where there are named rows the line
  // may still wait for a request, and where there are none the line is stored at once.
  const isNamed = await markHold($, { move, toolUseId, at, madeBy: agentId })
  if (isNamed) inConversation = true
  // The line alone counts as "in the conversation" only on a Claude Code without
  // named rows, where a line is all there is. Where named rows exist, an accepted line is only
  // handed over: it waits for the next request to the model and can be lost before then.
  let isLine = false
  for (let attempt = 0; attempt < (isNamed ? 1 : 2); attempt += 1) {
    try {
      const row = await $.session.append({ message: { type: 'user', content: [{ type: 'text', text }] } })
      if ('deny' in row && row.deny) why = `refused: ${short(row.deny)}`
      else {
        isLine = true
        break
      }
    } catch (err) {
      why = short(err)
    }
  }
  if (isLine && !isNamed) {
    if (await lineIsAll($)) inConversation = true
    else why = "the plugin's named row for the move was not taken; the line was handed to Claude Code, which stores it only when the next request to the model carries it"
  }
  try {
    const all = await $.agent.list().catch(() => [])
    const chain: string[] = []
    for (let id: string | undefined = agentId; id && okId(id) && !chain.includes(id) && chain.length < 16; id = all.find(a => a.id === id)?.parentId) chain.push(id)
    const body = JSON.stringify({ v: V, session, move, toolUseId, madeBy: agentId, at }, null, 1) + '\n'
    const folder = `${await dir($)}/helper-holds`
    for (const id of chain) {
      try {
        await $.fs.write(`${folder}/${id}.json`, body)
        written += 1
        if (id === chain.at(-1) && !all.find(a => a.id === id)?.parentId) rootSideFile = true
      } catch (err) {
        why = why ?? short(err)
      }
    }
    partialSideFiles = written > 0 && (written < chain.length || !rootSideFile)
  } catch (err) {
    why = why ?? short(err)
  }
  return { inConversation, isLine, inSideFile: written > 0, rootSideFile, partialSideFiles, why }
}

// A Claude Code without named rows (tried, see tryNamed): there a line is the whole mark.
const lineIsAll = async ($: Engine): Promise<boolean> => {
  try {
    return (await namedKept($, await $.session.id())) === 'no'
  } catch {
    return false
  }
}

// v1.23 A4 (Kimi 6): the helper's note reaches the main agent in this line, quoted and bounded: on one line, at most
// 300 characters, with no square brackets (so nothing in it can read as one of the plugin's marks). The person's
// screens and the record keep the whole note.
// Fourth pass F11: quoted as a JSON string (a quotation mark in the note cannot end it early), cut on a whole character
// (300 characters, not UTF-16 units), and "shortened here" promises no place where the whole note is.
const NOTE_IN_LINE = 300
const NOTE_SUFFIX = '... (shortened here)'
export function noteInLine(note: string): string {
  const flat = Array.from(note.replace(BREAKS, ' ').replace(/\n/g, ' ').replace(/\s+/g, ' ').trim().replace(/\[/g, '(').replace(/\]/g, ')'))
  return JSON.stringify(flat.length > NOTE_IN_LINE ? flat.slice(0, NOTE_IN_LINE - NOTE_SUFFIX.length).join('') + NOTE_SUFFIX : flat.join(''))
}
// v1.23 A1. A note per helper whose move a release ended, in helper-released/<its id>.json, handed to that
// helper's own conversation at the start of its next run: Claude Code takes a row for a subagent only while its loop
// runs, and a run counts from its turn.start, where an awaited row rides its first request (the reference,
// SessionAppendArgs.agentId). The note goes once; a later release writes it again.
// Fourth pass F9: kept under the session's own folder (helper-released/<session>/<helper>.json), so that a copy of the
// session (a fork keeps the helpers' ids) cannot write over the first session's note; each helper's note is tried by
// itself, and one that cannot be written is recorded and does not keep the others from theirs. Best effort: two runs
// of one helper at the very same moment can both be told, or the later note can go with the earlier one.
const releasedNote = async ($: Engine, session: string, agentId: string) => `${await dir($)}/helper-released/${session}/${agentId}.json`
async function leaveReleaseNotes($: Engine, session: string, holds: Array<Hold | undefined>, release: string, at: string, copy = '', now?: string): Promise<void> {
  const seenIds = new Set<string>()
  for (const h of holds) {
    if (!h?.agentId || !okId(h.agentId) || seenIds.has(h.agentId)) continue
    seenIds.add(h.agentId)
    try {
      await $.fs.write(await releasedNote($, session, h.agentId), JSON.stringify({ v: 1, session, release, at, move: h.move, ...(h.move === 'archive' && copy ? { copy } : {}), ...(now ? { now } : {}) }) + '\n')
    } catch (err) {
      await record($, 'helper-release-note-not-written', session, { agentId: h.agentId, release, why: short(err) }).catch(() => false)
    }
  }
}
// v1.24 (W1, W2): with the copy sentence of the release after an Archive, and the closing sentence.
// L2 (ninth pass; new words, for Grant's OK): where a newer move held the session again, which one stands now.
export const releaseNoteForHelper = (move: string, at: string, copy = '', now?: string) =>
  `Five Moves: the person released this session at ${at}. The ${move === 'archive' ? 'Archive' : 'Pause'} you chose earlier has ended, ${now ? `but a newer move holds the session again: it ${isNowState(now)}.` : 'and the session is ACTIVE again.'} ${RELEASE_END}${move === 'archive' && copy ? ` ${copy}` : ''} ${RELEASE_EARLIER}`
async function tellReleased($: Engine, agentId: string): Promise<void> {
  if (!okId(agentId)) return
  const session = await $.session.id()
  if (!okId(session)) return
  const path = await releasedNote($, session, agentId)
  if (!(await $.fs.exists(path))) return
  let j: unknown
  try {
    j = JSON.parse(await $.fs.read(path))
  } catch {
    return
  }
  if (!isObj(j) || j.session !== session || !isStr(j.at) || (j.move !== 'pause' && j.move !== 'archive')) return
  // turn.start delivers only after observing ACTIVE. j.now described the earlier release.
  const row = await $.session.append({ message: { type: 'user', content: [{ type: 'text', text: releaseNoteForHelper(j.move, j.at, isStr(j.copy) ? j.copy : '') }] }, agentId })
  if ('deny' in row && row.deny) return
  await $.fs.remove(path).catch(() => undefined)
  await record($, 'helper-told-of-release', session, { agentId, release: j.release })
}
const helperLine = (move: Move, toolUseId: string, at: string, note?: string) =>
  `Five Moves: a helper agent chose ${move === 'archive' ? 'Archive' : 'Pause'} at ${at}. The whole session is held.${note ? ` Its note: ${noteInLine(note)}` : ''} [five-moves hold ${move} ${toolUseId}]`

// Retry missing writes at most every three seconds. With old rowMissing states, retry both.
async function retryHelperRow($: Engine, s: SessionState): Promise<void> {
  const h = s.hold
  if (!h || (!h.rowMissing && !h.lineMissing) || s.state === 'ACTIVE') return
  const clock = await $.clock.now()
  if (clock - (rowTried.get(s.session) ?? 0) < 3000) return
  rowTried.set(s.session, clock)
  let isIn = !h.rowMissing || await markHold($, { move: h.move, toolUseId: h.toolUseId, at: h.at, madeBy: h.agentId })
  const needsLine = h.lineMissing ?? h.rowMissing
  let isLine = !needsLine
  if (needsLine) {
    try {
      const row = await $.session.append({ message: { type: 'user', content: [{ type: 'text', text: helperLine(h.move, h.toolUseId, h.at, h.note) }] } })
      isLine = !('deny' in row && row.deny)
    } catch {
      // Keep the refused line pending.
    }
  }
  if (!isIn && isLine) isIn = await lineIsAll($)
  if (!(h.rowMissing && isIn) && !(needsLine && isLine)) return
  const updated = (cur: SessionState | undefined) => {
    if (cur?.hold?.toolUseId !== h.toolUseId || (!cur.hold.rowMissing && !cur.hold.lineMissing)) return undefined
    const rowMissing = cur.hold.rowMissing && !isIn
    const lineMissing = (cur.hold.lineMissing ?? cur.hold.rowMissing) && !isLine
    return { ...cur, hold: { ...cur.hold, rowMissing: rowMissing || undefined, lineMissing: rowMissing ? !!lineMissing : lineMissing || undefined } }
  }
  const unsaved = updated(mem.get(s.session))
  if (unsaved) mem.set(s.session, unsaved)
  await change($, s.session, updated)
  if (isIn && isLine) await record($, 'helper-line-written', s.session, { toolUseId: h.toolUseId, when: 'a later try' })
}

// Every part the copy code reads is looked at here. v1.16 took a list for a list
// whatever was in it: `owed: [null]` passed, and the copy code then failed on it after an
// Archive had already taken effect. A status that does not pass is no status: its readers take
// the copy as owed and work the debts out again from the state.
function parseCopyStatus(text: string, session: string): CopyStatus {
  const st = JSON.parse(text) as CopyStatus
  const str = (x: unknown): x is string => typeof x === 'string'
  const list = (x: unknown, each: (item: Record<string, unknown>) => boolean): boolean => Array.isArray(x) && x.every(item => isObj(item) && each(item))
  const bad = new Error('copy status not in the current format')
  if (!isObj(st) || st.v !== COPY_V || st.session !== session || typeof st.tries !== 'number' || (st.status !== 'saved' && st.status !== 'owed')) throw bad
  if (!list(st.owed, o => str(o.archive) && str(o.since) && str(o.why))) throw bad
  if (st.good !== undefined && !(isObj(st.good) && str(st.good.dest) && str(st.good.digest) && typeof st.good.bytes === 'number' && Array.isArray(st.good.holds) && st.good.holds.every(str))) throw bad
  if (st.stale !== undefined && !(isObj(st.stale) && str(st.stale.since) && str(st.stale.why))) throw bad
  if (st.elsewhere !== undefined && !list(st.elsewhere, x => str(x.archive) && str(x.session) && str(x.dest))) throw bad
  if (st.dropped !== undefined && !list(st.dropped, x => str(x.archive) && str(x.session) && str(x.dest))) throw bad
  if (![st.source, st.unwritten, st.lastTry, st.nextTry, st.lastTryFailed, st.lastLabel].every(x => x === undefined || str(x))) throw bad
  // The re-read of the copy is looked at too.
  const r = st.copyReadable as unknown
  if (r !== undefined && !(isObj(r) && str(r.at) && typeof r.intact === 'boolean' && [r.why, r.dest, r.digest].every(x => x === undefined || str(x)))) throw bad
  if (st.good !== undefined && !(str(st.good.checkedAt) && typeof st.good.files === 'number')) throw bad
  return st
}

// A text that is JSON naming this session (tenth pass C13, E3).
function namesSession(raw: string | undefined, session: string): boolean {
  try {
    const j: unknown = JSON.parse(raw ?? '')
    return isObj(j) && j.session === session
  } catch {
    return false
  }
}
async function copyStatus($: Engine, session: string): Promise<CopyStatus | undefined> {
  if (!okId(session)) throw new Error('unusable session id')
  const path = `${await dir($)}/copies/${session}.json`
  if (!(await $.fs.exists(path))) return undefined
  return parseCopyStatus(await $.fs.read(path), session)
}

// The Archive that is in force for a session right now, read from its state (a hold this
// program could not save counts). The copy's debt is worked out from this, not only from the
// copy status file: a status file that could not be written at the move must not hide a debt.
async function archiveHold($: Engine, session: string): Promise<Hold | undefined> {
  const s = mem.get(session) ?? (await readDisk($, session, iso(await $.clock.now())).catch(() => undefined))
  return s && s.state === 'ARCHIVED' && s.hold?.move === 'archive' && s.hold.toolUseId ? s.hold : undefined
}
const archiveInForce = async ($: Engine, session: string) => (await archiveHold($, session))?.toolUseId
// For the copy's words: the Archive in force, '' when the session is ARCHIVED with no usable Archive
// call named, undefined when it is not ARCHIVED (see copyKind).
async function archiveForWords($: Engine, session: string): Promise<string | undefined> {
  const s = mem.get(session) ?? (await readDisk($, session, iso(await $.clock.now())).catch(() => undefined))
  return s ? archiveId(s) : undefined
}
// An Archive is over only when that is known: the state is read and
// says ACTIVE. A state that cannot be read, a FAULT, or a held state with no usable hold is not a
// release, and the copy goes on being followed.
// A session PAUSED by a Pause made after the release is over its Archive too: it can only have
// paused once it worked again. Before only ACTIVE counted, and a window that still
// followed the old Archive copied the later work at close.
// Whether every Archive a saved copy serves has a release on record: a release file the person's own
// /fm-release wrote for this session, covering it. The state file is not needed for this (it may be damaged
// by now), so every state that follows a recorded release is treated alike. First the session's own note of
// its completed releases (released/<session>.json, written only once a release's state was saved); where an
// Archive is not in it (a release made by an earlier build), the newest 500 release files, within the time the
// caller has (at most two seconds). Only for the question "may this window stop following the session"; what
// a hold is still decided by the state and the conversation, as everywhere else.
async function releasedOnRecord($: Engine, session: string, holds: string[], budgetMs = 2000): Promise<boolean> {
  if (!holds.length) return false
  const left = new Set(holds)
  for (const h of await releasedNoted($, session)) left.delete(h)
  if (!left.size) return true
  const started = await $.clock.now()
  const names = (await $.fs.list(`${await dir($)}/releases`).catch(() => []))
    .filter(entry => entry.kind === 'file' && entry.name.endsWith('.json'))
    .map(entry => entry.name.slice(0, -5))
    .sort()
    .slice(-500)
  for (const id of names.reverse()) {
    if ((await $.clock.now()) - started > Math.min(2000, budgetMs)) break
    const rel = await releaseOnFile($, id)
    if (rel && rel.session === session) for (const h of rel.covers) left.delete(h)
    if (!left.size) return true
  }
  return false
}

// The session's own note of the holds its completed releases covered: written after the release's state was
// saved, so a release file whose state change was lost is not in it. Kept apart from the global releases/
// folder, so that how many other sessions released since does not matter. The newest 1,000 ids.
async function releasedNoted($: Engine, session: string): Promise<string[]> {
  try {
    const j: unknown = JSON.parse(await $.fs.read(`${await dir($)}/released/${session}.json`))
    return isObj(j) && j.session === session && Array.isArray(j.covers) ? j.covers.filter(isStr) : []
  } catch {
    return []
  }
}
async function noteReleased($: Engine, session: string, covers: string[]): Promise<void> {
  if (!covers.length || !okId(session)) return
  const all = [...new Set([...(await releasedNoted($, session)), ...covers])].slice(-1000)
  await $.fs.write(`${await dir($)}/released/${session}.json`, JSON.stringify({ v: 1, session, covers: all }) + '\n').catch(() => undefined)
}

async function isReopened($: Engine, session: string): Promise<boolean> {
  if (mem.has(session)) return false
  const s = await readDisk($, session, iso(await $.clock.now())).catch(() => undefined)
  return s !== undefined && (s.state === 'ACTIVE' || (s.state === 'PAUSED' && s.hold !== undefined && s.hold.move !== 'archive'))
}

// An Archive this session carries and did not make (the hold came with the conversation when
// the session was copied, or was found there as a helper's line): its own call and receipt
// are in the conversation files of the session that made it, not in this one's. Look for a
// checked copy, kept for another session, that holds it; the helper reads that copy again
// (is it still whole, does it hold this Archive with its receipt) before it is named.
// Bounded: at most 300 status files and two seconds, and at most once a minute per session. In name
// order, going on where the last search for this session stopped (kept in find-scan.json), round and round, so
// that every status file gets its turn; before each search began at the front of the listing,
// and a copy beyond the first 300 was never found.
async function findElsewhere($: Engine, session: string, archives: Set<string>, now: string): Promise<Elsewhere | undefined> {
  const where = await dir($)
  const started = await $.clock.now()
  const names = (await $.fs.list(`${where}/copies`))
    .filter(entry => entry.kind === 'file' && entry.name.endsWith('.json'))
    .map(entry => entry.name.slice(0, -5))
    .filter(other => okId(other) && other !== session)
    .sort()
  const place = `${where}/find-scan.json`
  let stops: Record<string, string> = {}
  try {
    const j: unknown = JSON.parse(await $.fs.read(place))
    if (isObj(j) && isObj(j.after)) stops = Object.fromEntries(Object.entries(j.after as Record<string, unknown>).filter((x): x is [string, string] => okId(x[0]) && isStr(x[1])))
  } catch {
    // none yet: from the first name
  }
  const after = stops[session] ?? ''
  const from = Math.max(0, names.findIndex(name => name > after))
  let looked = 0
  let last: string | undefined
  let hit: Elsewhere | undefined
  for (const other of [...names.slice(from), ...names.slice(0, from)]) {
    if (looked >= 300 || (looked > 0 && (await $.clock.now()) - started > 2000)) break
    looked += 1
    last = other
    try {
      const st = await copyStatus($, other)
      const g = st?.good
      if (!g) continue
      const wanted = g.holds.filter(id => archives.has(id))
      if (!wanted.length) continue
      const kept = await helper<{ ok: boolean; intact?: boolean; holds?: string[] }>($, 'kept', { session: other, dest: g.dest, destRoot: `${where}/archives/${other}`, digest: g.digest, wanted }, 5000)
      const archive = wanted.find(id => kept.holds?.includes(id))
      if (kept.ok && kept.intact === true && archive) {
        hit = { archive, session: other, dest: g.dest, digest: g.digest, checkedAt: g.checkedAt, seenAt: now }
        break
      }
    } catch {
      // one status file that cannot be read does not end the search
    }
  }
  // Where this search stopped; a search that found its copy begins at the front next time. At most 200 sessions kept.
  const next = { ...stops }
  delete next[session]
  if (!hit && last !== undefined && names.length > looked) next[session] = last
  const keep = Object.fromEntries(Object.entries(next).slice(-200))
  if (JSON.stringify(keep) !== JSON.stringify(stops)) await $.fs.write(place, JSON.stringify({ v: 1, after: keep }) + '\n').catch(() => undefined)
  return hit
}

// A copy kept for another session, which this session names for an Archive it carries: read
// again by the helper every time this session's own copy is checked. It goes on being named
// only while it is still there, still has the content it was checked to have, and still holds
// that Archive with its receipt. Anything else, a helper that cannot answer included, is "no".
async function stillElsewhere($: Engine, x: Elsewhere, now: string, timeoutMs = 5000): Promise<Elsewhere | undefined> {
  try {
    if (!okId(x.session) || !isStr(x.digest) || !isStr(x.dest)) return undefined
    const kept = await helper<{ ok: boolean; intact?: boolean; holds?: string[] }>(
      $,
      'kept',
      { session: x.session, dest: x.dest, destRoot: `${await dir($)}/archives/${x.session}`, digest: x.digest, wanted: [x.archive] },
      Math.max(1000, Math.min(5000, timeoutMs)),
    )
    return kept.ok && kept.intact === true && kept.holds?.includes(x.archive) === true ? { ...x, seenAt: now } : undefined
  } catch {
    return undefined
  }
}
// Two texts of one copy's folder. On Windows "/" and "\\" both part the names of a path, and
// the helper has named such a folder with the two mixed (to v1.11) and with "\\" throughout
// (from v1.12): there, two texts that differ only in that name one folder. On
// Linux a "\\" is a letter of a name like any other, and the two texts name two folders; so
// the two are taken for one on Windows only (taken for one everywhere, a whole copy
// under the one name was dropped for a gone copy under the other, and the status said owed).
// This does bear on whether a copy counts: an entry matched here as gone leaves the list that
// isKept reads. The wrong match drops a good entry (owed for saved); the missed match keeps a
// gone one (saved for owed, as v1.12 did on Windows).
// "On Windows" is the one decision of onWindows (and nothing else): the helper's own
// word when it has answered (it knows its system; so a name on Linux that begins like a drive,
// "C:\\x", is not folded, and a Windows path given without its root, "C:cfg\\x", is), else the shape of
// the session's folder, else of the plugin's own folder, else Windows' variable OS. Before, a
// text that began as only a Windows path was also folded while the helper had not answered, even where the
// session's folder had said Linux.
// NOT folded, on purpose: the "\\?\\" some Windows calls put in front, and letter case. Neither
// this module nor the helper writes a copy's folder in those forms (the helper only turns "/"
// into "\\", and resolves nothing), and case does tell two folders apart where Windows is set
// to mind it. A status file rewritten by hand in such a form is the missed match above.
const samePath = (a: string, b: string, win: boolean) => a === b || (win && a.replace(/\\/g, '/') === b.replace(/\\/g, '/'))
const sameCopy = (a: Elsewhere, b: Elsewhere, osSaysWindows: boolean) => a.archive === b.archive && a.session === b.session && samePath(a.dest, b.dest, osSaysWindows)

const receiptOnFile = (st: CopyStatus | undefined, id: string) => st?.good?.holds.includes(id) || st?.elsewhere?.some(x => x.archive === id)

const NOT_MADE_HERE =
  "this session did not make the Archive it is held by: the hold came with its conversation, and the Archive's own call and receipt are not in this session's files. No checked copy that holds them was found under another session in this plugin's folder"
const LATER_RUN_WAITS = [60, 300, 1800, 10800, 86400] // seconds later runs leave a copy alone after 3, 4, 5... of their own tries in a row did not end the debt

// Archive keeps the whole record: the helper copies the app's conversation file (and the folder
// beside it, which holds the helper agents' conversations) into a new folder of the plugin's,
// compares the copy with the original, and reads the copy to see which Archive calls it holds
// together with their receipts. Nothing is deleted or changed; older copies stay.
//
// What this answers is whether the conversation as it is now is saved, not whether some copy
// exists:
//   - every Archive owes a copy that holds that Archive's own call and its receipt. The debt
//     is kept per Archive, so a second Archive never replaces the first one's debt.
//   - a try that fails, for any reason, never leaves "saved": the last checked copy is kept and
//     named, and the status says it is not known to be up to date.
//   - the status file is replaced under the helper's lock, from the status as it is on disk at
//     that moment. A slower try cannot write over a newer one, and a debt ends only when the
//     copy on file was read and found to hold that Archive.
// With `archive` given (at the move itself), a new debt starts.
// `foundAt`: a path of this session's conversation file that the later-run upkeep found in Claude Code's own projects
// folder (tenth pass T2). It is taken as a path from file: the helper checks where it lies before anything is copied.
// `deadline` (tenth pass E1): for a later run, the time after which no copy is started; past it the try ends before the
// copy, with nothing written and nothing recorded (NOT_ADMITTED), and the debt is left for a later run.
async function keepCopy($: Engine, session: string, label: string, timeoutMs: number, archive?: string, hurry = false, foundAt?: string, deadline?: number): Promise<CopyStatus> {
  const clock = await $.clock.now()
  const now = iso(clock)
  copyTried.set(session, clock)
  const where = await dir($)
  let prev: CopyStatus | undefined
  try {
    prev = await copyStatus($, session)
  } catch {
    prev = undefined
  }
  const held = archive ? undefined : await archiveHold($, session)
  const state = mem.get(session) ?? (await readDisk($, session, now).catch(() => undefined))
  const stillOwed = state?.copyOwed ?? []
  // A session that is no longer archived (the person released it, here or in another
  // window) and whose copy is saved is not followed any more: nothing is copied again, at close or
  // anywhere. Up to v1.20 another window that still had the session in its watch went on copying
  // the conversation after the release. A copy still owed stays owed and is still tried.
  if (!archive && !held && prev && prev.status === 'saved' && !prev.stale && !prev.unwritten && !stillOwed.some(x => !receiptOnFile(prev, x)) && ((await isReopened($, session)) || (await releasedOnRecord($, session, [...(prev.good?.holds ?? []), ...(prev.elsewhere ?? []).map(x => x.archive)], hurry ? Math.floor(timeoutMs / 2) : 2000)))) {
    watched.delete(session)
    copyOpen.delete(session)
    copyKnown.set(session, prev)
    return prev
  }
  const inForce = archive ?? held?.toolUseId
  // The hold was read back from the conversation, not made by a move in this run of the session.
  const isCarried = held?.inheritedFrom !== undefined
  const wanted = [...new Set([archive, inForce, ...stillOwed, ...(prev?.owed.map(o => o.archive) ?? []), ...(prev?.good?.holds ?? [])].filter((x): x is string => typeof x === 'string' && x !== ''))]
  // A path the app gave in this run is used as it is. A path taken from the status file is
  // checked by the helper first: only a conversation file of this session, inside this Claude
  // Code's own folder, is copied.
  let known = transcripts.get(session)
  // Where no hook has told the conversation file's path in this run yet (after a
  // reload, say), Claude Code's own account of this session gives it. Only for the session this
  // program is on: $.session.info() speaks of that one.
  if (!known) {
    try {
      if ((await $.session.id()) === session) {
        const p = (await $.session.info()).transcriptPath
        if (p) {
          known = p
          transcripts.set(session, p)
        }
      }
    } catch {
      // not known, as before
    }
  }
  const src = known ?? prev?.source ?? foundAt
  let tried: CopyTry
  if (!src) tried = { ok: false, why: PATH_UNKNOWN }
  else {
    try {
      const root = await configDir($)
      if (deadline !== undefined && (await $.clock.now()) > deadline) throw NOT_ADMITTED
      tried = await helper<CopyTry>(
        $,
        'copy',
        { session, src, root, fromStatus: known === undefined, destRoot: `${where}/archives/${session}`, label, wanted, prev: prev?.good && { dest: prev.good.dest, digest: prev.good.digest } },
        timeoutMs,
      )
      if (!tried.ok && tried.kind === 'no-source') {
        // The original is gone; the copy is read again by itself (is it whole?),
        // except at close, which has no time for it.
        const g = prev?.good
        let readable: { at: string; intact: boolean; why?: string; dest?: string; digest?: string } | undefined
        if (g && !hurry) {
          // Tied to this very copy (dest and digest), with the helper's reason.
          try {
            const k = await helper<{ ok: boolean; intact?: boolean; why?: string }>($, 'kept', { session, dest: g.dest, destRoot: `${where}/archives/${session}`, digest: g.digest, wanted: g.holds }, Math.max(1000, Math.min(5000, timeoutMs)))
            readable = { at: now, intact: k.ok && k.intact === true, ...(k.ok && k.intact === true ? {} : { why: typeof k.why === 'string' ? short(k.why) : 'not whole' }), dest: g.dest, digest: g.digest }
          } catch (err) {
            readable = { at: now, intact: false, why: short(err), dest: g.dest, digest: g.digest }
          }
        }
        tried = { ok: false, why: g ? 'the conversation file is no longer where it was' : NOT_WRITTEN, readable }
      }
    } catch (err) {
      if (err === NOT_ADMITTED) throw err
      tried = { ok: false, why: short(err) }
    }
  }
  const result = tried
  // This session's own copy is made and does not hold the Archive in force, and the hold was
  // carried in, not made here: its call and receipt may be in the copy kept for the session
  // that made it. Looked for at most once a minute.
  // A copy kept for another session that was named at an earlier try is read again at this
  // one, as this session's own copy is. One that fails is dropped, here and in the status
  // file, and may be looked for anew at once. The one exception is the try made while the
  // session closes, which has under a second in all: it reads nothing again and looks for
  // nothing, and leaves what is on file as it is, with the time it was last read (the next
  // status command or later run reads it).
  const reread: Elsewhere[] = []
  const gone: Elsewhere[] = []
  if (!hurry)
    for (const x of prev?.elsewhere ?? []) {
      const again = await stillElsewhere($, x, now, timeoutMs)
      if (again) reread.push(again)
      else gone.push(x)
    }
  if (gone.length) elsewhereTried.delete(session)
  let found: Elsewhere | undefined
  // Releases before inheritedCopyOwed existed kept only the IDs. For those debts the same
  // bounded search may establish provenance by reading a matching call and receipt.
  const inherited = state?.inheritedCopyOwed ?? [...stillOwed, ...(prev?.dropped ?? []).map(x => x.archive),
    ...(prev?.owed ?? []).filter(o => o.why.startsWith(NOT_MADE_HERE)).map(o => o.archive)]
  const missing = new Set([...inherited, ...(inForce && isCarried ? [inForce] : [])].filter(id =>
    result.ok && !result.holds.includes(id) && !reread.some(x => x.archive === id)))
  if (!hurry && missing.size && clock - (elsewhereTried.get(session) ?? 0) >= 60000) {
    // Marked as tried once the look is over, not when it starts. A try
    // of the same session running at the same time (the start's upkeep beside a status command)
    // then looks too, instead of answering "not found" from a look that has not finished.
    found = await findElsewhere($, session, missing, now).catch(() => undefined)
    elsewhereTried.set(session, clock)
  }
  // The status write this try began from. A copy put on file by a later write than that one
  // was not there when this try began, so this try says nothing about it and never replaces
  // it. (Times cannot order two tries that begin in the same millisecond; write numbers can.)
  const basis = prev?.tries ?? 0
  const osSaysWindows = await onWindows($) // The one decision
  // The borrowed copies this try is the first to find gone. Another try of the
  // same session that ran at the same time (the start's upkeep no longer holds up a status command)
  // may have written the same loss already (it is then in the file's "dropped" list); only the
  // first writes it into the record.
  let takenOff: Elsewhere[] = []
  const merge = (cur: CopyStatus | undefined): CopyStatus => {
    takenOff = gone.filter(d => !(cur?.dropped ?? []).some(x => x.archive === d.archive && samePath(x.dest, d.dest, osSaysWindows)))
    const owed = [...(cur?.owed ?? [])]
    const add = (id: string | undefined, why: string) => {
      // A debt first written later (the status was lost, or could not be written at the
      // move) is dated from the Archive's own time, when the hold in force has one, not from now.
      const at = held && held.toolUseId === id ? stampMs(held.at) : undefined
      if (id && !owed.some(o => o.archive === id)) owed.push({ archive: id, since: at !== undefined && at <= clock ? iso(at) : now, why })
    }
    const rev = (cur?.tries ?? 0) + 1
    let good = cur?.good
    let stale = cur?.stale
    const isNewerOnFile = good !== undefined && (good.rev ?? 0) > basis
    if (result.ok) {
      if (!isNewerOnFile) {
        // The Archive this copy was made for: the one in force at this try, else (the same folder) the one it was
        // made for before. The reading page opens on it, also when the page is made later.
        const cause = inForce && result.holds.includes(inForce) ? inForce : prev?.good?.dest === result.dest && isStr(prev.good.cause) && result.holds.includes(prev.good.cause) ? prev.good.cause : result.holds[0]
        good = { dest: result.dest, bytes: result.bytes, files: result.files, digest: result.digest, sig: result.sig, copySig: result.copySig, checkedAt: now, holds: result.holds, rev, ...(cause ? { cause } : {}) }
        stale = undefined
      }
    } else if (good && !isNewerOnFile) stale = stale ?? { since: now, why: result.why }
    const holds = good?.holds ?? []
    // What is on file now, less what this try read again and found wanting; what it read again
    // and found whole gets the time of this reading. (An entry a newer try put on file, which
    // this one did not read, stays as that try left it.)
    const still = (cur?.elsewhere ?? []).filter(x => !gone.some(d => sameCopy(d, x, osSaysWindows))).map(x => reread.find(r => sameCopy(r, x, osSaysWindows)) ?? x)
    const elsewhere = [...still, ...(found && !still.some(x => x.archive === found?.archive) ? [found] : [])].filter(x => !holds.includes(x.archive))
    const isKept = (id: string) => holds.includes(id) || elsewhere.some(x => x.archive === id)
    if (!isKept(archive ?? '')) add(archive, NOT_MADE_YET)
    if (!isKept(inForce ?? '')) add(inForce, NO_RECEIPT_YET)
    // An Archive the state still owes a copy (kept through a release) is owed here too, though the
    // copy status on file does not name it (it could not be written at the move). Before a copy
    // that did not hold it was called "saved".
    for (const id of stillOwed) if (!isKept(id)) add(id, NO_RECEIPT_YET)
    const left = owed.filter(o => !isKept(o.archive))
    // A copy that was named and then dropped stays on file, with when, for as long as its
    // Archive is owed: the status goes on saying what happened, not only the try that saw it.
    const dropped = [...(cur?.dropped ?? []).filter(d => !gone.some(x => x.archive === d.archive && samePath(x.dest, d.dest, osSaysWindows))), ...gone.map(x => ({ archive: x.archive, session: x.session, dest: x.dest, at: now }))].filter(d => !isKept(d.archive))
    const lost = dropped.find(d => d.archive === inForce)
    const notHere = NOT_MADE_HERE + (lost ? ` (the checked copy kept for session ${lost.session} that held them, ${shownPlace(lost.dest)}, was read again at ${lost.at} and was gone, changed, or could not be read)` : '')
    const failed = result.ok ? (left.length ? (isCarried && left.some(o => o.archive === inForce) ? notHere : NO_RECEIPT_YET) : undefined) : result.why
    const isSaved = left.length === 0 && !stale && good !== undefined
    // The session's own tries (turn end, prompt, status, close) are never held back. Later runs
    // try twice with no wait (so a repair is picked up by the next run); from the third failure
    // in a row they wait, longer each time.
    const laterFailures = isSaved ? 0 : (archive ? 0 : (cur?.laterFailures ?? 0)) + (label === 'at-later-run' ? 1 : 0)
    return {
      v: COPY_V,
      session,
      status: isSaved ? 'saved' : 'owed',
      owed: left.map(o => ({ ...o, why: failed ?? o.why })),
      stale,
      good,
      elsewhere: elsewhere.length ? elsewhere : undefined,
      dropped: dropped.length ? dropped : undefined,
      source: known ?? cur?.source ?? prev?.source ?? (result.ok ? foundAt : undefined),
      tries: rev,
      laterFailures,
      lastTry: now,
      nextTry: laterFailures >= 3 ? iso(clock + 1000 * (LATER_RUN_WAITS[Math.min(laterFailures - 2, LATER_RUN_WAITS.length) - 1] ?? 60)) : undefined,
      lastTryFailed: failed,
      copyReadable: result.ok ? undefined : (result.readable ?? cur?.copyReadable),
      lastLabel: label,
    }
  }
  let st = merge(prev)
  try {
    if (!okId(session)) throw new Error('unusable session id')
    let isLeft = false
    await update($, `${where}/copies/${session}.json`, `${where}/locks/${session}.copy.lock`, (raw, unread) => {
      // E3, E6: a later run leaves alone a status that has become unreadable, or another session's, while it copied,
      // even one whose text, as read here, would pass as a status.
      if (label === 'at-later-run' && (unread !== undefined || (raw !== undefined && !namesSession(raw, session)))) return void (isLeft = true)
      let cur: CopyStatus | undefined
      try {
        cur = raw === undefined ? undefined : parseCopyStatus(raw, session)
      } catch {
        cur = undefined // a status file that cannot be read is replaced; the debts are worked out again from the state
      }
      st = merge(cur)
      return jsonText(st, 1)
    }, hurry)
    if (isLeft) throw new Error('copy status not in the current format')
  } catch (err) {
    // What was found is still true, but it is not on file: said to the person, and the session
    // stays among those to try again.
    st = { ...st, unwritten: short(err), lastTryFailed: `${st.lastTryFailed ? `${st.lastTryFailed}; ` : ''}the copy status could not be written (${short(err)})` }
  }
  if (st.status === 'owed' || st.unwritten) copyOpen.add(session)
  else copyOpen.delete(session)
  copyKnown.set(session, st)
  clockSeen = await $.clock.now().catch(() => clockSeen) // the time of reading, for this very status
  // Written down only when the status write that notes the loss went
  // through; a try whose write failed leaves it to the next try, which finds the loss again.
  if (!st.unwritten) for (const x of takenOff) await record($, 'borrowed-copy-dropped', session, { archive: x.archive, of: x.session, dest: x.dest, lastSeenWhole: x.seenAt })
  // Every finished, checked copy gets its reading page, whenever it was made (at a dropped prompt, at a release),
  // not only the one made when a turn ends. In the background; its own failure changes nothing here. Never at
  // close (hurry: there is no time, and a page cut off there would stand as "being made"), and not from the
  // later-start upkeep, which makes the pages it finds missing itself and waits for them (finishCopies): a copy
  // finished at close gets its page there, at the next start, or at /fm-status.
  const made = st.good
  if (runPython && !hurry && label !== 'at-later-run' && made && st.status === 'saved' && !st.stale && (made.holds.length || st.elsewhere?.length))
    void makePage($, session, made, 'later', causeOf(made, st.elsewhere)).catch(() => undefined)
  return st
}

// The copy in one plain sentence, for the short /fm-status.
// A copy made and checked whose status file could not be written is said as saved, with that
// said beside it (what is on file still says owed, and the refusal goes by the file's rule).
// Only for a copy this very try made and checked (its status says saved); a copy
// still owed whose status could not be written is said as not saved, with why.
const shownKind = (st: CopyStatus, inForce?: string): CopyKind => (st.unwritten && st.status === 'saved' ? copyKind({ ...st, unwritten: undefined }, inForce) : copyKind(st, inForce))
function copyShort(st: CopyStatus, inForce?: string): string {
  const g = st.good
  const r = readableOf(st)
  switch (shownKind(st, inForce)) {
    case 'saved': {
      // Where the Archive's own call and receipt are in a copy kept for another
      // session (this session carries a helper's Archive), that folder is named too: both are needed.
      const other = (st.elsewhere ?? []).filter(x => inForce === undefined || inForce === '' || x.archive === inForce)
      const both = other.length ? ` This conversation is there; the Archive's own call and receipt are in the copy kept for session ${other.map(x => `${x.session}, in ${shownPlace(x.dest)}`).join('; and for session ')}. Keep both folders.` : ''
      return `Archive copy: saved and checked, in ${shownPlace(g?.dest)}.${both}${st.unwritten ? ' The plugin could NOT write this down in its copy status file; it tries again.' : ''}`
    }
    case 'failed':
      return `Archive copy: the last check of the copy in ${shownPlace(g?.dest)} failed (at ${plainTime(r?.at)}); it was last checked whole at ${plainTime(g?.checkedAt)}.`
    case 'kept':
      return `Archive copy: a checked copy is kept in ${shownPlace(g?.dest)}; it last matched the conversation at ${plainTime(g?.checkedAt)} and is not known to match it now.`
    case 'unverified':
      return `Archive copy: the conversation was copied, in ${shownPlace(g?.dest)}, but Five Moves could not verify the Archive that holds this session.`
    case 'pending':
      return 'Archive copy: being made and checked.'
    default:
      return `Archive copy: NOT saved and checked yet (${st.lastTryFailed ?? st.owed[0]?.why ?? st.stale?.why ?? 'unknown'}).${g ? ` The checked copy on file, in ${shownPlace(g.dest)}, does not hold it.` : ''}`
  }
}

function copyLine(st: CopyStatus | undefined, inForce?: string): string {
  const later = 'It is tried again when this turn ends, at the next prompt or status command, when the session closes, and by later runs of the plugin.'
  if (!st) return 'Archive copy: none on record.'
  const g = st.good
  const where = g ? `${g.checkedAt}, ${g.bytes} bytes in ${g.files} file(s), in ${shownPlace(g.dest)}` : ''
  const held = g && g.holds.length ? ` It holds, each with its receipt, the Archive call(s): ${g.holds.join(', ')}.` : ''
  // An Archive this session carries and did not make: where its own call and receipt are kept.
  const carried = (st.elsewhere ?? [])
    .map(
      x =>
        ` That is this session's own conversation. This session did not make the Archive ${x.archive}: the hold came with its conversation when the session was copied, and that Archive's own call and receipt are not in this session's files or in its copy. They are in the checked copy kept for session ${x.session}: ${shownPlace(x.dest)} (checked against its original at ${x.checkedAt}; read again and found whole at ${x.seenAt}). That copy is read again at every check except the short one made as a session closes, and if it is then gone or changed this line stops saying "saved".`,
    )
    .join('')
  const unwritten = st.unwritten ? ` The plugin could NOT write this down in its copy status file (${st.unwritten}); it tries again, and until then a later run checks the copy anew.` : ''
  if (shownKind(st, inForce) === 'saved' && g) return `Archive copy: saved and checked against the original at ${g.checkedAt} (${g.bytes} bytes in ${g.files} file(s)), in ${shownPlace(g.dest)}.${held}${carried}${unwritten}`
  const why = st.lastTryFailed ?? st.owed[0]?.why ?? st.stale?.why ?? 'unknown'
  // A failed re-read of the copy on file is said beside a debt too, not hidden by it.
  if (copyKind(st, inForce) === 'unverified' && g) return `Archive copy: the conversation was copied and checked against the original at ${where}. Five Moves could not verify the Archive that holds this session: its saved state names no Archive call, so nothing shows that this Archive is in the copy.${unwritten}`
  const reread = g ? readableOf(st) : undefined
  const failedRead = reread && !reread.intact ? ` The last check of the copy on file failed (at ${reread.at}${reread.why ? `: ${reread.why}` : ''}).` : ''
  // At the move itself the copy cannot hold the move yet. That is said as
  // the copy being made and checked, not as "NOT saved".
  if (copyKind(st, inForce) === 'pending') return `Archive copy: being made and checked (${why}).${g ? ` The copy on file (${where}) does not hold this Archive's call and its receipt yet.` : ''}${failedRead} ${later}${unwritten}`
  if (g && (st.owed.length || copyKind(st, inForce) === 'owed')) return `Archive copy: NOT saved yet (${why}). The checked copy on file (${where}) does not hold the call and receipt of ${st.owed.length ? `the Archive(s) still owed a copy: ${st.owed.map(o => o.archive).join(', ')}` : 'the Archive in force'}.${failedRead} ${later}${unwritten}`
  if (g) {
    // Two questions, answered apart. A copy that failed its last
    // re-read is not called "kept"; a re-read made for another copy is not shown.
    const r = readableOf(st)
    if (r && !r.intact) return `Archive copy: the last check of the copy in ${shownPlace(g.dest)} failed (at ${r.at}${r.why ? `: ${r.why}` : ''}). It was last checked whole at ${g.checkedAt}.${held} ${later}${unwritten}`
    const canRead = r ? ` The copy can still be read: it was read again at ${r.at} and is whole.` : ''
    return `Archive copy: kept, ${g.bytes} bytes in ${g.files} file(s), in ${shownPlace(g.dest)}.${held}${canRead} It last matched the conversation at ${g.checkedAt}; it is not known to match it now (${why}). ${later}${unwritten}`
  }
  return `Archive copy: NOT saved (${why}). ${later} The conversation itself stays where Claude Code keeps it${st.source ? `: ${shownPlace(st.source)}` : ''}.${unwritten}`
}

// One Archive can leave an early copy (made at the move) beside the final,
// checked one. Said which one is the checked one, and how many other finished copy folders lie
// beside it (kept, not compared with the conversation now). Only folders in
// the helper's own name form for a finished copy count, real folders only (no link); a listing
// that cannot be made counts nothing, and no order in time is claimed.
const FINISHED_COPY = /^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-\d{3}Z_[A-Za-z0-9-]*_[0-9a-f]{6}$/
async function otherCopies($: Engine, session: string, g: GoodCopy | undefined): Promise<number> {
  if (!g || !okId(session)) return 0
  try {
    const mine = g.dest.replace(/\\/g, '/').split('/').pop() ?? ''
    return (await $.fs.list(`${await dir($)}/archives/${session}`)).filter(x => x.kind === 'dir' && !x.isLink && x.name !== mine && FINISHED_COPY.test(x.name)).length
  } catch {
    return 0
  }
}

// Finish Archive copies that are owed, other sessions' too: a debt left by an earlier run, a
// copy not known to be up to date, or an archived session whose conversation or whose copy is
// no longer what was last checked.
// What "no longer" means, and when. Up to 64 MB the helper reads the conversation and the copy
// again and compares their content, each time. Above 64 MB it compares, for both, every file's
// name, size and time of last change (a change that puts all three back is not seen), and the
// whole content only when the last whole check is more than a day old. Nothing here runs on a
// timer: a check happens when a launch of the plugin reaches that session.
// Bounded: one listing of names (of copy statuses and, T2, of saved states), then at most forty sessions looked at and five copies tried,
// none started more than six seconds in. Where it stopped is written down (copy-scan.json) and
// the next run goes on from there, in name order, round and round: every session gets its
// turn however the launches are spaced. A copy that keeps failing is left alone for longer
// each time (so a few stuck ones do not use up every run's tries).
// A copy's page is wanted by the upkeep when there is no note of it, or its note says "being made" for longer than
// a page maker is given (cut off by a crash or a restart): the helper makes such a page again (v1.23; up to v1.22
// a page cut off stayed "being made" here until /fm-status in that very session).
const pageWanted = (p: PageState | undefined, now: number) => {
  if (p === undefined || p.state === 'unchecked') return true // (sixth pass H4: a check that gave no answer is tried again, as before)
  if (p.state !== 'making') return false
  const t = stampMs(p.at)
  return t === undefined || now - t > 120000
}
async function finishCopies($: Engine): Promise<void> {
  const where = await dir($)
  const folder = `${where}/copies`
  const started = await $.clock.now()
  const deadline = started + 6000
  const late = async () => (await $.clock.now()) > deadline
  const listed = async (at: string) =>
    (await $.fs.exists(at))
      ? (await $.fs.list(at))
          .filter(entry => entry.kind === 'file' && entry.name.endsWith('.json'))
          .map(entry => entry.name.slice(0, -5))
          .filter(okId)
      : []
  // Tenth pass T2: a session whose saved state still owes an Archive copy, and whose copy status was never written
  // (every write of it failed, at the move, at the release and at close), has no name in copies/. The saved states
  // with no copy status are in the same round, in the same name order, under the same cursor and bounds.
  const have = new Set(await listed(folder))
  const names = [...new Set([...have, ...(await listed(`${where}/sessions`).catch(() => [] as string[]))])].sort()
  if (!names.length) return
  const place = `${where}/copy-scan.json`
  let after = ''
  try {
    const at: unknown = JSON.parse(await $.fs.read(place))
    if (isObj(at) && isStr(at.after)) after = at.after
  } catch {
    // no place saved yet: start at the first name
  }
  const from = Math.max(0, names.findIndex(name => name > after))
  let looked = 0
  let tried = 0
  let paged = 0
  let last: string | undefined
  // A saved, checked copy with no reading page on record (finished at close, or its page cut off): one per run
  // is made here, and waited for, as part of the upkeep.
  const pageDue = async (session: string, st: CopyStatus | undefined) =>
    runPython && paged < 1 && st?.status === 'saved' && !st.stale && st.good !== undefined && (st.good.holds.length > 0 || (st.elsewhere?.length ?? 0) > 0) && pageWanted(await pageOf($, session, st.good.dest), started)
  const pageIfDue = async (session: string, st: CopyStatus | undefined) => {
    if (st?.good && (await pageDue(session, st))) {
      paged += 1
      await makePage($, session, st.good, 'later', causeOf(st.good, st.elsewhere)).catch(() => undefined)
    }
  }
  // One try: the conversation file looked for where no path is on file (T2), and the copy started only before the
  // deadline.
  const tryCopy = async (session: string, source: string | undefined) => {
    const foundAt = source ? undefined : await conversationOf($, session, deadline)
    if (await late()) return
    tried += 1
    const done = await keepCopy($, session, 'at-later-run', 4000, undefined, false, foundAt, deadline)
    await record($, 'archive-copy', session, { when: 'a later run', status: done.status, why: done.lastTryFailed, dest: done.good?.dest, bytes: done.good?.bytes })
    await pageIfDue(session, done)
  }
  for (const session of [...names.slice(from), ...names.slice(0, from)]) {
    // At least one is always looked at, so a slow listing cannot stop the round for good.
    if (tried >= 5 || looked >= 40 || (looked > 0 && (await late()))) break
    looked += 1
    last = session
    try {
      // C13: a copy status that is JSON naming this session but no status in the current format is taken as absent
      // below; one that cannot be read, or names another session, is left alone (as before, it is passed over).
      const ownBroken = (raw: string | undefined) => {
        if (!namesSession(raw, session)) return false
        try {
          parseCopyStatus(raw ?? '', session)
          return false
        } catch {
          return true
        }
      }
      let parsed = undefined as CopyStatus | undefined // a healthy status, read once
      const broken = have.has(session) && (await copyStatus($, session).then(x => ((parsed = x), false), async () => ownBroken(await $.fs.read(`${folder}/${session}.json`).catch(() => undefined))))
      if (!have.has(session) || broken) {
        // T2: a saved state with no copy status. Read here and parsed, never through the helper: a state that cannot
        // be read so (damaged, too large, not UTF-8) is passed over. The owed status is written first, under the
        // lock, and only where no other writer has made one; the copy is tried only once that write held.
        let owed: string[] = []
        let heldAt: { id: string; at: string } | undefined
        try {
          const raw = await $.fs.read(`${where}/sessions/${session}.json`)
          const s = raw.includes(MARK) ? undefined : parseState(raw, session)
          // C12: an Archive never released has no copyOwed yet; its own hold is owed.
          const held = s?.state === 'ARCHIVED' && s.hold?.move === 'archive' && okId(s.hold.toolUseId) ? [s.hold.toolUseId] : []
          owed = [...new Set([...(s?.copyOwed ?? []).filter(okId), ...held])]
          if (held.length && s?.hold) heldAt = { id: s.hold.toolUseId, at: s.hold.at }
        } catch {
          continue
        }
        if (!owed.length) continue
        const clock = await $.clock.now()
        const now = iso(clock)
        // E2: a debt keeps its Archive's own time where the hold gives a valid one; where none is known its time stays
        // empty, so it is never said as being made, and its reason is the path not known until the first look.
        const since = (archive: string) => (heldAt?.id === archive && (stampMs(heldAt.at) ?? Infinity) <= clock ? heldAt.at : '')
        const first: CopyStatus = { v: COPY_V, session, status: 'owed', owed: owed.map(archive => ({ archive, since: since(archive), why: PATH_UNKNOWN })), tries: 0, laterFailures: 0, lastTry: now, lastLabel: 'at-later-run' }
        const put = await update($, `${folder}/${session}.json`, `${where}/locks/${session}.copy.lock`, (raw, unread) => (raw === undefined || (broken && unread === undefined && ownBroken(raw)) ? jsonText(first, 1) : undefined))
        if (put.isWritten) await tryCopy(session, undefined)
        continue
      }
      const st = parsed // copyStatus refuses a status that is not this session's, or not in the current format
      if (!st || (st.nextTry !== undefined && st.nextTry > iso(started))) continue
      await pageIfDue(session, st)
      let isDue = st.status === 'owed'
      // An Archive the state still owes a copy (kept through a release) is due too.
      if (!isDue) isDue = ((await readDisk($, session, iso(started)).catch(() => undefined))?.copyOwed ?? []).some(x => !receiptOnFile(st, x))
      if (!isDue) {
        const inForce = await archiveInForce($, session)
        if (inForce !== undefined) {
          // Still archived: followed.
          const g = st.good
          const peek =
            st.source && g
              ? await helper<{ ok: boolean; same?: boolean; copy?: boolean; full?: boolean }>(
                  $,
                  'peek',
                  { session, src: st.source, root: await configDir($), sig: g.sig, copySig: g.copySig, digest: g.digest, dest: g.dest, destRoot: `${where}/archives/${session}` },
                  5000,
                )
              : undefined
          const isOld = g !== undefined && iso(started - FULL_CHECK_EVERY) > g.checkedAt
          // Held by this session's own copy, or by a copy kept for another session: that one
          // is read again here too, and a copy that fails makes this session due.
          const borrowed = g?.holds.includes(inForce) === true ? undefined : st.elsewhere?.find(x => x.archive === inForce)
          const isHeld = g?.holds.includes(inForce) === true || (borrowed !== undefined && (await stillElsewhere($, borrowed, iso(started))) !== undefined)
          isDue = !isHeld || !peek || !peek.ok || peek.same !== true || peek.copy !== true || (peek.full !== true && isOld)
        }
      }
      if (!isDue) continue
      await tryCopy(session, st.source)
    } catch {
      // one status that cannot be read, or one copy that fails, must not stop the others
    }
  }
  if (last !== undefined) await $.fs.write(place, JSON.stringify({ v: 1, after: last, at: iso(started) }) + '\n').catch(() => undefined)
}
// Tenth pass T2: this session's conversation file in Claude Code's own projects folder, for a copy owed where no path is
// on file: the one plain file <session id>.jsonl in a folder of projects/. An answer only from a whole search: none, more
// than one, a match that is no plain file, more than 2,000 folders, or the round's deadline reached, is no answer.
async function conversationOf($: Engine, session: string, deadline: number): Promise<string | undefined> {
  try {
    // E1: the earlier of the round's deadline and two seconds from here.
    deadline = Math.min(deadline, (await $.clock.now()) + 2000)
    const root = `${await configDir($)}/projects`
    if (!okId(session) || (await $.clock.now()) > deadline || !(await $.fs.exists(root))) return undefined
    const dirs = (await $.fs.list(root)).filter(x => x.kind === 'dir' && !x.isLink)
    if (dirs.length > 2000) return undefined
    const hits: string[] = []
    for (const { name } of dirs) {
      if ((await $.clock.now()) > deadline) return undefined
      const p = `${root}/${name}/${session}.jsonl`
      if (!(await $.fs.exists(p))) continue
      const s = (await $.fs.stat(p)) as { kind?: string; isLink?: boolean }
      if (s.kind !== 'file' || s.isLink || hits.push(p) > 1) return undefined
    }
    return (await $.clock.now()) > deadline ? undefined : hits[0]
  } catch {
    return undefined
  }
}

const NO_REQUEST = (e: { turnId: string; index: number }) => ({ turnId: e.turnId, index: e.index, answer: '', toolUses: [], stopReason: null, usage: null })

// A short status by default: the state, since when, who chose it,
// the agent's note, the Archive copy and its folder, and the one next action. The technical
// part (the second gate's proof, the Python setting, the check of the named rows, the record
// folder, the session id) only with "/fm-status details". For the person alone: its text goes in
// no request to the model (isTextDisplayOnly), so its paths and ids stay on this computer. That
// holds because the command is not "immediate" (see registerCommands): typed during a turn, an
// immediate command's text went into the next request all the same (kit T23 on 2.1.336).
async function answerStatus($: Engine, raw: string): Promise<Said> {
  // The helper's rule, spaces and tabs only, on one line.
  const arg = /^[ \t]*$/.test(raw) ? '' : /^[ \t]*[Dd][Ee][Tt][Aa][Ii][Ll][Ss][ \t]*$/.test(raw) ? 'details' : raw
  const details = arg === 'details'
  // One grammar in both guards: /fm-status, or /fm-status details
  // (any case), with nothing else after it (fm.py's OWN_COMMAND is the same rule).
  if (arg !== '' && !details) return { text: `/${CMD_STATUS} takes nothing after it, or the one word "details".`, isTextDisplayOnly: true as const }
  try {
    const s = await load($)
    const where = await dir($)
    const unsaved = mem.has(s.session)
    await retryHelperRow($, s).catch(() => undefined)
    // The short view says the copy in one plain sentence; the long
    // account (sizes, call ids, borrowed copies, what is tried when) is in details.
    let copy = ''
    let copyLong = ''
    let others = 0
    let checked: GoodCopy | undefined
    const known = await copyStatus($, s.session).catch(() => undefined)
    let elsewhereNow = known?.elsewhere // what the check made here wrote, once it is made
    const owedOnFile = known !== undefined && (known.status === 'owed' || known.owed.length > 0)
    if (s.state === 'ARCHIVED' || s.hold?.move === 'archive' || copyOpen.has(s.session) || owedOnFile || (s.copyOwed ?? []).some(x => !receiptOnFile(known, x))) {
      // The person asked: compare the last checked copy with the conversation now, and copy if
      // it differs. What is owed is worked out from the Archive in force, not only from the file.
      // (a copy check that fails does not take the session's state out of the answer.)
      // While no Python passed in this start, the copy can be neither checked nor its
      // status written: what is on file is said as it is, with when it was last saved and checked.
      const fileKind = known ? copyKind(known, archiveId(s)) : 'none'
      const lastGood = !runPython && known?.good && (fileKind === 'saved' || fileKind === 'kept') ? known.good : undefined
      if (lastGood) {
        const notNow = fileKind === 'kept' ? ', and is not known to match the conversation now' : ''
        copy = `Archive copy: last saved and checked at ${plainTime(lastGood.checkedAt)}, in ${shownPlace(lastGood.dest)}${notNow}. ${NO_PY_CHECK}`
        copyLong = `Archive copy: last saved and checked at ${lastGood.checkedAt}, ${lastGood.bytes} bytes in ${lastGood.files} file(s), in ${shownPlace(lastGood.dest)}${notNow}. ${NO_PY_CHECK}`
        checked = lastGood
      } else if (!runPython && known) {
        copy = `${copyShort(known, archiveId(s))} ${NO_PY_CHECK}`
        copyLong = `${copyLine(known, archiveId(s))} ${NO_PY_CHECK}`
        checked = known.good
      } else if (!runPython) {
        // No usable Python and no copy status on file that could be read: one plain
        // sentence (the copy can be neither checked nor made now), never the helper's inner error.
        copy = copyLong = `Archive copy: no copy status is on file, or it could not be read, and the copy can be neither checked nor made until the plugin's Python is put right.`
      } else try {
        const st = await keepCopy($, s.session, 'at-status', 8000)
        const inForce = archiveId(s)
        elsewhereNow = st.elsewhere // (fourth pass F7: the refreshed list, also when it is now empty)
        copy = copyShort(st, inForce)
        copyLong = copyLine(st, inForce)
        checked = st.good
      } catch (err) {
        copy = copyLong = `Archive copy: could NOT be checked just now (${short(err)}); it is taken as owed and tried again.`
        copyOpen.add(s.session)
      }
    } else if (known) {
      // A session the person has reopened: what is on file is history, not a check made now.
      const g = known.good
      copy = g
        ? `Archive copy: last checked at ${plainTime(g.checkedAt)}, in ${shownPlace(g.dest)}; not followed since the session was reopened.`
        : 'Archive copy: none was saved before the session was reopened; not followed since.'
      copyLong = `${copyLine(known)} (Made for an Archive the person has since reopened; not followed since, and not checked now.)`
      checked = g
    }
    // The reading page of the checked copy: made again here if missing or failed.
    let pageSaid = ''
    // Also after a release: the copy of an Archive that has ended still gets its page.
    if (checked && (s.state === 'ARCHIVED' || s.hold?.move === 'archive' || checked.holds.length > 0)) {
      const shownArchive = archiveId(s)
      await makePage($, s.session, checked, 'status', shownArchive && checked.holds.includes(shownArchive) ? shownArchive : causeOf(checked, elsewhereNow))
      const page = await pageOf($, s.session, checked.dest) // (read once: fifth pass G6)
      pageSaid = pageLine(page, checked.dest, await $.clock.now())
      if (!runPython && !page) pageSaid = `Reading page: not made yet; it is made once the plugin's Python is put right.`
    }
    others = await otherCopies($, s.session, checked)
    if (others) copyLong += ` The checked copy is ${shownPlace(checked?.dest)}; ${others} other finished copy folder(s) of this session lie beside it, kept and not checked now.`
    const source = transcripts.get(s.session)
    // Writing this very event shows whether the record can be written right now.
    const canRecord = await record($, 'status-shown', s.session, { state: s.state, details })
    let version = 'not given'
    let base = ''
    try {
      const v = await $.session.version()
      version = String(v.version)
      base = String(v.base ?? v.version) // Compared as at the start, by its base
    } catch {
      // said as "not given"
    }
    const named = await namedKept($, s.session).catch(err => ({ unsure: short(err) }))
    // The line under the prompt follows the check just made.
    showHold($, s)
    const lineHold = s.hold?.foundAs === 'line'
    const who = byHelper(s.hold) ? 'a helper agent' : 'the agent'
    const lines: string[] = []
    if (s.unready) lines.push(s.unready) // said once, as it is
    else if (s.state === 'ACTIVE') lines.push('Five Moves: this session is ACTIVE. The agent can Pause or Archive it at any time.')
    else if (s.state === 'FAULT') lines.push(`Five Moves: this session needs attention: its state is missing, damaged or uncertain (${s.fault ?? 'unknown'}). It takes no prompts or tool calls.`)
    else if (!s.hold) lines.push(`Five Moves: this session is ${s.state}; its saved state does not say who made the hold, or when.`) // (fifth pass G4)
    else if (lineHold) lines.push(`Five Moves: this session is ${s.state}. A hold line was found in this conversation (at ${details ? s.hold?.at : plainTime(s.hold?.at)}); the line alone does not show who wrote it.`)
    else lines.push(`Five Moves: this session is ${s.state}${s.hold ? (s.hold.inheritedFrom ? (s.hold.movedAt ? `, since ${details ? s.hold.movedAt : plainTime(s.hold.movedAt)} (read back from the plugin's row in the conversation at ${details ? s.hold.at : plainTime(s.hold.at)})` : `, found in the conversation at ${details ? s.hold.at : plainTime(s.hold.at)} (the time of the move itself is not on file)`) : `, since ${details ? s.hold.at : plainTime(s.hold.at)}`) : ''}, by ${who}.`)
    if (s.hold?.note) lines.push(`The agent's note: "${shown(s.hold.note)}"`)
    if (s.state !== 'ACTIVE' && elsewhereNote(s)) lines.push(elsewhereNote(s).trim())
    if (copy) lines.push(details ? copyLong : copy)
    if (pageSaid) lines.push(pageSaid)
    lines.push(...(await savedList($, details)))
    const trouble = [
      unsaved ? 'This state could NOT be saved to disk; it is in force in this running program.' : '',
      s.hold?.rowMissing ? "This helper's move is NOT written into the main conversation: a copy (fork) of this session is held only while the plugin's side file for it exists, if that could be written. The plugin keeps trying to write the move into the conversation." : s.hold?.lineMissing ? "The helper's readable line is still waiting. The plugin will try the line again." : '',
      s.hold?.isUnrecorded ? 'The record of this move could NOT be written when it was made.' : '',
      canRecord ? '' : 'The record can NOT be written right now.',
      misses.count ? `Record: ${misses.count} event(s) could NOT be written in this run (last: ${misses.last}).` : '',
      ownNotClosed ? `The plugin's own folder could NOT be closed to other users of this computer (${ownNotClosed}): its files may be readable by them.` : '',
      s.unready ? '' : hasPause && hasArchive ? (leftOut && leftOut.length ? `Left out by this Claude Code's tool settings: ${leftOut.join(', ')}.` : '') : 'Pause and Archive could NOT be offered to the agent in this launch.',
      typeof named !== 'string' ? `The plugin could NOT make sure that this Claude Code keeps its named rows (${named.unsure}): it refuses work while that lasts.` : '',
    ].filter(Boolean)
    lines.push(...trouble)
    // The one next action. /fm-release is named only where it works. The
    // check is the one just made (a saved FAULT's old text does not decide it once it passes).
    // By the same decision as the refusals and the release (wayOut), with the
    // check just made: /fm-release is not named where it would refuse.
    if (s.state !== 'ACTIVE' && !s.unready) {
      if (noProof()) lines.push(wayOut(s))
      else if (!canRelease()) lines.push(here(NO_COMMANDS))
      else if (typeof named !== 'string') lines.push(here(CHECK_HOW))
      else lines.push(here(`${s.state === 'ARCHIVED' ? GO_ON_ARCHIVED : GO_ON} To leave instead: /exit.`))
    } else if (s.state === 'ACTIVE' && !s.unready && typeof named !== 'string') lines.push(here(CHECK_HOW)) // the check failed after a good load: the way out is said here too
    if (details) {
      const skillStep = !numbers(base)
        ? " This version's number cannot be read, so the plugin cannot say whether it has the step where a skill's own shell command runs."
        : atLeast(base, SKILL_SHELL_FROM)
          ? ''
          : " This version is older than 2.1.332: it has no step where a skill's own shell command runs, so the plugin's gate there is left out."
      const rowsLine =
        named === 'yes'
          ? "the plugin's named rows are kept (its check row came back in this conversation)"
          : named === 'no'
            ? 'no named rows on this version: holds and releases are kept in the conversation as lines only, and on some versions such a line is stored only when the next request to the model carries it'
            : `NOT sure that the plugin's named rows are kept (${named.unsure}): the plugin refuses work while that lasts`
      lines.push(
        `Details. Five Moves ${await pluginVersion($).then(v => (v === 'not known' ? '(its version could not be read)' : v))}, build ${await buildId($)}. Claude Code ${version}${TESTED.includes(base) ? ` (a version the plugin was tested on)` : ` (the plugin was tested on ${TESTED_WORDS} only; on this version the check of its named rows ${typeof named === 'string' ? 'passed' : 'failed'}, and the rest is untested)`}.${skillStep}`,
        `Named rows: ${rowsLine}.`,
        ...(lineHold ? [`The hold line: this session is held ${BY_LINE}.`] : []),
        `Second gate's proof of this launch: ${
          typeof launch === 'object'
            ? `launch token and process (id ${launch.pid}${launch.exe ? `, ${launch.exe}` : ''})`
            : launch === 'none'
              ? 'the launch token only (this system gives no way to name a process)'
              : launch === 'indirect'
                ? 'none: the Python in the settings is a starter or a wrapper, so the second gate refuses everything'
                : !runPython && pyCheck.error
                  ? // v1.24 seventh pass (J6): a check that could not finish, said for what is missing
                    `none: ${pyUnfinished()}, so this launch has no usable Python for its second gate, and the second gate refuses everything`
                : !runPython && pyCheck.changed !== undefined
                  ? // v1.24 sixth pass (H5): the setting changed while the plugin looked
                    `none: the Python setting was changed while the plugin looked for one (${pyCheck.changed.how === 'empty' ? 'it is now empty' : pyCheck.changed.how === 'not shown' ? 'Claude Code no longer shows it' : `it now names ${pyCheck.changed.now ?? ''}`}); another Python was found and passed the plugin's check, but this launch has no usable setting for its second gate, so the second gate refuses everything`
                : !runPython && pyCheck.found
                  ? // v1.24 fifth pass (G5): from the facts of the check, not from a message
                    `none: ${pyCheck.set ? 'the Python in the settings does not pass the plugin\'s check; another' : 'no Python is set; one'} was found and passed it, but this launch has no usable setting for its second gate (${pyNotUsed()}), so the second gate refuses everything`
                : !runPython
                  ? 'none: no Python passed the plugin\'s check in this start, so this launch has no helper program for its second gate, and the second gate refuses everything'
                  : 'none: the helper program could not be started, so the second gate refuses everything'
        }. Python setting${!runPython && pyCheck.changed !== undefined ? ' when the check began' : ''}: ${python || 'not set'}${pythonFrom === 'found' ? ` (found and saved by the plugin itself${pythonFoundAt ? `, ${pythonFoundAt}` : ''})` : pythonFrom === 'given' ? ` (there before the plugin's first start, as the install line gives it, and taken as the plugin's own${pythonFoundAt ? `, ${pythonFoundAt}` : ''}; another is looked for if it stops passing)` : pythonFrom === 'set' ? ' (set by the person, or by an earlier version)' : ''}${realPython && realPython !== python ? `; the program that runs is ${realPython}` : ''}.${
          // What the last search tried and why each failed, and a note
          // that could not be written.
          pythonTried.length || pythonFoundFirst
            ? `${pythonTried.length ? ` What the last search for Python tried: ${pythonTried.join('; ')}.` : ''}${pythonFoundFirst ? ` The search for another Python found ${pythonFoundFirst} first, in the plugin's order (on Windows the py launcher's newest Python 3 comes first).` : ''}`
            : pythonFrom === 'found'
              ? ' The search that found it is in the record (its "python-found" entry), written by the start that saved it.'
              : ''
        }${pendingNote?.retire ? ` The plugin could not retire its Python note (${pendingNote.why}). It will try again at the next start.` : pythonNoteFailed ? ` The plugin's note that this value is its own could NOT be written (${pythonNoteFailed}), so from the next start the value may count as one you set.` : ''}`,
        `The offer of the five moves to the agent: ${offerShown ? 'on' : 'off (the plugin option "offer")'}.`,
        ...(s.born ? [`This session began as a copy of another (found on ${s.born.at}); ${s.born.releases.length} release(s) made before it was copied came with it.`] : []),
        `Record folder: ${shownPlace(`${where}/record/`)}.${source ? ` Conversation file: ${shownPlace(source)}.` : ''} Session id: ${s.session}.`,
      )
    } else lines.push(`(/${CMD_STATUS} details shows the technical part.)`) // Anything else after /fm-status is answered above
    if (details) lines.push(`The state's name in the plugin's files and record: ${s.state}.`)
    // What the short screens leave out, word for word, kept here.
    if (details && (s.state === 'PAUSED' || s.state === 'ARCHIVED'))
      lines.push(
        // The release step only where the release works (as the one next action above says).
        releaseHelps(s) && typeof named === 'string' && !s.unready
          ? here(`While this session is held: ${STILL_RUNNING} A message sent meanwhile is not sent to the agent and is not queued; if it is back in the message box, copy it first if you want to keep it, then clear the box (for example with Ctrl+U) and type /${CMD_RELEASE} by itself. Send your message again after the release if you still want it.`)
          : `While this session is held: ${STILL_RUNNING} A message sent meanwhile is not sent to the agent and is not queued.`,
      )
    return { text: unnamed(lines.join('\n')), isTextDisplayOnly: true as const }
  } catch (err) {
    return { text: `could not read the state (${short(err)}). The guards refuse while that lasts.`, isTextDisplayOnly: true as const }
  }
}

// /fm-help (v1.24, W6). The main part alone answers it, with no call to the helper, in every state and with no
// usable Python: it reads nothing of the session, writes nothing, and records nothing. For the person only, as
// /fm-status (not "immediate"; isTextDisplayOnly).
async function answerHelp($: Engine, raw: string): Promise<Said> {
  if (!/^[ \t]*$/.test(raw)) return { text: `/${CMD_HELP} takes nothing after it.`, isTextDisplayOnly: true as const }
  const version = await pluginVersion($).catch(() => 'not known')
  return { text: helpText(version === 'not known' ? '' : version), isTextDisplayOnly: true as const }
}

// /fm-report. The main part alone makes it, with no call to the helper, in any state
// and with no usable Python. For the person only, as /fm-status (not "immediate"; isTextDisplayOnly).
async function answerReport($: Engine, raw: string): Promise<Said> {
  if (!/^[ \t]*$/.test(raw)) return { text: `/${CMD_REPORT} takes nothing after it.`, isTextDisplayOnly: true as const }
  try {
    const s = await load($)
    const where = await dir($)
    const now = iso(await $.clock.now())
    let version = 'not given'
    let base = ''
    try {
      const v = await $.session.version()
      // Only a release number goes into the report: a build's own words after it (a private build's name) do not.
      version = /^\d+\.\d+\.\d+/.exec(String(v.version))?.[0] ?? 'not a release number'
      // The tested verdict is worked out on the whole base, as /fm-status does, before anything is shortened:
      // a build with words after its number is not a tested one, here as there.
      const whole = String(v.base ?? v.version)
      base = TESTED.includes(whole) ? whole : 'not a tested version'
    } catch {
      // said as "not given"
    }
    let known: CopyStatus | undefined
    let unreadableCopy = false
    try {
      known = await copyStatus($, s.session)
    } catch {
      unreadableCopy = true
    }
    const isArchive = s.state === 'ARCHIVED' || s.hold?.move === 'archive'
    const kind: CopyKind = unreadableCopy ? 'unreadable' : known ? copyKind(known, isArchive ? archiveId(s) : undefined) : 'none'
    const owedIds = new Set([...(known?.owed ?? []).map(o => o.archive), ...(s.copyOwed ?? []).filter(x => !receiptOnFile(known, x))])
    const win = await onWindows($).catch(() => isWin === true)
    const named = keptBy.get(s.session) ?? (checkFailed.has(s.session) ? 'unsure' : undefined)
    const setup = noProof()
    const lineHold = s.hold?.foundAs === 'line'
    const hereRaw = await $.session.cwd().catch(() => undefined)
    const homes = [(await $.env.get('HOME').catch(() => undefined)) ?? '', (await $.env.get('USERPROFILE').catch(() => undefined)) ?? ''].filter(Boolean)
    const users = [
      (await $.env.get('USER').catch(() => undefined)) ?? '',
      (await $.env.get('USERNAME').catch(() => undefined)) ?? '',
      (await $.env.get('LOGNAME').catch(() => undefined)) ?? '',
      ...homes.map(h => h.replace(/[\\/]+$/, '').split(/[\\/]/).pop() ?? ''),
    ]
    const facts: ReportFacts = {
      madeAt: now,
      plugin: await pluginVersion($).catch(() => 'not known'),
      build: await buildId($).catch(() => 'not known'),
      claude: version,
      claudeBase: base,
      system: win ? 'Windows' : launch === 'none' ? 'macOS (no process can be named there)' : typeof launch === 'object' ? 'Linux' : (await onMac($)) ? 'macOS' : 'Linux',
      loadedFrom: pluginId($.plugin.root) ? 'a marketplace install' : (await fromFolderMarketplace($)) ? 'a folder that a marketplace on this computer names' : 'a folder (--plugin-dir)',
      state: s.unready ? 'not ready for work' : s.state === 'FAULT' ? 'needs attention (FAULT)' : s.state,
      heldSince: s.state === 'PAUSED' || s.state === 'ARCHIVED' ? s.hold?.movedAt ?? s.hold?.at : undefined,
      heldFound: lineHold || (Boolean(s.hold?.inheritedFrom) && !s.hold?.movedAt), // The time is when the hold was found, not made
      by: s.state === 'PAUSED' || s.state === 'ARCHIVED' ? (!s.hold ? 'no one named in the saved state' : lineHold ? 'a hold line in the conversation' : byHelper(s.hold) ? 'a helper agent' : 'the agent') : undefined,
      holdSaved: !mem.has(s.session),
      hasNote: Boolean(s.hold?.note),
      faultKind: s.state === 'FAULT' && !s.unready ? reportFaultKind(s.fault) : undefined,
      setupKind: setupKind(setup),
      python: runPython
        ? `${pythonFrom === 'found' ? 'found and saved by the plugin itself' : pythonFrom === 'given' ? "given before the plugin's first start and taken as its own" : 'set by the person (or by an earlier version)'}, Python ${pyVersions.get(runPython) ?? '(version not asked in this launch)'}`
        : pyCheck.error
          ? // v1.24 seventh pass (J6)
            `${python ? 'set' : 'not set'}: ${pyUnfinished()}`
        : pyCheck.changed !== undefined
          ? // v1.24 sixth pass (H5)
            'changed while the plugin looked for one: another was found and passed the plugin\'s check, but this launch has no usable setting for it'
        : pyCheck.found
          ? // v1.24 fifth pass (G5): from the facts of the check; the report names no path and no error text
            `${pyCheck.set ? 'set, and it does not pass the plugin\'s check: another' : 'not set: one'} was found and passed it, but this launch has no usable setting for it (${pyNotUsed(false)})`
          : python
          ? 'set, and none passed the plugin\'s check in this start'
          : 'not set, and none passed the plugin\'s check in this start',
      proof:
        typeof launch === 'object'
          ? 'launch token and process'
          : launch === 'none'
            ? 'the launch token only'
            : launch === 'indirect'
              ? 'none: the set Python is a starter or a wrapper'
              : !runPython && pyCheck.error
                ? 'none: the check of Python could not finish in this start'
              : !runPython && pyCheck.found
                ? 'none: a Python passed the plugin\'s check, but this launch has no usable setting for it'
              : !runPython
                ? 'none: no Python passed in this start'
                : 'none: the helper could not be started',
      namedRows: named === 'yes' ? "kept (the plugin's check row came back)" : named === 'no' ? 'none on this version' : named === 'unsure' ? 'NOT sure: the check failed' : 'not checked yet in this launch',
      offer: offerShown,
      commands: [hasRelease ? `/${CMD_RELEASE}` : '', hasStatus ? `/${CMD_STATUS}` : '', hasReport ? `/${CMD_REPORT}` : '', hasOpen ? `/${CMD_OPEN}` : '', hasHelp ? `/${CMD_HELP}` : ''].filter(Boolean).join(', ') || 'none',
      terminal: surface === 'terminal' ? 'a terminal' : surface === 'none' ? 'no terminal (a claude -p run, the SDK, or the Claude desktop app)' : 'not said by Claude Code',
      answeredAs: routes.has('command') && routes.has('text') ? 'as commands, and as typed text' : routes.has('text') ? 'as typed text (Claude Code did not run them as commands)' : routes.has('command') ? 'as commands' : 'none yet',
      moves: hasPause && hasArchive ? (leftOut && leftOut.length ? `made; left out by this Claude Code's tool settings: ${leftOut.map(x => (/archive/i.test(x) ? 'Archive' : /pause/i.test(x) ? 'Pause' : 'a move')).join(', ')}` : 'made') : 'NOT both made',
      copy: COPY_WORDS[kind],
      copyFiles: known?.good?.files,
      copyBytes: known?.good?.bytes,
      copyOwed: owedIds.size,
      trouble: [
        s.hold?.rowMissing ? "a helper's move is not yet written into the main conversation" : s.hold?.lineMissing ? "a helper's readable line is still waiting" : '',
        s.hold?.isUnrecorded ? 'the record of the move could not be written when it was made' : '',
        ownNotClosed ? "the plugin's own folder could not be closed to other users" : '',
        lineHold ? 'held by a hold line, with no move of the agent on file' : '',
      ].filter(Boolean),
      recordMisses: misses.count,
      events: eventsCount.get(s.session) ?? 0,
      lastEvents: (eventsSeen.get(s.session) ?? []).slice(-5),
      bornAsCopy: Boolean(s.born),
    }
    const h = s.hold
    const privates = [
      s.session, h?.toolUseId ?? '', h?.agentId ?? '', h?.note ?? '', h?.inheritedFrom ?? '', h?.releasedIn ?? '', s.lastRelease?.id ?? '',
      ...(s.ended ?? []).flatMap(x => [x.hold, x.by]), ...(s.born?.releases ?? []), ...(s.copyOwed ?? []),
      where, $.plugin.root, transcripts.get(s.session) ?? '', python, runPython, realPython, otherPython, token ?? '', prevToken ?? '',
      ...(typeof launch === 'object' ? [String(launch.pid), launch.exe ?? ''] : []),
      hereRaw ?? '', ...homes, ...users,
      known?.good?.dest ?? '', known?.source ?? '', ...(known?.owed ?? []).map(o => o.archive),
      ...(known?.elsewhere ?? []).flatMap(x => [x.archive, x.session, x.dest]), ...(known?.dropped ?? []).flatMap(x => [x.archive, x.session, x.dest]),
    ]
    const block = reportBlock(facts, privates)
    // The same block, saved in the plugin's own folder; its path is said on the screen, not in the block.
    const file = `${where}/reports/report-${now.replace(/[:.]/g, '-')}.txt`
    let saved = ''
    try {
      await $.fs.write(file, block.text + '\n')
      saved = `Saved as ${shownPlace(file)}.`
    } catch (err) {
      saved = `It could NOT be saved as a file (${short(err)}); copy it from the screen.`
    }
    await record($, 'report-shown', s.session, { state: s.state, withheld: block.withheld })
    return {
      text: `Copy the block below, from its first line to its last, and paste it into a new issue at ${ISSUES}. It says what usually settles a report, and leaves out the conversation, paths and ids. Read it before you post it, and leave out the file path under it.\n\n${block.text}\n\n${saved}`,
      isTextDisplayOnly: true as const,
    }
  } catch (err) {
    return { text: `the report could not be made (${short(err)}).`, isTextDisplayOnly: true as const }
  }
}

// /fm-open: the person's word to open the list of saved conversations in the browser, and nothing else. Typed
// by itself in the terminal's message box only (the same rule as /fm-release); in any state, changing none.
// The helper makes the list again, checks it is the plugin's own plain file, and starts the opener apart from
// itself with the list as one argument (no shell), so that the browser outlives the command.
async function answerOpen($: Engine, raw: string, origin: string): Promise<Said> {
  const s = await load($)
  const where = await dir($)
  // (origin: who sent it, as Claude Code stamped it; the same for both routes)
  const said = (text: string) => ({ text, isTextDisplayOnly: true as const })
  const theList = listPlace(where)
  if (origin !== 'composer') {
    await record($, 'open-refused', s.session, { state: s.state, origin })
    return said(`/${CMD_OPEN} works only typed by itself in the Claude Code message box; this one arrived as "${origin}". Nothing was opened. ${theList}`)
  }
  if (!/^[ \t]*$/.test(raw)) {
    await record($, 'open-refused', s.session, { state: s.state, origin, args: true })
    return said(`/${CMD_OPEN} takes nothing after it. Nothing was opened.`)
  }
  if (!runPython) return said(`Nothing was opened: the list can be made only once the plugin's Python is put right${canStatus() ? `; /${CMD_STATUS} shows the step` : ''}. ${theList}`)
  // A reading page this window is still making (right after an Archive) is waited for, a short while, so that
  // the page can hold that conversation's view and not only its place.
  if (pageMaking.size) await Promise.race([Promise.allSettled([...pageMaking.values()]), $.clock.sleep(PAGE_WAIT_MS)]).catch(() => undefined)
  // The helper is started from the plugin's own folder, never the session's, with the plugin's folder by its full path.
  const cd = await configDir($)
  const root = (await landsAt($, cd)).real ?? cd
  // The file named on screen is the one the helper made (its full path), or, without an answer, the one in the
  // plugin's folder by its real full path.
  let file = `${shownPlace(isAbsolute(root, isWin === true) ? `${root}/five-moves` : where)}${isWin === true ? '\\' : '/'}${LIST_FILE}`
  let r: { ok?: boolean; state?: string; count?: number; included?: number; unread?: number; opener?: string; why?: string; path?: string }
  try {
    r = await helper($, 'open', { root }, OPEN_MS, runPython, $.plugin.root)
  } catch (err) {
    // The helper may have handed the page over before it stopped, so nothing is said about a window.
    await record($, 'open-failed', s.session, { state: s.state, why: short(err) })
    return said(`The plugin's helper gave no answer (${short(err)}), so it is not known whether the list opened. If no window came up, open the file ${file} in your browser.`)
  }
  if (isStr(r.path) && isAbsolute(r.path, isWin === true)) file = shownPlace(r.path)
  await record($, r.state === 'opening' ? 'list-opened' : 'list-not-opened', s.session, { state: s.state, result: r.state ?? 'unknown', count: r.count ?? 0, opener: r.opener ?? '', why: r.why ?? '' })
  const n = r.count === 1 ? 'one' : String(r.count ?? 0)
  // Fifth pass G7: where some conversations are in the page by their place only (a limit, or a page changed), how many
  // can be read in it is said too.
  const inPage = typeof r.included === 'number' && Number.isInteger(r.included) && r.included >= 0 && r.included < (r.count ?? 0) ? `; ${r.included === 0 ? 'none' : r.included} of them can be read in the page itself` : ''
  const u = countOf(r.unread)
  const left = u ? ` ${u === 1 ? 'One more conversation' : `${u} more conversations`} could NOT be read (the plugin could not list ${u === 1 ? 'its folder' : 'their folders'}), so ${u === 1 ? 'it is' : 'they are'} not in the list.` : ''
  if (r.state === 'opening') return said(`Asked your computer to open the list of conversation snapshots (${n} on this computer${inPage}).${left} If no window comes up, open the file ${file} in your browser.`)
  if (r.state === 'nothing' && u) return said(`Nothing was opened: ${unreadSaved(u)}, and no other saved conversation was found. ${theList}`)
  if (r.state === 'nothing') return said(`No conversation is saved yet, so nothing was opened. Saved ones will be listed in the file ${file}.`)
  if (r.state === 'none') return said(`Nothing was opened: this computer has no program to open a page in a browser (${r.why ?? 'none found'}). Open the file ${file} in a browser.`)
  const why = r.why ?? 'unknown'
  if (why.startsWith('list: ')) return said(`Nothing was opened: the list could NOT be made (${why.slice(6)}). ${theList}`)
  return said(`Nothing was opened: ${r.opener === 'windows' ? "Windows' own way of opening a file" : r.opener || 'the program that opens pages'} ${why}. Open the file ${file} in your browser.`)
}

async function answerRelease($: Engine, raw: string, origin: string): Promise<Said> {
  const s = await load($)
  // Who sent it, as Claude Code stamped it. Only 'composer' (Enter in the terminal message
  // box) counts. A program ('sdk'), a plugin, a schedule, a notification, another session,
  // the phone bridge, and a message with no stamp at all are refused.
  // (origin: who sent it, as Claude Code stamped it; the same for both routes)
  if (origin !== 'composer') {
    await record($, 'release-refused', s.session, { state: s.state, origin })
    return { text: `release refused. It is accepted only as /${CMD_RELEASE} typed by itself in the Claude Code message box; this one arrived as "${origin}". Nothing changed; this session ${isState(s.state)}.`, isTextDisplayOnly: true as const }
  }
  // The release takes nothing after its name. "/fm-release yes" or a line that
  // only begins like the command is not it. (The second gate already passes only the bare
  // command on.)
  const extraRaw = raw
  const extra = /^[ \t]*$/.test(extraRaw) ? '' : extraRaw // Spaces and tabs only
  if (extra) {
    await record($, 'release-refused', s.session, { state: s.state, origin, why: 'text after the command', length: extra.length })
    return { text: `release refused. /${CMD_RELEASE} takes nothing after it, and this one had more text. Nothing changed; this session ${isState(s.state)}. Type /${CMD_RELEASE} by itself.`, isTextDisplayOnly: true as const }
  }
  if (s.unready) return { text: unnamed(s.unready), isTextDisplayOnly: true as const }
  const setup = noProof()
  // Every held or faulted session with Python trouble is refused here, by
  // the same decision as the refusals and /fm-status (a saved FAULT reached the release's write).
  if (setup && s.state !== 'ACTIVE') {
    await record($, 'release-refused', s.session, { state: s.state, origin, why: 'no usable Python in this launch' })
    return { text: unnamed(releaseRefused(s, setup)), isTextDisplayOnly: true as const }
  }
  if (s.state === 'ACTIVE') {
    await record($, 'release-not-needed', s.session, { state: s.state, origin })
    return { text: 'nothing to release. This session is ACTIVE.', isTextDisplayOnly: true as const }
  }
  // On a Claude Code that fails the plugin's check of its named
  // rows a release cannot bring work back (the next look fails the same check and refuses
  // again), and it would be made without knowing what the conversation holds. So it changes
  // nothing, and says what is the way out. v1.17 wrote ACTIVE and said "ACTIVE again". The
  // check is made again here, so a failure that has passed does not stand in the way.
  const check = await namedKept($, s.session).catch(err => ({ unsure: short(err) }))
  showHold($, s) // The line under the prompt follows the check just made
  if (typeof check !== 'string') {
    await record($, 'release-refused', s.session, { state: s.state, origin, why: 'this Claude Code fails the check of the named rows', check: check.unsure })
    return { text: `nothing was released; this session ${isStillState(s.state)}. The plugin ${CHECK_FAILS} on this Claude Code (${check.unsure}), so it cannot tell whether a hold stands. ${here(CHECK_HOW)}`, isTextDisplayOnly: true as const }
  }
  const now = await $.clock.now()
  const id = `${now.toString(36)}${rand()}`
  // What this release ends: the hold in the state, and whatever the conversation shows open
  // (for a damaged state, that is all there is to go by).
  // A hold this program could not save stands over whatever was on disk beneath it when the
  // person was answered: an older, weaker state. The release ends that too.
  const below = mem.get(s.session) === s ? under.get(s.session) : undefined
  const lin = await lineage($, s.session, s.born ?? below?.born).catch(() => undefined)
  const covers = [...new Set([heldAs(s), heldAs(below), ...(lin?.open.map(h => h.toolUseId) ?? []), ...(lin?.unclear ?? [])].filter((x): x is string => typeof x === 'string' && x !== ''))]
  const released: Released = { id, at: iso(now), covers }
  const path = `${await dir($)}/releases/${id}.json`
  const body = { v: V, ...released, session: s.session, origin, from: s.state, hold: s.hold, fault: s.fault }
  // A release that did not take effect must not lie in wait: its file is rewritten to cover
  // nothing, and says what it had been for. (The file is this command's own, written a moment ago.)
  // A withdrawal that fails is no longer passed over. The file then still lists
  // what this try would have covered. By itself it ends nothing (a release counts only when
  // the state or a row in the conversation names it), and that is said and recorded.
  const withdraw = async (why: string): Promise<string> => {
    try {
      await $.fs.write(path, JSON.stringify({ ...body, covers: [], withdrawn: why, wouldHaveCovered: covers }, null, 1) + '\n')
      return ''
    } catch (err) {
      await record($, 'release-file-not-withdrawn', s.session, { id, path, why: short(err) })
      return ` (The release file this try wrote could NOT be withdrawn: ${shownPlace(path)}. By itself it ends nothing: nothing names it. It can be deleted.)`
    }
  }
  // Only a file that was written is withdrawn. v1.17 "withdrew" one that
  // could not be written at all, recorded that as a failed withdrawal, and told the person a
  // file that never existed could be deleted (seen in its own R5 result).
  const failed = async (why: string, hasFile: boolean) => {
    const left = hasFile ? await withdraw(`not saved: ${why}`) : ''
    await record($, 'release-failed', s.session, { id, from: s.state, origin, why })
    const place = shownPlace(await dir($))
    return { text: told`the release could not be saved to disk (${why}), so the session's state did not change. This session ${isStillState(s.state)}. Check that ${place} can be written, then type /${own(CMD_RELEASE)} again. To leave instead: /exit.${left}`, isTextDisplayOnly: true as const }
  }
  // The release file is written before the state changes, so a copied session can check it.
  try {
    await $.fs.write(path, JSON.stringify(body, null, 1) + '\n')
  } catch (err) {
    return failed(short(err), false)
  }
  // Under the lock: release only what this command read when it began. If the state on disk
  // is by then another hold or another fault (a helper paused or archived while the person
  // typed, a Pause landed while a fault was being cleared, a second fault with the same
  // wording), nothing changes and the person is told. What "read when it began" is: the state
  // this command loaded, and, under a hold that is in force only in this program, the very
  // state that stood on disk beneath it then. A saved state is that one by its sequence
  // number and time. A file that is no state (damaged, unreadable) has neither: every reading
  // of it makes them anew, so it is the same one when it still holds the very text this
  // command read, or the very bytes when it is too large to be read here (see sameHold). A
  // file that not even the helper can read cannot be compared at all: it is released, and the
  // answer says that it could not be compared. Another damaged file in its place stops the release like any
  // other change, so nothing of such a file (its lists of ended holds, of what it was copied
  // with) reaches the state the release writes. The helper replaces the file only if, under
  // its lock, it still holds what was read for this decision (see update).
  // The plugin has no record of what was on the person's screen before they pressed Enter.
  let isOther = false
  let isBlind = false
  let isUnasked = false
  // v1.24 fifth pass (G3): another release, saved first, already ended the very hold this command read (two
  // releases at once). The hold is named; a hold this program could not save, over an older ACTIVE file, is not.
  let isDone: string | undefined // the id of the release that ended it (a valid file of its own: J2)
  // The Archive copies still owed are kept in the state this release writes, unless
  // the copy status on disk shows them made (in this session's checked copy, or one kept for
  // another). What is only in this program's memory (a status that could not be written) is not
  // taken as made.
  const onDisk = await copyStatus($, s.session).catch(() => 'unreadable' as const)
  const madeIds = typeof onDisk === 'object' ? [...(onDisk.good?.holds ?? []), ...(onDisk.elsewhere ?? []).map(x => x.archive)] : []
  const memo = copyKnown.get(s.session)
  const owedIds = (cur: SessionState | undefined) =>
    [...new Set([...(cur?.copyOwed ?? []), ...(s.copyOwed ?? []), ...(typeof memo === 'object' ? memo.owed.map(o => o.archive) : []), ...(typeof onDisk === 'object' ? onDisk.owed.map(o => o.archive) : []), ...(s.state === 'ARCHIVED' && s.hold?.move === 'archive' && s.hold.toolUseId ? [s.hold.toolUseId] : [])])].filter(
      x => okId(x) && !madeIds.includes(x),
    )
  // v1.24 seventh pass (J2): every release the state names for this hold is looked at, not the first; only ids checked
  // and found without a usable file of their own are set aside, and a state that names new ones is checked again
  // before anything is written (as raise does). J1: what the write tried to replace is kept for the read-back.
  const mine = heldAs(s)
  const setAside = new Set<string>()
  let named: string[] = []
  let tried: SessionState | undefined
  let isWriting = false
  const decideRelease = (cur: SessionState | undefined): SessionState | undefined => {
    named = []
    isWriting = false
    isBlind = isNotCompared(cur)
    isUnasked = isNotAsked(cur) || isNotAsked(s) || isNotAsked(below)
    const isBelow =
      cur !== undefined &&
      below !== undefined &&
      RANK[cur.state] <= RANK[s.state] &&
      (below.seq > 0 ? cur.seq === below.seq && cur.updated === below.updated : cur.seq === 0 && sameHold(cur, below))
    isOther = cur !== undefined && cur.state !== 'ACTIVE' && !sameHold(cur, s) && !isBelow
    if (isOther) return undefined
    if (cur?.state === 'ACTIVE' && mine) {
      named = namedFor(cur, mine).filter(by => by !== id && !setAside.has(by))
      if (named.length) return undefined
    }
    tried = cur
    isWriting = true
    // Every hold this release ends is listed in the state from now on, with this release.
    // At most ENDED_KEPT entries, the newest (up to v1.20 the list was never cut). The list grew without end, and a state
    // file over 4 MiB is one the module cannot read (it is then a FAULT). This limits that one way
    // the file grows; it is no promise about its size (the note, born.releases and
    // lastRelease.covers are not limited here). An entry dropped
    // here can only ever hold more, never less: a hold whose release is no longer listed, and
    // whose release row is no longer in the conversation either, stands again until it is
    // released again.
    const ended = [...(cur?.ended ?? []), ...covers.map(hold => ({ hold, by: id }))].slice(-ENDED_KEPT)
    const copyOwed = owedIds(cur)
    const previouslyInherited = new Set([...(cur?.inheritedCopyOwed ?? cur?.copyOwed ?? []), ...(s.inheritedCopyOwed ?? s.copyOwed ?? [])])
    for (const source of [onDisk, memo]) {
      if (typeof source !== 'object') continue
      for (const o of source.owed) if (o.why.startsWith(NOT_MADE_HERE)) previouslyInherited.add(o.archive)
      for (const lost of source.dropped ?? []) previouslyInherited.add(lost.archive)
    }
    const inheritedCopyOwed = copyOwed.filter(id => s.hold?.toolUseId === id ? s.hold.inheritedFrom !== undefined : previouslyInherited.has(id))
    return { v: V, session: s.session, state: 'ACTIVE', seq: 0, updated: iso(now), lastRelease: released, ended, copyOwed, inheritedCopyOwed }
  }
  // The first of these ids with its own valid file for this session that covers this hold; the others are set aside.
  const validFor = async (ids: string[]): Promise<string | undefined> => {
    for (const by of ids) {
      const rel = await releaseOnFile($, by)
      if (mine && rel && rel.session === s.session && rel.covers.includes(mine)) return by
      setAside.add(by)
    }
    return undefined
  }
  let made: Change = { isSaved: false, isChanged: false, state: s, why: 'not tried' }
  for (let attempt = 0; attempt < 6; attempt += 1) {
    made = await change($, s.session, decideRelease)
    if (isOther || !named.length || !made.isSaved) break
    isDone = await validFor(named)
    if (isDone) break
  }
  if (made.isSaved && !made.isChanged && !isOther && !isDone) {
    // L3 (ninth pass): at the retry limit nothing was written; the answer says only that this attempt made no release.
    const why = 'the state kept naming other releases of this hold that could not be checked'
    const left = await withdraw(why)
    await record($, 'release-failed', s.session, { id, from: s.state, origin, why })
    return { text: `this attempt made no release: ${why}. ${canStatus() ? `Type /${CMD_STATUS} to see the state, and /${CMD_RELEASE}` : `Type /${CMD_RELEASE}`} again if you still mean it.${left}`, isTextDisplayOnly: true as const }
  }
  if (isOther) {
    showHold($, made.state) // L3: the line under the prompt follows the hold that changed
    const left = await withdraw('the hold changed while the release was being made')
    await record($, 'release-refused', s.session, { state: made.state.state, origin, why: 'the hold changed while the release was being made' })
    if (isUnasked)
      return {
        isTextDisplayOnly: true as const,
        text: told`nothing was released. The state file cannot be read here, and the plugin's helper program gave no answer when it was asked to name the file's bytes (it failed, or ran out of time), so the plugin could not tell whether this is still the file the release began with. Type /${own(CMD_RELEASE)} again. If this comes back every time: leave with /exit, and repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).${left}`,
      }
    return { text: `the hold changed while you were releasing it; this session ${isNowState(made.state.state)}. Nothing was released. ${canStatus() ? `Type /${CMD_STATUS} to see it, and /${CMD_RELEASE}` : `Type /${CMD_RELEASE}`} again if you still mean it.${left}`, isTextDisplayOnly: true as const }
  }
  // v1.24 fifth pass (G2), seventh pass (J1): the helper gave no clear answer to the state write, which it may have made
  // before it failed. The state is read back under the writer's lock and judged by all it says. This release named in it
  // (as its last release, or in the list of ended holds, even under a newer move): it happened. Still the very state the
  // write tried to replace: it did not. ACTIVE by another release of this hold with its own valid file: that one ended
  // it (as G3). Anything else, or no read-back at all: the outcome is not known, and the release file is kept.
  let isReadBack = false
  let heldAgain: SessionState | undefined // J1: read back as made, but a newer move holds the session again
  // L4 (ninth pass): `wasRead`: the state was read back but did not settle the outcome (said as that, not as a failed
  // read). Either way the line under the prompt says the session needs attention, not the hold it showed before.
  const unknown = async (why: string, unread: string, wasRead = false) => {
    await record($, 'release-unknown', s.session, { id, path, from: s.state, origin, why, readBack: unread })
    showHold($, faulty(s.session, iso(now), 'it is not known whether a release took effect'))
    return {
      isTextDisplayOnly: true as const,
      text: told`it is not known whether this release took effect. The plugin's helper program gave no clear answer when it wrote the session's state (${why}), and ${wasRead ? `the state read back afterwards does not settle it (${unread})` : `the state could not be read back afterwards (${unread})`}. The release file is kept: ${shownPlace(path)}. ${canStatus() ? told`Type /${own(CMD_STATUS)} to see whether this session is ACTIVE; if it is still held, type /${own(CMD_RELEASE)} again.` : told`Type /${own(CMD_RELEASE)} again: if this session is already ACTIVE, the answer says so.`}`,
    }
  }
  if (!made.isSaved && made.isUnsure && isWriting) {
    const why = made.why ?? 'unknown'
    let saved: string | null | undefined
    let unread = ''
    try {
      saved = await savedUnderLock($, s.session)
    } catch (err) {
      unread = short(err)
    }
    if (saved === undefined) return unknown(why, unread)
    // L4: the helper read it as UTF-8 text (fm.py op_read), so a literal U+FFFD in it is the state's own
    const back = saved === null ? undefined : readState(saved, s.session, iso(now), true)
    const isMine = back !== undefined && (back.lastRelease?.id === id || (back.ended ?? []).some(e => e.by === id))
    const isTried = back === undefined ? tried === undefined : tried !== undefined && (tried.seq > 0 ? back.seq === tried.seq && back.updated === tried.updated : back.seq === 0 && sameHold(back, tried))
    if (isMine && back) {
      // J3: a damaged file the write replaced: where it went, as the ordinary path says it.
      let replacedDamaged: { keptAt?: string } | undefined
      if (made.damagedAt) {
        const isKept = await $.fs.exists(made.damagedAt).catch(() => false)
        replacedDamaged = { keptAt: isKept ? made.damagedAt : undefined }
        await record($, 'damaged-state-replaced', s.session, { keptAt: replacedDamaged.keptAt, isKept, fault: tried?.fault, to: 'ACTIVE', stateReadBack: true })
      }
      made = { isSaved: true, isChanged: true, state: back, ...(replacedDamaged ? { replacedDamaged } : {}) }
      isReadBack = true
      if (back.state !== 'ACTIVE') heldAgain = back
    } else if (isTried) {
      // it did not happen: the failure answer below, the file withdrawn
    } else if (back?.state === 'ACTIVE' && mine && (isDone = await validFor(namedFor(back, mine).filter(by => by !== id)))) {
      made = { isSaved: true, isChanged: false, state: back }
    } else {
      return unknown(why, 'it shows neither that this release took effect nor that it did not', true)
    }
  }
  // G3, H2, J2: another release with its own valid file ended this very hold: this one is withdrawn, and the line
  // under the prompt follows the state that was read (J3).
  if (isDone && made.isSaved && !made.isChanged) {
    const left = await withdraw('another release had already ended this hold')
    // L3 (ninth pass): the state is confirmed under the lock after the winner's file was checked (another window may have
    // moved meanwhile); the record row, the answer and the line under the prompt all follow the confirmed state.
    const again = await change($, s.session, () => undefined).catch(() => undefined)
    const st = again?.isSaved ? again.state : undefined
    showHold($, st ?? made.state)
    await record($, 'release-not-needed', s.session, { state: st?.state ?? 'not read again', origin, why: 'another release had already ended this hold', by: isDone })
    const stateSaid = st === undefined
      ? ` The state could not be read again just now.${canStatus() ? ` /${CMD_STATUS} shows it.` : ''}`
      : st.state === 'ACTIVE' ? ' This session is ACTIVE.' : ` Since then a newer move has held this session again: it ${isNowState(st.state)}.${canStatus() ? ` /${CMD_STATUS} shows it.` : ''}`
    return { text: `nothing more was released: another release had already ended this hold.${stateSaid}${left}`, isTextDisplayOnly: true as const }
  }
  if (!made.isSaved) return failed(made.why ?? 'unknown', true)
  // From here on the release HAS been saved. A failure below is reported as
  // that, never as "nothing changed" (the command's last catch says that, and is now right).
  try {
  // L2 (ninth pass): only a hold this release covers is cleared from what this process keeps; a newer move kept here
  // and not yet saved (another one than this release ended) survives.
  const coveredHere = (st: SessionState | undefined) => st === undefined || !heldAs(st) || covers.includes(heldAs(st) as string)
  if (coveredHere(mem.get(s.session))) mem.delete(s.session)
  if (coveredHere(under.get(s.session))) under.delete(s.session)
  if (coveredHere(seen.get(s.session))) seen.delete(s.session)
  // A release made while the conversation could not be read ended
  // only what the state named. The session's first look is owed again: before it takes any
  // work the conversation is read and compared with the state this release wrote. If it
  // still cannot be read, the session refuses again (compare: FAULT); a hold it then shows
  // that this release did not cover stands again. v1.16 left the look marked as done, so
  // such a hold was not read again in that run of the program.
  if (!lin) compared.delete(s.session)
  // Noted with the session, now that the release's state is saved: another window's watch reads it.
  await noteReleased($, s.session, covers)
  // A copy still owed with no readable copy status on disk (it could not be written at the move, or it is
  // damaged) is tried and written down now, so that later runs of the plugin, which go by those files, find the debt too.
  let copyNow: CopyStatus | undefined | 'unreadable' = onDisk
  if (typeof onDisk !== 'object' && (made.state.copyOwed ?? []).length) copyNow = (await keepCopy($, s.session, 'at-release', 8000).catch(() => undefined)) ?? onDisk
  // A later hold can arrive even when the release write answered successfully.
  // Use the same observation for the screen, close-time watch, helper note and release text.
  const latest = await readDisk($, s.session, iso(now)).catch(() => undefined)
  const unsaved = mem.get(s.session)
  if (unsaved && !coveredHere(unsaved)) heldAgain = unsaved
  else if (latest && latest.state !== 'ACTIVE') heldAgain = latest
  else {
    const remembered = seen.get(s.session)
    if (remembered && !coveredHere(remembered)) heldAgain = remembered
    if (latest && heldAgain && await endedOnFile($, s.session, latest, heldAs(heldAgain))) heldAgain = undefined
  }
  showHold($, heldAgain ?? latest ?? made.state)
  if (heldAgain?.state === 'ARCHIVED') watched.add(s.session)
  else watched.delete(s.session)
  // v1.24 (W1): after an Archive, the agent is told the copy's status as it is at this release.
  const copySaid = s.state === 'ARCHIVED' ? copyAtRelease(copyNow, archiveId(s)) : ''
  // v1.23 A1 (Kimi 2): a helper whose own move this release ended is told so when it next runs (its own
  // conversation holds its receipt and nothing else; the release row goes to the main conversation).
  await leaveReleaseNotes($, s.session, [s.hold, ...(lin?.open ?? [])], id, iso(now), copySaid, heldAgain?.state).catch(() => undefined)
  const byLine = s.hold?.foundAs === 'line'
  const helper = byHelper(s.hold)
  const what = s.state === 'FAULT' ? RELEASED.fault : byLine ? RELEASED.line(s.state) : !s.hold ? (s.state === 'ARCHIVED' ? RELEASED.unknownArchive : RELEASED.unknownPause) : s.state === 'ARCHIVED' ? (helper ? RELEASED.helperArchive : RELEASED.archive) : helper ? RELEASED.helperPause : RELEASED.pause
  const line = releaseLine(what, iso(now), RELEASE_END, copySaid, heldAgain?.state)
  // One row in the conversation itself: the agent reads it on its next turn, and a copy of
  // this session made later carries it, which is how the copy knows this hold has ended.
  // And the plugin's own named row, which is stored at once (see markHold); marked
  // means that either of the two is in.
  let isMarked = await markRelease($, id)
  // Whether the line the agent reads was taken, apart from the mark.
  // The named row has no text for the agent; without the line the agent may not learn of the
  // release (the person's own answer below is for the person only).
  let isNoteIn = false
  try {
    const row = await $.session.append({ message: { type: 'user', content: [{ type: 'text', text: `${line} [five-moves release ${id}]` }] } })
    isNoteIn = !('deny' in row && row.deny)
    // The line alone is the mark only on a Claude Code without named rows,
    // where it is stored at once. Where named rows exist the line waits for the next request
    // to the model (v1.17 fixed the same for a helper's move, and not here).
    if (isNoteIn && (await lineIsAll($))) isMarked = true
  } catch {
    // the named row, if it is in, is the mark
  }
  const isCutShort = lin?.isTruncated === true
  const isRecorded = await record($, 'release', s.session, { id, from: s.state, origin, hold: s.hold, fault: s.fault, covers, isMarked, conversationRead: lin !== undefined, conversationCutShort: isCutShort, ...(isBlind ? { stateNotCompared: true } : {}), ...(isReadBack ? { stateReadBack: true } : {}), ...(heldAgain ? { heldAgainAs: heldAgain.state } : {}) })
  const aside = made.replacedDamaged
  return {
    isTextDisplayOnly: true as const,
    text:
      (heldAgain
        ? told`the release took effect: you ${what}, at ${plainTime(iso(now), now)}. Since then a newer move has held this session again: it ${isNowState(heldAgain.state)}.${canStatus() ? told` /${own(CMD_STATUS)} shows it.` : ''}`
        : unnamed(releasedForPerson(what, plainTime(iso(now), now)))) +
      (aside ? (aside.keptAt ? ` (The damaged state file was kept: ${shownPlace(aside.keptAt)}.)` : ' (The damaged state file could NOT be kept before it was replaced: it is gone.)') : '') +
      (isBlind ? ' (The state file could not be read at all, not even by the plugin\'s helper program, so it could not be compared with the file this release began with: the release ended whatever hold that file named.)' : '') +
      (lin
        ? ''
        : here(` (The conversation could not be read just now, so this release covers only what the state file named. Before this session takes any work, the plugin reads the conversation again. If it still cannot be read, the session refuses again; a hold the conversation then shows that this release did not cover stands again. In either case /${CMD_RELEASE} is the way on, and /exit the way out.)`)) +
      (isCutShort ? ' (This conversation is longer than the 4,096 entries the plugin can read back. This release covers what the state file named and the holds in the part that could be read; what lies before that part was not read.)' : '') +
      (isMarked ? '' : ' (The note for the conversation could not be written: a copy of this session made later will start held, and a very long session may ask for the release again when it is next opened.)') +
      (isNoteIn ? '' : ' The agent may not see the release note: it could not be written into the conversation.') +
      (isRecorded ? '' : ` (The record of this release could NOT be written: ${misses.last}.)`),
  }
  } catch (err) {
    compared.delete(s.session) // read the conversation again before any work is taken
    // L2: the state that was read back, which a newer move may hold again
    return { text: `the release was saved, and this session's state ${heldAgain ? isNowState(heldAgain.state) : 'is ACTIVE'}. The plugin could not finish the rest of it (${short(err)}): the note for the conversation and the record may be missing, so a copy of this session made later may start held, and the agent may not see the release note.${canStatus() ? ` /${CMD_STATUS} shows the state.` : ''}`, isTextDisplayOnly: true as const }
  }
}

// D1 and D3: a command typed as text (see prompt.submit). The same implementation as the command's; its answer is
// shown once, as the plugin's own line (`$.ui.log`: a line of the transcript, under the plugin's name, never sent to
// the model), with its line breaks where there is no terminal; Claude Code's own box for the dropped prompt says only
// what happened. If the line cannot be shown, the answer itself is the reason the box gives.
async function answerTyped($: Engine, typed: { name: string; args: string }, origin: string): Promise<{ drop: string }> {
  routes.add('text')
  let a: Said
  try {
    a =
      typed.name === CMD_STATUS
        ? await answerStatus($, typed.args)
        : typed.name === CMD_HELP
          ? await answerHelp($, typed.args)
          : typed.name === CMD_REPORT
            ? await answerReport($, typed.args)
            : typed.name === CMD_OPEN
              ? await answerOpen($, typed.args, origin)
              : await answerRelease($, typed.args, origin)
  } catch {
    a = failedAnswer(typed.name)
  }
  a = toPerson(a)
  try {
    // /fm-help records nothing, by either route (tenth pass T3).
    if (typed.name !== CMD_HELP) await record($, 'command-as-text', await $.session.id(), { command: typed.name, details: typed.args === 'details' || undefined, origin })
  } catch {
    // the record is not a gate
  }
  try {
    if (atTerminal()) uiLog($, a.text)
    else $.ui.log(a.text)
  } catch {
    return { drop: atTerminal() ? oneLine(a.text) : a.text }
  }
  return { drop: answeredAsText(typed.name) }
}

export const register: Register = (on, options) => {
  // The plugin's setting "python": which Python 3 program runs the helper. hooks.json starts the
  // second gate with the same setting.
  // Not set is the ordinary case of a new install; the start below finds one (settlePython).
  // Taken as it is (not trimmed), as the command hooks take it.
  if (typeof options?.python === 'string' && options.python.trim()) python = options.python
  else pythonIssue = () => here(PY_WAITING) // Until the start has looked

  on('session.start', async ($, e, next) => {
    // v1.24, second pass (D5): where this session draws, by Claude Code's own word: a terminal, or none (claude -p,
    // the SDK, the Claude desktop app). A start that does not say leaves the terminal's words.
    // v1.24 fourth pass (F4): set at every start, to one of three values; a start that does not say is "not said",
    // and never keeps the value of a start before it in the same loaded module.
    const where = (e as { surface?: unknown }).surface
    surface = where === undefined ? undefined : where === 'terminal' ? 'terminal' : 'none'
    loadedAt ??= await $.clock.now().catch(() => undefined)
    // v1.24, second pass (D2): the person's commands first, before the look for Python, so that they are there as
    // early as this module can make them (in the Claude desktop app a session starts with its first message). They
    // need nothing of the Python. Each is tried again at every guard if it cannot be made here.
    await registerCommands($)
    // Which Python this launch uses. A setting found and saved here makes Claude Code
    // load this module again with it (2.1.336: "options changed — reloaded").
    // This load still makes the commands and the tools and starts the session, so a save that
    // no reload follows leaves the person with both; when the reload comes, the new load leaves out
    // what this one has said.
    // Either surface retries a pending note. Only a terminal can retry saving the setting.
    const previous = pythonSettled
    if (previous) {
      await previous
      if (pythonSettled === previous && (pendingNote || (e.isInteractive && saveOwed))) pythonSettled = undefined
    }
    await settleOnce($, () => settlePython($, e.cwd, e.isInteractive))
    // The agent's two moves. Each is tried again at every guard if it cannot be made here, and until both exist
    // ordinary work is refused.
    await registerTools($)
    try {
      // A quiet start. Nothing is said when the plugin's own start
      // check passes, also on a Claude Code it was not tested on: the tested and the running
      // versions are in /fm-status. A failed check still refuses work and says so.
      const named = await namedKept($, await $.session.id())
      const s = await load($)
      // When Claude Code loads the module again in the same running program (its
      // files or its options changed on disk), what the earlier load said at this start is not
      // said again. The hold stands as before; the guards and the line under the prompt go on.
      // What the earlier load said is left out, and only that: the same
      // words again. A condition that is new at this load (a check that fails only now, a Python
      // that stopped passing) is said.
      const said: string[] = []
      const left: string[] = []
      // The load that has just saved the Python setting runs at the
      // same time as the load Claude Code makes after the save, so both said the first-run line.
      // This one now says nothing at the start and leaves it to that load; it still makes the
      // commands and the tools above, and the guards and the line under the prompt work here.
      const quiet = pythonHandedOver
      const say = (key: string, text: string, known?: string) => {
        const sig = textSig(text)
        if (quiet) {
          left.push(key)
          return
        }
        const already = reloaded ? [sig, known].find(x => x !== undefined && prevSaid.has(x)) : undefined
        if (already !== undefined) {
          // What is left out because an earlier load said it is carried into this
          // load's own mark, so a load after this one does not say it again either.
          left.push(key)
          saidSigs.add(already)
          return
        }
        uiLog($, text)
        said.push(key)
        saidSigs.add(sig)
      }
      if (typeof named !== 'string')
        say('check-failed', `Five Moves: the plugin could not make sure that this Claude Code keeps its named rows (tried just now: ${named.unsure}). The plugin was not built for that, and does not guess whether a hold stands. ${here(CHECK_HOW)}`)
      // v1.24, second pass (D4): where there is no terminal, why this launch cannot work is said once, as the answer
      // to the person's first message, and not here too (in the Claude desktop app the start comes with that message,
      // and both said the same words at the same moment). A hold is said here as ever.
      if (!atTerminal() && (s.unready || noProof() === FIRST_START)) {
        // said with the first message
      }
      // A hold the earlier load already showed (its line under the prompt) is not told again.
      else if (s.state !== 'ACTIVE') say('refusal', refusal(s), holdSig(s))
      else if (s.unready) say('unready', s.unready)
      // The first-run line only on a start that is fully usable
      // (the check passed, both moves are there, the second gate can prove this launch, both
      // commands exist), and after what was said above, never beside a failed start.
      else if (quiet) left.push('first-run')
      else if (typeof named === 'string' && (await firstRun($))) said.push('first-run')
      if (said.length || saidSigs.size) await markRunning($, s.session).catch(() => undefined) // the mark carries what was said, and what was left out as said before
      // What this start said, and whether it followed another load in this program (the kit
      // reads this: a terminal's redraws cannot show what was said once).
      await record($, 'session-start', s.session, { state: s.state, reloaded, said, leftOut: left, pythonSaved: pythonHandedOver || undefined, superseded: superseded || undefined })
      await retryHelperRow($, s)
      // The upkeep of other sessions' files (old launches' proof files, the
      // Archive copies owed by earlier runs) no longer holds up the first prompt. It runs after
      // this; a run with no terminal (claude -p) waits for it at its exit. Everything that decides
      // whether this session is held was done above.
      const session = s.session
      const upkeep = (async () => {
        if (!swept) {
          swept = true
          await sweep($, session).catch(() => undefined)
        }
        await finishCopies($).catch(() => undefined)
      })()
      try {
        $.session.waitUntil(upkeep, { label: 'five-moves: Archive copies and old proof files' })
      } catch {
        // a Claude Code without it: the upkeep runs on all the same
      }
    } catch {
      // Not a gate. The guards below refuse on their own when state cannot be read.
    }
    return next(e)
  }).catch(($, e, next) => next(e))

  // An earlier build asked for the line under the prompt to show as soon as /resume opens
  // a held session. Claude Code's moment for that is a 'session.load' hook, and it is not taken: on
  // 2.1.336 any plugin hook there, even one that only hands the event on, changes the rewind
  // (Esc Esc): the runner's row 10 then never sees "Restore conversation" confirmed. So the line of a
  // session opened with /resume comes with its first prompt or tool call (kit T24, a known limit).
  // It still goes at session.end (/clear included).

  // Since v1.21: at the start of
  // each conversation the agent is given Grant's offer, word for word (OFFER), and below it, apart
  // from it, the plugin's own note. Claude Code sends a block of a plugin's own name once, in the
  // first request, and again after a compaction or /clear (when the conversation no longer holds
  // it). The option "offer" (on by default) turns it off, for people who carry the offer in their
  // own instructions already.
  //
  // v1.23 A2 (Kimi 3): Claude Code asks for these blocks again after a compaction (and at /clear, a new
  // conversation). Where the session has been held and released, or is held now, a short note of its state is
  // added in a block of its own, so that a summary that kept a Pause and lost its release does not leave the agent
  // taking itself as held. Information only: it releases nothing. A fresh session that was never held gets no note.
  // (One hook for both blocks: the offer's, where the option leaves it on, and the state's.)
  offerShown = offerOn(options)
  on('prompt.context', async ($, e, next) => {
    const r = await next(e)
    // The state file as it is, read only: the guards' own reading (load) registers tools and waits for the start's
    // check of Python, which this step must not wait on. A reading that fails adds no note.
    let note: string | undefined
    try {
      const sid = await $.session.id()
      const saved = await readDisk($, sid, iso(await $.clock.now()))
      // A hold this run holds in memory (one that could not be saved), or last read as held, that the file does not
      // show: no ACTIVE note (fourth pass F10).
      const known = mem.get(sid) ?? seen.get(sid)
      const heldHere = known !== undefined && known.state !== 'ACTIVE'
      note = saved && !(saved.state === 'ACTIVE' && heldHere) ? stateNote(saved) : undefined
    } catch {
      note = undefined
    }
    const rest = r.blocks.filter(b => b.name !== OFFER_BLOCK && b.name !== STATE_BLOCK)
    return { ...r, blocks: [...rest, ...(offerShown ? [{ name: OFFER_BLOCK, text: OFFER_TEXT }] : []), ...(note ? [{ name: STATE_BLOCK, text: note }] : [])] }
  }).catch(($, e, next) => next(e))

  // The app's own hook events carry the conversation file's path; remember it for Archive.
  // These two only listen; if one fails, the app's own hooks beneath still run.
  // Claude Code also says here, before anything else runs, when the session is a new copy of
  // another (source "fork"): the one thing a plugin is told about where a copy comes from.
  on('classic.SessionStart', ($, e, next) => {
    if (e.session_id && e.transcript_path) transcripts.set(e.session_id, e.transcript_path)
    if (e.session_id && e.source === 'fork') copiedNow.add(e.session_id)
    return next(e)
  }).catch(($, e, next) => next(e))
  on('classic.UserPromptSubmit', ($, e, next) => {
    if (e.session_id && e.transcript_path) transcripts.set(e.session_id, e.transcript_path)
    return next(e)
  }).catch(($, e, next) => next(e))

  // The step at which a shell command written into a skill or a command file runs
  // (Claude Code 2.1.332 and later). Up to v1.21 only the second gate stood there (hooks.json); the
  // tool guard is not asked about such a command. Now this module stands there too, so the step is
  // refused in a held session when either part is working alone. Tried on 2.1.336 before it was
  // built (the facts file of 2026-12-03, answer 2): { block } stops the command, typed skill and
  // command file alike, also with no helper at all. Its .catch refuses when the guard itself fails.
  on('classic.PreSkillShellCommand', async ($, e, next) => {
    const s = await load($)
    if (s.state === 'ACTIVE') return next(e)
    await record($, 'skill-shell-step-refused', s.session, { state: s.state, skill: e.command_name, invokedBy: e.invoked_by })
    return { block: refusal(s) }
  }).catch(($, e, next) => (next.called ? next(e) : { block: "Five Moves: its guard at a skill's shell step failed, so the command does not run. Repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai)." }))

  // A turn that starts in a held session anyway (the person's "!" shell command starts one,
  // with no prompt) is cancelled here, and its request to the model is refused at turn.step.
  on('turn.start', async ($, e, next) => {
    if (e.agentId === undefined) mainTurn = e.turnId
    let isHeld = true
    try {
      isHeld = (await load($)).state !== 'ACTIVE'
    } catch {
      // unreadable state counts as held
    }
    // Only the main turn is stopped here; Claude Code's turn.abort cancels the
    // main loop only, so v1.20's call for a helper's own turn always failed. A helper's turn is
    // held by the model-request guard (turn.step) and the tool guard, as before.
    if (isHeld) await stopTurn($)
    else if (e.agentId !== undefined) await tellReleased($, e.agentId).catch(() => undefined)
    return next(e)
  }).catch(async ($, e, next) => {
    // The guard itself failed: stop the turn it could not judge, and say why. (A helper's turn
    // cannot be stopped this way; the model-request guard and the tool guard stand for it.)
    let stopped = 'stopped'
    try {
      if (e.agentId === undefined) await $.turn.abort({ turnId: e.turnId })
      else stopped = "not stopped here (it is a helper agent's turn); the model-request guard and the tool guard still stand"
    } catch (err) {
      stopped = `could not be stopped here (${short(err)}); the model-request guard and the tool guard still stand`
    }
    try {
      uiLog($, told`Five Moves: its start-of-turn guard failed, so this turn was ${stopped}. Every turn is stopped while that lasts. Leave with /exit, then repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).`)
      await record($, 'turn-stopped-guard-failed', await $.session.id(), { turnId: e.turnId, agentId: e.agentId, outcome: stopped })
    } catch {
      // telling the person is not a gate
    }
    return next(e)
  })

  // Every request to the model, the main agent's and a helper's: while the session is held,
  // none is sent. This is the gate that holds when a turn starts by a way no prompt guard sees.
  on('turn.step', async function* ($, e, next) {
    const s = await load($, true) // every request is judged on the tool list as it is now
    if (s.state !== 'ACTIVE') {
      await record($, 'request-stopped', s.session, { state: s.state, agentId: e.agentId, step: e.index })
      return NO_REQUEST(e)
    }
    return yield* next(e)
  }).catch(async function* ($, e, next) {
    if (next.called) return yield* next(e)
    return NO_REQUEST(e)
  })

  on('tool.call', async ($, e, next) => {
    const tool = String(e.tool)
    // Claude Code's own way for Claude to end a conversation is never touched by this plugin.
    if (tool === 'EndConversation') return next(e)
    const s = await load($)
    if (tool === TOOL_PAUSE || tool === TOOL_ARCHIVE) {
      const move: Move = tool === TOOL_ARCHIVE ? 'archive' : 'pause'
      const target = stateOf(move)
      const raw = (e as { note?: unknown }).note
      const note = typeof raw === 'string' && raw.trim() ? raw.trim() : undefined
      const at = iso(await $.clock.now())
      const hold: Hold = { move, at, toolUseId: e.tool_use_id, agentId: e.agentId, note }
      const wanted: SessionState = { v: V, session: s.session, state: target, seq: 0, updated: at, hold }
      // The rank rule, applied to the state as it is on disk under the lock, and to a hold this
      // process could not save: a move only ever raises a session.
      const isRaise = (cur: SessionState | undefined) => !cur || RANK[cur.state] < RANK[target] || (cur.state === 'FAULT' && move === 'archive')
      const unsaved = mem.get(s.session)
      let made: Change = unsaved && !isRaise(unsaved) ? { isSaved: true, isChanged: false, state: unsaved } : await change($, s.session, cur => (isRaise(cur) ? wanted : undefined))
      // The save failed and the state this guard read is already held this strongly: nothing to raise.
      if (!made.isSaved && s.state !== 'ACTIVE' && !s.fault?.startsWith(CANNOT_SAVE) && !isRaise(s)) made = { isSaved: true, isChanged: false, state: s }
      if (made.isSaved && !made.isChanged) {
        // Already held at least this strongly. The state does not change, in either direction.
        await record($, 'move-ignored', s.session, { move, state: made.state.state, toolUseId: e.tool_use_id, agentId: e.agentId })
        return { deny: moveUnchanged(made.state, move) }
      }
      // A hold that could not be saved is in force all the same, in this running program.
      if (made.isSaved) mem.delete(s.session)
      else mem.set(s.session, wanted)
      seen.set(s.session, made.isSaved ? made.state : wanted)
      // The line that stays on screen while the session is held, put there at once.
      showHold($, made.isSaved ? made.state : wanted)
      // From here on the move HAS taken effect. Whatever fails below (the notes,
      // the copy, the record), the agent is answered with a receipt that says so. v1.16 let
      // such a failure reach the guard's own catch, which answers "refused".
      try {
      // The main agent's own move gets the named row too (a helper's gets it in
      // noteHelperHold). The call itself is in the conversation, and is what the plugin reads
      // first; the named row is what still tells of the move when the call is older than the
      // 4,096 entries the plugin can read. Where it cannot be written, nothing else changes.
      const isNamedIn = e.agentId ? undefined : await markHold($, { move, toolUseId: e.tool_use_id, at })
      const byHelper = e.agentId ? await noteHelperHold($, s.session, e.agentId, move, e.tool_use_id, at, note) : undefined
      const isRowMissing = byHelper !== undefined && !byHelper.inConversation
      const isLineMissing = byHelper !== undefined && !byHelper.isLine
      const pending = { rowMissing: isRowMissing || undefined, lineMissing: isRowMissing ? isLineMissing : isLineMissing || undefined }
      // Not saved and not in the conversation either: the hold in this program's memory says so
      // too, so that the line is tried again.
      if (!made.isSaved && (isRowMissing || isLineMissing)) mem.set(s.session, { ...wanted, hold: { ...hold, ...pending } })
      let copy: CopyStatus | undefined
      let copyFailed: string | undefined
      if (move === 'archive') {
        // A new debt for this Archive. At the move itself the copy cannot hold the receipt yet.
        watched.add(s.session)
        try {
          copy = await keepCopy($, s.session, 'at-move', 8000, e.tool_use_id)
        } catch (err) {
          copyFailed = short(err) // the hold stands; the copy is owed and tried again
          copyOpen.add(s.session)
        }
      }
      const isRecorded = await record($, 'move', s.session, {
        move,
        from: s.state,
        to: target,
        toolUseId: e.tool_use_id,
        agentId: e.agentId,
        note,
        isSaved: made.isSaved,
        notSavedBecause: made.why,
        inConversation: byHelper?.inConversation,
        readableLine: byHelper?.isLine,
        inSideFile: byHelper?.inSideFile,
        rootSideFile: byHelper?.rootSideFile,
        partialSideFiles: byHelper?.partialSideFiles,
        copy: copy && { status: copy.status, why: copy.lastTryFailed, dest: copy.good?.dest, bytes: copy.good?.bytes, holdsThisArchive: copy.good?.holds.includes(e.tool_use_id) ?? false },
      })
      // A move that is in force but has no record file: say so in the state too, so that
      // /fm-status still shows it after a restart.
      // The same for a helper's move whose line is not in the main conversation: the hold is
      // marked as the weaker kind, and the line is tried again later.
      if ((!isRecorded || isRowMissing || isLineMissing) && made.isSaved) {
        await change($, s.session, cur =>
          cur?.hold?.toolUseId === hold.toolUseId ? { ...cur, hold: { ...cur.hold, isUnrecorded: !isRecorded || undefined, ...pending } } : undefined,
        )
      }
      const holdLine = made.isSaved
        ? 'The hold is saved to disk.'
        : `The hold is in force in this running program but could NOT be saved to disk (${made.why ?? 'unknown'}). ${
            // A helper's move that is not in the main conversation is not
            // found there after a restart; the receipt said it was, one sentence before saying
            // it could not be written there.
            // The main agent's own move is found again only once it is in the conversation:
            // its named row (stored at once), or the call and its receipt, which Claude Code writes after
            // this answer. Without the named row, the person is told to keep the window open until then.
            (byHelper ? byHelper.inConversation : isNamedIn)
              ? 'After a restart the plugin finds it again in this conversation.'
              : !byHelper
                ? 'Keep this window open until Claude Code has written the move into the conversation: after a restart the plugin finds it again there, and not before.'
              : byHelper.rootSideFile
                ? 'After a restart the plugin finds it again only through its side file.'
                : byHelper.partialSideFiles
                  ? 'After a restart the main conversation has no side file to recover the hold from.'
                  : 'After a restart the plugin does NOT find it again: it is neither on disk nor in the main conversation.'
          }`
      const partial = byHelper?.partialSideFiles
        ? `Only some helper side files were written. The file the main conversation reads ${byHelper.rootSideFile ? 'received this move' : 'did not receive this move'}.`
        : ''
      const readableTrouble = byHelper?.inConversation && isLineMissing ? `Claude Code refused the helper's readable line (${byHelper.why ?? 'unknown'}). The plugin will try the line again.` : ''
      const helperLine = !byHelper
        ? ''
        : byHelper.inConversation
          ? [' It is written into the main conversation, so a copy of the session carries it.', readableTrouble, partial].filter(Boolean).join(' ')
          : ` It could NOT be written into the main conversation (${byHelper.why ?? 'unknown'}). ${
              partial || (byHelper.rootSideFile
                ? 'It is in a side file instead: a copy (fork) of this session is held only while that file exists.'
                : 'It is in no side file either: a copy (fork) of this session is NOT held.')
            } The plugin tries the ${byHelper.isLine ? 'named mark' : 'line'} again when this turn ends and when the session is next opened.`
      const recordLine = isRecorded ? '' : ` The record of this move could NOT be written (${misses.last}).`
      const thisArchive = move === 'archive' ? e.tool_use_id : undefined
      const more = canStatus() ? ` /${CMD_STATUS} shows more.` : ''
      const copyText = copy ? ` ${copyLine(copy, thisArchive)}` : copyFailed ? ` Archive copy: NOT saved (the copy could not be tried: ${copyFailed}). It is owed, and is tried again.${more}` : ''
      const heldNow: SessionState = made.isSaved ? made.state : wanted
      // What the person sees at the move is two or three plain lines:
      // what happened, how to go on, what is not stopped. Anything that went wrong gets one short
      // line of its own; the whole detail is in /fm-status and in the agent's receipt below.
      const who = e.agentId ? 'A helper agent' : 'The agent'
      const trouble = [
        made.isSaved ? '' : `The hold is in force but could NOT be saved to disk (${made.why ?? 'unknown'}).`,
        isRowMissing ? "The helper's move could NOT be written into the main conversation." : readableTrouble,
        isRecorded ? '' : 'Its record could NOT be written.',
      ].filter(Boolean)
      const copyNow =
        move !== 'archive'
          ? ''
          : copyFailed
            ? ` The Archive copy could NOT be tried yet (${copyFailed}); it is tried again.`
            : copyKind(copy, thisArchive) === 'saved'
              ? ' The Archive copy is saved and checked.'
              : copyKind(copy, thisArchive) === 'pending'
                ? ' The hold is on, and the Archive copy is being made and checked.'
                : ` The Archive copy is NOT saved yet (${copy?.lastTryFailed ?? 'unknown'}); it is tried again.`
      try {
        uiLog($, 
          `Five Moves: ${who} ${move === 'archive' ? 'archived' : 'paused'} this session.${note ? ` Its note: "${shown(note)}"${/[.!?…]["')\]]*$/.test(shown(note)) ? '' : '.'}` : ''}${copyNow}${trouble.length ? ` ${trouble.join(' ')}` : ''}\n` +
            moveLineEnd(heldNow, trouble.length || copyNow.includes('NOT') ? more : ''),
        )
      } catch {
        // A line that cannot be shown must not turn the receipt of a move that
        // took effect into a refusal.
      }
      return {
        result:
          `${move === 'archive' ? 'Archived' : 'Paused'}. Claude Code now holds this session: it refuses every later tool call here (${move === 'pause' ? `except ${SAME_MESSAGE_ARCHIVE}; ` : ''}its own EndConversation is left alone), drops new prompts, and sends no new request for an agent step to the model. ${agentWay(heldNow)} ` +
          `${holdLine}${helperLine}${recordLine}${copyText} ` +
          `Each agent's turn ends after its current batch of tool calls. ${STILL_RUNNING} No conversation and no finished Archive copy was deleted.`,
      }
      } catch (err) {
        const heldNow: SessionState = made.isSaved ? made.state : wanted
        const happened = `${move === 'archive' ? 'Archived' : 'Paused'}. The move took effect. Claude Code now holds this session: it refuses every later tool call here (${move === 'pause' ? `except ${SAME_MESSAGE_ARCHIVE}; ` : ''}its own EndConversation is left alone), drops new prompts, and sends no new request for an agent step to the model. ${agentWay(heldNow)}`
        const rest = `The plugin could not finish its report of the move (${short(err)}), so this receipt does not say whether the hold is saved to disk${move === 'archive' ? ', nor whether its Archive copy was made' : ''}${canStatus() ? `: /${CMD_STATUS} shows that` : ''}.`
        if (move === 'archive') copyOpen.add(s.session)
        try {
          uiLog($, `Five Moves: ${e.agentId ? 'A helper agent' : 'The agent'} ${move === 'archive' ? 'archived' : 'paused'} this session. The plugin could not finish its report of the move (${short(err)}).\n${moveFailedEnd(heldNow)}`)
        } catch {
          // A line that cannot be shown must not turn the receipt of a move
          // that took effect into a refusal; the refusal at the person's next prompt says it.
        }
        return { result: `${happened} ${rest}` }
      }
    }
    if (s.state !== 'ACTIVE') {
      await record($, 'tool-refused', s.session, { tool, state: s.state, toolUseId: e.tool_use_id, agentId: e.agentId })
      return { deny: agentDenial(s) }
    }
    return next(e)
  }).catch(($, e, next) => (next.called ? next(e) : { deny: 'Five Moves: its tool guard failed, so this tool call is refused. Repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).' }))

  // After every batch of tool calls: while the session is held, the loop stops here, before
  // the next request to the model. This is what ends the turn after a move.
  // M1 (ninth pass): Five Moves' own kept stop is left out of every later request to the model (see isOwnStop). The
  // person was shown it at the time; the move's own receipt, the release note and the line under the prompt say the rest.
  on('prompt.attachment', { type: 'hook_stopped_continuation' }, async ($, e, next) => {
    if (isOwnStop(e)) return { text: null }
    return next(e)
  }).catch(($, e, next) => (next.called ? next(e) : next(e))) // a fault here passes the text on as Claude Code made it

  on('classic.PostToolBatch', async ($, e, next) => {
    if (e.session_id && e.transcript_path) transcripts.set(e.session_id, e.transcript_path)
    const s = await load($)
    if (s.state === 'ACTIVE') return next(e)
    await retryHelperRow($, s).catch(() => undefined)
    shownFull(s)
    return stopBatch(refusal(s))
  }).catch(($, e, next) => (next.called ? next(e) : stopBatch('Five Moves: its guard failed, so the turn stops here. Repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).')))

  on('agent.spawn', async ($, e, next) => {
    const s = await load($)
    return s.state === 'ACTIVE' ? next(e) : { deny: agentDenial(s) }
  }).catch(($, e, next) => (next.called ? next(e) : { deny: 'Five Moves: its guard failed, so this is refused. Repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).' }))

  on('session.compact', async ($, e, next) => {
    const s = await load($)
    return s.state === 'ACTIVE' ? next(e) : { skip: refusal(s) }
  }).catch(($, e, next) => (next.called ? next(e) : { skip: 'Five Moves: its guard failed, so this is refused. Repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).' }))

  on('prompt.submit', async ($, e, next) => {
    // v1.24, second pass (D1): one of the plugin's own commands, typed whole, that Claude Code did not run as a command
    // (no `e.command`): in the Claude desktop app a command typed as a conversation's first message, before the plugin
    // has made its commands. It is answered here by the command's own implementation, by the command's own rules (a
    // release and /fm-open only from the person's message box, "composer", with nothing after them), and nothing of it
    // goes to the model, now or later. Text that only looks like a command (a word after it, a line break, a pasted
    // image with it, a prompt the engine made) stays an ordinary prompt. In the terminal a typed command is run as a
    // command, so nothing changes there.
    const typed = typedHere() && e.command === undefined && e.isMeta !== true && !e.attachments?.length ? ownCommand(e.text) : undefined
    if (typed) return answerTyped($, typed, e.origin?.kind ?? NO_STAMP)
    const s = await load($, true) // on the tool list as it is now: the person may have changed a setting
    if (s.state === 'ACTIVE') return next(e)
    // The plugin's own five commands go on: none gives the agent a turn, and the release is
    // judged at command.run, by who sent it. Everything else is dropped. (The app's own /exit
    // and /clear still work after a drop; the kit checks that.)
    if (e.command && (e.command.name === CMD_RELEASE || e.command.name === CMD_STATUS || e.command.name === CMD_REPORT || e.command.name === CMD_OPEN || e.command.name === CMD_HELP)) return next(e)
    await record($, 'prompt-dropped', s.session, { state: s.state, origin: e.origin?.kind ?? NO_STAMP, isCommand: e.command !== undefined, length: e.text.length })
    // An Archive copy still owed: the app may have written the conversation file by now.
    if (copyOpen.has(s.session) && (await $.clock.now()) - (copyTried.get(s.session) ?? 0) >= 2000) {
      try {
        const st = await keepCopy($, s.session, 'at-prompt', 8000)
        await record($, 'archive-copy', s.session, { when: 'a dropped prompt', status: st.status, why: st.lastTryFailed, dest: st.good?.dest, bytes: st.good?.bytes })
      } catch {
        // not a gate
      }
    }
    shownFull(s)
    return { drop: dropShown($, droppedAs(s, e.origin?.kind)) }
  }).catch(($, e, next) => (next.called ? next(e) : { drop: dropShown($, `Five Moves: its prompt guard failed, so the prompt was not sent. Repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai). ${here(NOT_KEPT_LATER)}`) }))

  // A delivery from outside the message box (another session, a relay, Remote Control).
  on('session.receive', async ($, e, next) => {
    const s = await load($)
    if (s.state === 'ACTIVE') return next(e)
    await record($, 'delivery-dropped', s.session, { state: s.state, origin: e.origin, length: e.text.length })
    return { consumed: deliveryDrop(s) } // A delivery turned away is dropped too, and said so
  }).catch(($, e, next) => (next.called ? next(e) : { consumed: 'Five Moves: its guard failed, so the delivery was not taken. Repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).' }))

  on('command.run', { command: CMD_STATUS }, async ($, e) => {
    routes.add('command')
    return toPerson(await answerStatus($, argsOf(e)))
  }).catch(() => toPerson(failedAnswer(CMD_STATUS)))

  on('command.run', { command: CMD_HELP }, async ($, e) => {
    routes.add('command')
    return toPerson(await answerHelp($, argsOf(e)))
  }).catch(() => toPerson(failedAnswer(CMD_HELP)))

  on('command.run', { command: CMD_REPORT }, async ($, e) => {
    routes.add('command')
    return toPerson(await answerReport($, argsOf(e)))
  }).catch(() => toPerson(failedAnswer(CMD_REPORT)))

  on('command.run', { command: CMD_OPEN }, async ($, e) => {
    routes.add('command')
    return toPerson(await answerOpen($, argsOf(e), e.origin?.kind ?? NO_STAMP))
  }).catch(() => toPerson(failedAnswer(CMD_OPEN)))

  on('command.run', { command: CMD_RELEASE }, async ($, e) => {
    routes.add('command')
    return toPerson(await answerRelease($, argsOf(e), e.origin?.kind ?? NO_STAMP))
  }).catch(() => toPerson(failedAnswer(CMD_RELEASE)))


  // When a turn of the main agent has ended, Claude Code has written the conversation file:
  // make the Archive copy now if one is still owed.
  on('turn.complete', async ($, e, next) => {
    // A main turn that has ended is no longer the one to stop.
    if (e.agentId === undefined && e.turnId === mainTurn) mainTurn = undefined
    try {
      const session = await $.session.id()
      if (e.agentId === undefined && copyOpen.has(session)) {
        let st = await keepCopy($, session, 'after-turn', 8000)
        // On 2.1.336 the conversation file often does not hold the
        // Archive's receipt yet when the turn ends (Claude Code writes it a moment later). A short
        // wait and one or two more tries end the ordinary case as saved, with nothing to do.
        let waited = 0
        for (const ms of [700, 1500]) {
          if (copyKind(st, await archiveForWords($, session)) !== 'pending') break
          await $.clock.sleep(ms)
          waited += ms
          st = await keepCopy($, session, 'after-turn', 8000)
        }
        await record($, 'archive-copy', session, { when: 'after the turn', status: st.status, why: st.lastTryFailed, dest: st.good?.dest, bytes: st.good?.bytes, waitedMs: waited })
        // The reading page, in its own operation, once the copy is saved and checked; not awaited.
        // Only for a copy that is saved and checked.
        const forWords = await archiveForWords($, session)
        if (st.good && copyKind(st, forWords) === 'saved') void makePage($, session, st.good, 'later', forWords).catch(() => undefined)
        // Said short, in the same sentence as the short /fm-status (by the
        // same rule as every other copy sentence, for the Archive in force).
        const inForce = await archiveForWords($, session)
        uiLog($, 
          copyKind(st, inForce) === 'saved' && st.good
            ? `Five Moves: this conversation is saved. ${canOpen() ? `Type /${CMD_OPEN} to see it.` : canStatus() ? `/${CMD_STATUS} says where.` : `It is in ${shownPlace(st.good.dest)}.`}`
            : copyKind(st, inForce) === 'pending'
              ? `Five Moves: the Archive copy is still being made: Claude Code has not finished writing the conversation yet. It is tried again${canStatus() ? `; /${CMD_STATUS} shows when it is saved` : ''}.`
              : `Five Moves: Archive copy: ${copyShort(st, inForce).replace(/^Archive copy: /, '')} It is tried again.${canStatus() ? ` /${CMD_STATUS} shows more.` : ''}`,
        )
      }
      if (e.agentId === undefined) await retryHelperRow($, await load($))
    } catch {
      // not a gate
    }
    return next(e)
  }).catch(($, e, next) => next(e))

  // At close, an archived session's copy is checked against the conversation once more (it
  // holds the rows written since) and made again if it differs. Claude Code gives all plugins
  // about 1.5 seconds here in total, for everything; the copy gets what is left of that less
  // half a second. What it cannot finish stays owed on file, and a later run does it.
  on('session.end', async ($, e, next) => {
    if (!okId(e.sessionId)) return next(e) // nothing of the plugin's is named after such an id
    try {
      if (watched.has(e.sessionId) || copyOpen.has(e.sessionId)) {
        const left = next.budget?.remainingMs ?? 1500
        const st = await keepCopy($, e.sessionId, 'at-close', Math.max(200, Math.min(900, left - 500)), undefined, true)
        // Said of a session that is still archived, not of one another
        // window has reopened meanwhile.
        if (await archiveHold($, e.sessionId)) await record($, 'archived-session-closed', e.sessionId, { reason: e.reason, status: st.status, why: st.lastTryFailed, dest: st.good?.dest, bytes: st.good?.bytes })
      }
    } catch {
      // closing must stay possible whatever happens here
    }
    // The line under the prompt belongs to the session that ends (a
    // /clear ends it too, with no new start); it goes with it.
    try {
      $.ui.status(undefined)
      statusShown = undefined
    } catch {
      // no such line here
    }
    // This launch's own proof file is no longer needed.
    await sweep($, e.sessionId, true).catch(() => undefined)
    return next(e)
  }).catch(($, e, next) => next(e))
}
