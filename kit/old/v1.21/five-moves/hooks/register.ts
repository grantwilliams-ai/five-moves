import type { EngineInterface, Register } from 'claude-code'

// Five Moves v1.21 (plugin version 1.21.0). Grant Williams, with heavy AI assistance from multiple labs.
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
//   - v1.21: gives the agent Grant's five-moves offer at the start of each conversation (an
//     option turns it off), and keeps a status line on screen while the session is held
//   - writes one record file per event, and says so when it cannot
//   - removes nothing of the person's: no conversation, and no finished Archive copy. What the
//     plugin does remove is its own: the proof files of launches that are over, and (the
//     helper) an Archive copy folder that was never finished
// hooks/fm.py is the helper program (Python, standard library only): the lock, the Archive copy
// and its checks, and the process proof. Started by Claude Code as a hook it is also the second
// gate, for when this module does not load or a guard is skipped. Nothing here uses a shell.
// Which Python runs it is the plugin's setting "python" (plugin.json userConfig "python"), used by
// this module and by hooks.json alike.
//
// Every guard below judges before it calls next and does nothing after it; each has a .catch
// that refuses when the guard itself fails.

const TESTED_ON = '2.1.336'
// From this version on a shell command written into a skill or command file is run at a step of
// its own, with a hook before it (PreSkillShellCommand). v1.15: the second gate stands at that
// step (hooks.json). This module cannot: tried on 2.1.334, its tool guard is not asked about
// such a command, and Claude Code's documents say the same of PreToolUse. A typed skill or
// command is stopped earlier, as a prompt, by both gates. An older Claude Code has no such step
// and leaves the entry in hooks.json out (2.1.323 and 2.1.331, tried: no dialog, no refusal;
// `claude plugin validate` there says "unknown hook event; entry ignored at runtime").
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
const NO_CHANGE = '[five-moves no-change]'
const NO_STAMP = 'no stamp'
// A release row is the whole of one text block, written by this plugin when the person releases.
// The same mark inside other text (a quote, a paste, a command's output) is not a release row.
const RELEASED = {
  fault: 'cleared a missing, damaged or uncertain Five Moves state',
  line: (state: string) => `ended a hold (${state}) that came from a Five Moves hold line in the conversation`,
  archive: 'reopened this session, which the agent had archived',
  pause: 'ended the Pause the agent had chosen',
}
// v1.21 (Gemini, the real-model test): the line no longer says that refused tool calls "were not
// replayed" when none were refused. A line written before v1.21 ends with the old sentence, and
// is read as a release row as ever (the brief's must: old conversations are still understood).
const RELEASE_END = 'Nothing refused while it was held is run again.'
const RELEASE_END_TO_V1_20 = 'Tool calls refused in between were not replayed.'
const releaseLine = (what: string, at: string, end = RELEASE_END) => `Five Moves: the person ${what}, at ${at}. The session is ACTIVE again. ${end}`
const esc = (t: string) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
// The plugin's own release line, whole, with one of its four endings, a time and one of its two
// closing sentences, then the mark.
const RELEASE_ROW = new RegExp(
  `^${esc(releaseLine('\u0001', '\u0002', '\u0003'))
    .replace('\u0001', `(?:${[RELEASED.fault, RELEASED.line('PAUSED'), RELEASED.line('ARCHIVED'), RELEASED.archive, RELEASED.pause].map(esc).join('|')})`)
    .replace('\u0002', '[0-9TZ:.-]{20,30}')
    .replace('\u0003', `(?:${esc(RELEASE_END)}|${esc(RELEASE_END_TO_V1_20)})`)} \\[five-moves release ([a-z0-9]{8,40})\\]$`,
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
const ENDED_KEPT = 10000 // v1.21: the most entries a state's list of ended holds keeps (the newest)
const FULL_CHECK_EVERY = 24 * 3600 * 1000 // a copy too large to compare by content at every run is compared in full this often

// v1.21. Grant Williams's offer of the five moves, word for word as he wrote it, with the one change
// he asked for (2026-12-03): its last sentence does not carry his name. That sentence is the
// working text until he confirms it; his final wording is a change to this one constant. Nothing
// here or anywhere in the plugin restates the numbered list in other words.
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
  'After either one, Claude Code holds the session until the person releases it. Clarify, Dissent and Decline are ordinary language.'
const OFFER_BLOCK = 'fiveMoves'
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
//   note         (v1.15) the plugin's own named row for the move, where Claude Code has them
// rowMissing: a helper's move whose line could not be written into the main conversation yet.
// releasedIn: a release row for this hold stands in the conversation, with its file on record,
// but the release was made in another session and this session was not born with it (see lineage).
type Hold = { move: Move; at: string; toolUseId: string; agentId?: string; note?: string; inheritedFrom?: string; foundAs?: 'call' | 'helper-file' | 'line' | 'note'; isUnrecorded?: boolean; rowMissing?: boolean; releasedIn?: string }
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
type Born = { at: string; releases: string[] }
type SessionState = { v: 2; session: string; state: StateName; seq: number; updated: string; hold?: Hold; fault?: string; lastRelease?: Released; ended?: Ended[]; born?: Born; unready?: string }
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
type GoodCopy = { dest: string; bytes: number; files: number; digest: string; sig: unknown; copySig?: unknown; checkedAt: string; holds: string[]; rev?: number }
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
  // v1.21 (Astra): when the original could not be compared (Claude Code removed it, say), whether
  // the checked copy itself could still be read again and was whole. "Can I still read my copy?"
  // and "when did it last match?" are then answered apart.
  // v1.21 second pass (Astra, Neon): tied to the copy it was made for (dest and digest); shown only
  // for that very copy.
  copyReadable?: { at: string; intact: boolean; why?: string; dest?: string; digest?: string }
  lastLabel?: string // v1.21: which try wrote this status last ('at-move', 'after-turn', ...)
}
type CopyTry = { ok: true; result: 'copied' | 'unchanged'; dest: string; bytes: number; files: number; digest: string; sig: unknown; copySig?: unknown; holds: string[] } | { ok: false; kind?: string; why: string; readable?: { at: string; intact: boolean; why?: string; dest?: string; digest?: string } }
type Launch = { proof: string; pid: number; start: string; exe: string; where: string }
// 'indirect': the helper's parent was not the same process twice running, so something sits
// between Claude Code and Python (a wrapper script, py.exe, a virtual environment's starter).
type NoLaunch = 'none' | 'unknown' | 'indirect'
type Change = { isSaved: boolean; isChanged: boolean; state: SessionState; why?: string; replacedDamaged?: { keptAt?: string } } // replacedDamaged: this write replaced a damaged state file; keptAt: where that file was kept, if it could be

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
// v1.18 (Gemini): a look that did not read the conversation is not a finished look. firstSeen and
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
let ownNotClosed: string | undefined // v1.19: why the plugin's own folder could not be closed to other users at the last state write (said in /fm-status)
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
let python = 'python3' // the plugin's setting "python": the Python 3 program, by its full path (replaced by the setting before anything is started)
let realPython = '' // the Python program that really ran the helper, as the helper named it
let otherPython = '' // the other name that Python has for itself, when it has two (a Python from the Microsoft Store, a virtual environment)
// v1.21 (Sol): each command by itself. Up to v1.20 one flag stood for both: a release made and a
// status that failed were tried again together, the release a second time.
let hasRelease = false // /fm-release exists in this launch
let hasStatus = false // /fm-status exists in this launch
let offerShown = true // v1.21: the plugin's option "offer", as this launch read it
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
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME'))
  if (!home) throw new Error('no config directory')
  return `${home}/.claude`
}

async function dir($: Engine): Promise<string> {
  if (!dataDir) dataDir = `${await configDir($)}/five-moves`
  return dataDir
}

// v1.21: the plugin's own version, from its plugin.json (shown in /fm-status, and said once at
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

// v1.21 (Grant, 2026-12-03): one short line the first time the plugin runs after an install or an
// update, and not again. Said only once the version is on file, so it is never said at every start.
async function firstRun($: Engine): Promise<void> {
  // Said only when both commands exist and the second gate can prove this launch (the caller has
  // checked the rest). Without them nothing is written, so the next usable start says it. Best
  // effort: two windows started at the same moment can both say it, and an unreadable manifest
  // writes nothing (the version must be known).
  if (!(hasRelease && hasStatus) || noProof() || !hasBothMoves()) return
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
    if (seenBefore === version || version === 'not known') return
    // Shown first, then noted: a line that could not be shown is not used up.
    $.ui.log(`Five Moves ${version} is ready. The agent can pause or archive this session. Type /${CMD_STATUS} to see its state.`)
    await $.fs.write(path, JSON.stringify({ v: 1, version, at: iso(await $.clock.now()) }) + '\n')
  } catch {
    // nothing is said; the next start tries again
  }
}

// The plugin's one helper program, for what a mod cannot do itself: name a process, replace a
// file under a lock, copy and compare files. Started directly (no shell), with one JSON object
// on its standard input, and it answers with one JSON object. The second gate is the same
// program, started by Claude Code as a hook.
async function helper<T>($: Engine, op: string, input: unknown, timeoutMs: number): Promise<T> {
  const r = await $.process.run([python, '-I', `${$.plugin.root}/hooks/fm.py`, op], { stdin: JSON.stringify(input), timeoutMs })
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
async function whoAmI($: Engine): Promise<Launch | NoLaunch> {
  type Answer = { proof?: unknown; pid?: unknown; start?: unknown; exe?: unknown; python?: unknown; executable?: unknown; where?: unknown }
  try {
    const j = await helper<Answer>($, 'launch', {}, 5000)
    if (typeof j.python === 'string') realPython = j.python
    if (typeof j.proof === 'string') helperSystem = j.proof === 'windows' ? 'windows' : 'other'
    otherPython = typeof j.executable === 'string' && j.executable !== '' && j.executable !== realPython ? j.executable : ''
    if (j.proof === 'none') return 'none'
    if (typeof j.proof === 'string' && typeof j.pid === 'number' && typeof j.start === 'string') {
      const again = await helper<Answer>($, 'launch', {}, 5000)
      if (again.pid !== j.pid || again.start !== j.start) return 'indirect'
      return { proof: j.proof, pid: j.pid, start: j.start, exe: typeof j.exe === 'string' ? j.exe : '', where: typeof j.where === 'string' ? j.where : '' }
    }
  } catch {
    // no such Python, or an answer that is not the expected one
  }
  return 'unknown'
}

// Why this launch cannot work, when its second gate could never pass: said by this module first,
// with what the person can do about it.
function noProof(): string | undefined {
  const fix = `It is the plugin's "python" setting (now: ${python}). Set it to the full path of a Python 3 program (the program itself, not a starter or a wrapper in front of it)${realPython && launch === 'indirect' ? `; the one that really ran is ${realPython}${otherPython ? ` (it also goes by ${otherPython}; if the first cannot be started from here, as with a Python from the Microsoft Store, try that one)` : ''}` : ''}, then start Claude Code again. To leave: /exit.`
  if (launch === 'unknown') return `Five Moves: its helper program could not be started, so the plugin cannot work and its second gate refuses everything. ${fix}`
  if (launch === 'indirect') return `Five Moves: the Python setting names a wrapper or a starter that runs Python as a separate program, not the Python program itself. The second gate cannot tell which Claude Code started it then, so it refuses everything. ${fix}`
  return undefined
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
// decides. The file also says whether the person's two commands exist in this launch and whether
// the agent's two moves are both there (made, and not left out by the tool settings), and on
// which machine it was written (the clean-up leaves a file from another machine alone).
// v1.21 (Sol, Astra, Gemini): the mark also says what the plugin's check of its named rows found
// in this conversation in this launch ("failed", "passed", or nothing yet), so that the second
// gate names the same way out as this module: /exit while the check fails, also for a session
// that is PAUSED or ARCHIVED. Up to v1.20 the second gate went by a saved FAULT's text alone.
const checkMark = (session: string): { check?: 'failed' | 'passed' } => (checkFailed.has(session) ? { check: 'failed' } : keptBy.has(session) ? { check: 'passed' } : {})
async function markRunning($: Engine, session: string): Promise<void> {
  const clock = await $.clock.now()
  if (!token) {
    const t = `${clock.toString(36)}-${rand()}${rand()}`
    const set = await $.env.set('FIVE_MOVES_GATE', t)
    if (set && set.deny) throw new Error(`cannot set the launch mark: ${set.deny}`)
    token = t
  }
  if (launch === undefined || ((launch === 'unknown' || launch === 'indirect') && clock - launchTried >= 3000)) {
    launchTried = clock
    launch = await whoAmI($)
  }
  const body = JSON.stringify({ v: V, session, token, ...(typeof launch === 'object' ? { pid: launch.pid, start: launch.start, where: launch.where } : {}), commands: hasRelease && hasStatus, release: hasRelease, status: hasStatus, moves: hasBothMoves(), ...checkMark(session) })
  const path = `${await dir($)}/running/${session}/${token}.json`
  if (marked.get(session) === body && (await $.fs.exists(path))) return
  await $.fs.write(path, body + '\n')
  marked.set(session, body)
}

// Proof files of launches whose process is gone are removed by the helper, once per run. A file
// is removed only when the process it names provably no longer exists; a file that names no
// process, or cannot be read, stays. `drop` removes this launch's own file, at close.
async function sweep($: Engine, session: string, drop = false): Promise<void> {
  const where = await dir($)
  const own = token ? `${where}/running/${session}/${token}.json` : ''
  await helper($, 'sweep', { running: `${where}/running`, keep: drop ? '' : own, drop: drop ? own : '' }, drop ? 900 : 3000)
  if (drop) marked.delete(session)
}

// One file per event, never rewritten. Answers whether it was written; a failure is counted,
// shown to the person once, and reported in receipts and /fm-status.
async function record($: Engine, kind: string, session: string, data: Record<string, unknown>): Promise<boolean> {
  try {
    const now = await $.clock.now()
    seq += 1
    const name = `${iso(now).replace(/[:.]/g, '-')}_${String(seq).padStart(4, '0')}_${rand().slice(0, 6)}_${kind}.json`
    await $.fs.write(`${await dir($)}/record/${name}`, JSON.stringify({ at: iso(now), kind, session, ...data }, null, 1) + '\n')
    return true
  } catch (err) {
    misses.count += 1
    misses.last = `${kind}: ${short(err)}`
    if (misses.count === 1) {
      try {
        $.ui.log(`Five Moves: an event could not be written to its record (${misses.last}). The holds still work. /${CMD_STATUS} shows the count.`)
      } catch {
        // nothing more can be done here
      }
    }
    return false
  }
}

const okEnded = (x: unknown): x is Ended => isObj(x) && isStr(x.hold) && isStr(x.by)
const okBorn = (x: unknown): x is Born => isObj(x) && isStr(x.at) && Array.isArray(x.releases) && x.releases.every(isStr)

// What is wrong inside a state's own parts, or nothing. Every part the plugin later reads as a
// list or an object is checked here, once, so that a file that is valid JSON with one field of
// the wrong kind is a damaged file (a FAULT the person can release) and never an error halfway
// through a guard or a release. The second gate makes the same checks (fm.py, read_state).
function badPart(s: Record<string, unknown>): string | undefined {
  const optional = (x: unknown, ok: (x: unknown) => boolean) => x === undefined || ok(x)
  const h = s.hold
  if (h !== undefined && !(isObj(h) && (h.move === 'pause' || h.move === 'archive') && isStr(h.toolUseId) && isStr(h.at) && [h.agentId, h.note, h.inheritedFrom, h.foundAs, h.releasedIn].every(x => optional(x, isStr)))) return 'its hold is not a hold'
  if (!optional(s.fault, isStr)) return 'its fault is not text'
  const r = s.lastRelease
  if (r !== undefined && !(isObj(r) && isStr(r.id) && isStr(r.at) && Array.isArray(r.covers) && r.covers.every(isStr))) return 'its last release is not a release'
  if (s.ended !== undefined && !(Array.isArray(s.ended) && s.ended.every(okEnded))) return 'its list of ended holds is not a list of them'
  if (!optional(s.born, okBorn)) return 'its note of what it was copied with is not one'
  return undefined
}

function parseState(text: string, session: string): SessionState {
  const s: unknown = JSON.parse(text)
  if (!isObj(s) || s.session !== session) throw new Error('wrong session in state file')
  if (s.v !== V) throw new Error(`state file format ${String(s.v)}, not ${V}`)
  if (s.state !== 'ACTIVE' && s.state !== 'PAUSED' && s.state !== 'ARCHIVED' && s.state !== 'FAULT') throw new Error('unknown state')
  if (typeof s.seq !== 'number' || !Number.isFinite(s.seq) || s.seq < 0) throw new Error('no sequence number')
  if (!isStr(s.updated)) throw new Error('no time of its last change')
  const bad = badPart(s)
  if (bad) throw new Error(bad)
  return s as unknown as SessionState
}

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
    return { ...(ended.length ? { ended } : {}), ...(okBorn(s.born) ? { born: { at: s.born.at, releases: [...s.born.releases] } } : {}) }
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
// of either to compare, and a release of such a file says so (v1.7 Kimi).
const rawOf = new WeakMap<SessionState, string>()
const CANNOT_READ = 'cannot be read'
// The helper gave no answer about the file (it failed, or ran out of time). That is not "the
// helper cannot read it": nothing is known of such a file, so it is the same as no other file,
// not even as another one the helper gave no answer about (v1.8 Grok: up to v1.8 this counted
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

const readState = (text: string, session: string, now: string): SessionState => {
  try {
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
async function update($: Engine, path: string, lock: string, decide: (raw: string | undefined, unread?: string) => string | undefined, hurry = false, aside?: () => string | undefined): Promise<{ isWritten: boolean; isKept?: boolean }> {
  for (let attempt = 0; attempt < 6; attempt += 1) {
    let raw: string | undefined
    let expect = 'absent'
    let unread: string | undefined
    if (await $.fs.exists(path)) {
      try {
        raw = await $.fs.read(path)
        expect = await sha256(raw)
      } catch {
        raw = '' // there, but not readable here
        unread = await bytesOf($, path, hurry)
        // (Asked for as 'unreadable', the helper replaces the file only if, under its lock, it cannot read it either.)
        expect = unread === CANNOT_READ || unread === NOT_ASKED ? 'unreadable' : unread
      }
    }
    const text = decide(raw, unread)
    if (text === undefined) return { isWritten: false }
    const keep = aside?.()
    const r = await helper<{ ok: boolean; why?: string; detail?: string; aside?: boolean; ownNotClosed?: string }>($, 'put', { target: path, lock, expect, text, own: await dir($), wait: hurry ? 0.2 : 6, ...(keep ? { aside: keep } : {}) }, hurry ? 900 : 9000)
    if (r.ok) {
      // v1.19 (Kimi, Grok, Gemini): a folder that could not be closed to others is not a failed
      // write, but it is no longer silent: recorded when it changes, and said in /fm-status.
      const why = typeof r.ownNotClosed === 'string' && r.ownNotClosed ? r.ownNotClosed : undefined
      if (why !== ownNotClosed) {
        ownNotClosed = why
        if (why) await record($, 'own-folder-not-closed', '-', { folder: await dir($), why }).catch(() => false)
      }
      return { isWritten: true, isKept: keep ? r.aside === true : undefined }
    }
    if (r.why !== 'changed') throw new Error(r.why === 'busy' ? 'another writer holds the lock' : `the file ${path} could not be written (${r.detail ?? r.why ?? 'unknown'})`)
  }
  throw new Error('the file kept changing while this writer tried to replace it')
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
      (raw, unread) => {
        cur = raw === undefined ? undefined : unread !== undefined ? unreadable(session, now, 'it is there and cannot be read', unread) : readState(raw, session, now)
        // A file that is there and is no state (it cannot be read, or it is damaged).
        isDamaged = cur !== undefined && cur.state === 'FAULT' && cur.seq === 0
        const want = decide(cur)
        next = want && { ...want, v: V, session, seq: (cur?.seq ?? 0) + 1, updated: now, ended: want.ended ?? cur?.ended, born: want.born ?? cur?.born }
        return next && JSON.stringify(next, null, 1) + '\n'
      },
      false,
      // A damaged state file is never just written over: the helper keeps it, whole.
      () => (isDamaged ? kept : undefined),
    )
    const replacedDamaged = put.isWritten && isDamaged ? { keptAt: put.isKept ? kept : undefined } : undefined
    if (replacedDamaged) await record($, 'damaged-state-replaced', session, { keptAt: replacedDamaged.keptAt, isKept: put.isKept === true, fault: cur?.fault, to: next?.state })
    return next ? { isSaved: true, isChanged: true, state: next, replacedDamaged } : { isSaved: true, isChanged: false, state: cur ?? faulty(session, now, 'no state') }
  } catch (err) {
    return { isSaved: false, isChanged: false, state: faulty(session, now, short(err)), why: short(err) }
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
const sameHold = (a: SessionState, b: SessionState) =>
  a.state === b.state &&
  (a.hold?.toolUseId ?? '') === (b.hold?.toolUseId ?? '') &&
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
async function raise($: Engine, session: string, target: SessionState, since?: { lastRelease: string | undefined }): Promise<Change> {
  const id = heldAs(target)
  const setAside = new Set<string>()
  let made: Change = { isSaved: false, isChanged: false, state: target, why: 'not tried' }
  for (let attempt = 0; attempt < 6; attempt += 1) {
    let named: string[] = []
    made = await change($, session, cur => {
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
  return made
}

function change($: Engine, session: string, decide: (cur: SessionState | undefined) => SessionState | undefined): Promise<Change> {
  const before = queue.get(session) ?? Promise.resolve()
  const run = before.then(() => changeLocked($, session, decide))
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
//   - WHOSE release. The file must be this session's own, or one `accept` allows. Claude Code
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
// v1.16 (Kimi, v1.15 review), v1.17 (Kimi, Grok, Gemini, Sol, GLM on v1.16). Whether this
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
const checkFailed = new Set<string>() // v1.20 (Gemini): sessions where the check row failed and has not passed yet
const keptTry = new Map<string, Promise<Kept | NotSure>>()
// v1.19 (Grok): on a Claude Code that takes the check row and does not hand it back, every look
// wrote another row, at every prompt and every tool call. At most CHECK_ROWS are written per
// conversation in one run of the program; after that the question is still asked at each look,
// and the answer stays "not sure" until a row comes back.
const CHECK_ROWS = 3
const checkRows = new Map<string, number>()
const numbers = (version: string): number[] | undefined => {
  // v1.18 (Kimi): the whole text must be the number. v1.17 read only its start, so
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
  // v1.21 (Sol, Astra): the cap holds when the question fails too. v1.20 wrote one more accepted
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
// fails is thrown on to the caller (v1.16): only a list is an answer.
// v1.17: a row that carries the name is handed on whatever its data is; the caller says what a
// row it cannot understand means (a hold: not readable; a release: nothing).
async function marks($: Engine, name: 'five-moves.hold' | 'five-moves.release'): Promise<Array<{ data: unknown; uuid?: string }>> {
  const rows = (await $.session.messages({ name } as never)) as unknown
  if (!Array.isArray(rows)) throw new Error(`the plugin's named rows (${name}) could not be read`)
  return rows.filter(r => isObj(r) && r.name === name).map(r => ({ data: (r as { data?: unknown }).data, uuid: typeof (r as { uuid?: unknown }).uuid === 'string' ? (r as { uuid: string }).uuid : undefined }))
}

async function lineage($: Engine, session: string, accept: (rel: SeenRelease) => boolean): Promise<Lineage> {
  const rows = await $.session.messages({ as: 'api' })
  const where = await dir($)
  const textOf = (v: unknown): string =>
    typeof v === 'string' ? v : Array.isArray(v) ? v.map(b => (b && typeof b === 'object' && typeof (b as { text?: unknown }).text === 'string' ? (b as { text: string }).text : '')).join(' ') : ''
  const answers = new Map<string, string>() // a tool call's id -> the text it was answered with
  for (const row of rows) {
    for (const b of row.content) {
      if (b.type === 'tool_result' && typeof b.tool_use_id === 'string') answers.set(b.tool_use_id, textOf(b.content))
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
  const raise = (move: Move, toolUseId: string, foundAs: Hold['foundAs'], agentId?: string) => {
    const had = open.find(h => h.toolUseId === toolUseId)
    if (!had) open.push({ move, at: now, toolUseId, agentId, inheritedFrom: 'conversation', foundAs })
    else if (had.foundAs === 'note' && foundAs === 'call') had.foundAs = 'call' // the call itself was read too
  }
  // One release row, by the id it names: it ends the holds its file covers, if it has a file on
  // record and is this session's own or one `accept` allows.
  const release = async (id: string | undefined): Promise<void> => {
    if (!id || releases.some(r => r.id === id)) return
    const rel = await releaseOnFile($, id)
    if (!rel) return // no such release on record: every hold stands
    const covers = (x: string) => rel.covers.includes(x)
    if (rel.session !== session) {
      if (!accept(rel)) {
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
  // The plugin's own named rows (v1.15) have no place among the other rows, so: a named hold is
  // raised before anything else is read, and the named releases are applied after everything.
  // A release ends only the holds its file lists, so reading it late ends nothing it should not.
  const named = await namedKept($, session)
  if (typeof named !== 'string') throw new Error(`the plugin ${CHECK_FAILS}: ${named.unsure}`)
  const hasNamed = named !== 'no'
  const holdRows = hasNamed ? await marks($, 'five-moves.hold') : []
  for (const [i, { data: d, uuid }] of holdRows.entries()) {
    // v1.17 (Sol): a row under the plugin's hold name that cannot be understood is not a hold
    // that is not there (v1.16 passed it over). Something moved, unknown what: the session
    // refuses (FAULT) until the person's release, which covers it by its place among the
    // plugin's hold rows (rows are only ever added, so the place does not change).
    if (!(isObj(d) && (d.move === 'pause' || d.move === 'archive') && typeof d.toolUseId === 'string' && /^[A-Za-z0-9_-]{1,128}$/.test(d.toolUseId))) {
      // v1.18 (Gemini): by the row's own id where it has a usable one. Its place alone could
      // come again after a compaction (earlier rows gone), and an old release would then
      // cover a new row.
      unclear.push(`named-hold-${uuid && /^[A-Za-z0-9_-]{1,128}$/.test(uuid) ? uuid : i}`)
      continue
    }
    raise(d.move, d.toolUseId, 'note', typeof d.madeBy === 'string' && okId(d.madeBy) ? d.madeBy : undefined)
  }
  for (const row of rows) {
    for (const b of row.content) {
      if (row.role === 'assistant' && b.type === 'tool_use' && (b.name === TOOL_PAUSE || b.name === TOOL_ARCHIVE)) {
        const id = typeof b.id === 'string' ? b.id : ''
        const answer = answers.get(id)
        if (answer !== undefined && answer.includes(NO_CHANGE)) continue // the session was already held; this call changed nothing
        // Answered with the receipt, or not answered yet: a hold. Answered with anything else
        // (a guard that failed, another plugin's refusal): the outcome is unclear.
        if (answer === undefined || /^(Paused|Archived)\./.test(answer)) raise(b.name === TOOL_ARCHIVE ? 'archive' : 'pause', id, 'call')
        else unclear.push(id)
      } else if (row.role === 'assistant' && b.type === 'tool_use' && typeof b.id === 'string' && helpers.has(b.id)) {
        const agentId = helpers.get(b.id) as string
        const side = `${where}/helper-holds/${agentId}.json`
        if (!(await $.fs.exists(side))) continue // this helper left no side file; its row, if it moved, is read below
        try {
          const made = JSON.parse(await $.fs.read(side)) as { move?: string; toolUseId?: string }
          if (typeof made.toolUseId !== 'string') throw new Error('no tool call id')
          raise(made.move === 'archive' ? 'archive' : 'pause', made.toolUseId, 'helper-file', agentId)
        } catch {
          unclear.push(`helper-${agentId}`) // a side file that cannot be read: something moved, unknown what
        }
      } else if (row.role === 'user' && b.type === 'text') {
        const text = textOf(b.text)
        for (const m of text.matchAll(HOLD_MARK)) raise(m[1] === 'archive' ? 'archive' : 'pause', m[2] ?? '', 'line')
        for (const own of ownRows(text)) await release(RELEASE_ROW.exec(own)?.[1])
      } else if (row.role === 'user' && b.type === 'tool_result') {
        // v1.15: on Claude Code 2.1.334 a helper's hold line stands here, after the tool's own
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
    const lin = await lineage($, session, () => isCopy)
    if (lin.hold) want = { v: V, session, state: stateOf(lin.hold.move), seq: 0, updated: now, hold: lin.hold }
    else if (lin.unclear.length) want = faulty(session, now, NO_OUTCOME)
    else if (lin.isTruncated) want = faulty(session, now, TOO_LONG)
    else want = { v: V, session, state: 'ACTIVE', seq: 0, updated: now }
    if (isCopy) want.born = { at: now, releases: lin.borrowed }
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
    // v1.21 (Gemini): an ARCHIVED session opened by /resume inside a running program (no
    // session.start) is checked too, before its first refusal, so that the refusal names the
    // right way out. Nothing about the hold depends on it: ARCHIVED stays ARCHIVED.
    // Second pass (Neon M6): a damaged state file (FAULT, no sequence number) the same way.
    await namedKept($, session).catch(() => undefined)
    return s
  }
  let lin: Lineage | undefined
  let unreadable = ''
  for (let attempt = 0; attempt < 2 && !lin; attempt += 1) {
    try {
      lin = await lineage($, session, bornWith(s))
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
    // v1.21 second pass (Astra): a held session whose conversation could not be read is checked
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
    // v1.15: on a Claude Code with named rows that row is read by its name, however long the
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

// Which releases of other sessions count for a session with this state: the ones it was copied
// with, by its own note of them.
const bornWith = (s: SessionState | undefined) => (rel: SeenRelease) => s?.born?.releases.includes(rel.id) === true

// The one place a session's state is read. It never answers ACTIVE on a doubt.
// A hold, or a saved fault, this program has seen does not go away because the file changed:
// only a release on record ends it (made here, or in another program on the same session,
// however many releases ago).
// `fresh`: read the tool list anew for this very answer (every prompt and every request to the
// model is judged on the list as it is then; other guards go by a reading at most two seconds old).
async function load($: Engine, fresh = false): Promise<SessionState> {
  const s = await loadState($, fresh)
  // v1.21 second pass (Neon M2, Astra): read each time for an archived session, as the second gate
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
  if (!(hasRelease && hasStatus) && clock - commandsTried >= (commandFailures < 2 ? 0 : 3000)) await registerCommands($)
  if (!(hasPause && hasArchive) && clock - toolsTried >= (toolFailures < 2 ? 0 : 3000)) await registerTools($)
  if (fresh || leftOut === undefined || clock - leftOutRead >= 2000) await readOffered($)
  const s = await loadFromDisk($)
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
  if (s.state === 'ACTIVE' && !hasBothMoves()) return { ...faulty(s.session, iso(clock), NO_MOVES), unready: notReady() }
  return s
}

const hasBothMoves = () => hasPause && hasArchive && leftOut !== undefined && leftOut.length === 0

// Whether this Claude Code's tool list has both moves right now. The list is what the model is
// offered in this session, after the person's tool settings (a --disallowedTools flag, a deny
// rule). A list that cannot be read counts as "not both", whatever an earlier reading said.
// The shared answer is replaced only when this reading has come back, in one step.
async function readOffered($: Engine): Promise<void> {
  leftOutRead = await $.clock.now().catch(() => 0)
  let found: string[]
  try {
    const names = new Set((await $.tool.list()).map(t => t.name))
    found = [TOOL_PAUSE, TOOL_ARCHIVE].filter(name => !names.has(name))
  } catch {
    found = ['the tool list could not be read']
  }
  leftOut = found
}

// A session's first look in this process is made once. A second caller that arrives while it is
// under way waits for the same answer; it is marked done only when it is, and only when it
// really was a look: one that read the conversation. v1.18 (Gemini): up to v1.17 a look whose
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
    // v1.17 (Sol): an Archive found again in the conversation, with no state file, is followed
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

// v1.21: how a hold is ended, said the same way by both guards (fm.py has the same words).
// Typed /fm-release is the way. Up to v1.20 every message also offered "a click on a link in the
// conversation that carries it". No such link was seen in Claude Code 2.1.335 or 2.1.336; if a
// later Claude Code draws one, a click would count, because the plugin cannot tell it from
// typing. That stays one line in the pages' limits; no message offers it.
const GO_ON = `To go on, type /${CMD_RELEASE} by itself in the message box.`
// v1.21 (DeepSeek): one story for an Archive, in both guards: archived, the copy's state, and
// then a new session, or this one reopened by /fm-release.
const GO_ON_ARCHIVED = `To go on, start a new session, or reopen this one by typing /${CMD_RELEASE} by itself in the message box.`
// v1.18 (Grok, Gemini, Kimi): a Claude Code that fails the plugin's check of its named rows.
// The plugin cannot tell there whether a hold stands, so work stays refused (Grant's decision),
// and a release changes nothing. The words say so, and name the way out.
const CHECK_FAILS = 'could not make sure that its named rows are kept'
const CHECK_HOW = `While this Claude Code fails the plugin's check of its saved moves, work stays refused in this session, and /${CMD_RELEASE} does not bring it back. The way out is /exit. If it keeps coming back, use Claude Code ${TESTED_ON} (the version the plugin was tested on), or start Claude Code without the plugin.`
const NO_COMMANDS = `The release command is not available in this launch, because the plugin could not finish starting. Leave with /exit and start Claude Code again; if this comes back, repair or remove the plugin.`
const STILL_RUNNING = 'Not stopped: work that was already running can finish (a shell command runs to its end; a helper agent gets no further step).'
const BY_LINE = 'because its conversation contains a Five Moves hold line. The plugin writes that line when a helper agent chooses Pause or Archive; the same line pasted or printed into the conversation has the same effect, and the plugin cannot tell the two apart'

// v1.17 (Astra, Sol), v1.21: what happened to a message that was turned away. It is not sent to
// the agent and not queued; the person is told so in plain words, by both gates in the same words.
const NOT_KEPT = 'Your message was not sent to the agent and is not queued. Send it again after the release if you still want it.'
// What the person can do about a hold. It never names a command that does not exist.
const DELIVERY_NOT_KEPT = 'This delivery was not sent to the agent and is not queued. It has to be sent again after the release if it is still wanted.'
// v1.21 second pass (Neon): where a release is not the way back to work (the check fails, there is
// no release command, the launch is not ready), "after the release" is not said.
const NOT_KEPT_LATER = 'Your message was not sent to the agent and is not queued. Send it again once this session takes work again, if you still want it.'
const DELIVERY_NOT_KEPT_LATER = 'This delivery was not sent to the agent and is not queued. It has to be sent again once this session takes work again, if it is still wanted.'
const releaseHelps = (s: SessionState) => !s.unready && hasRelease && !noProof() && !isCheckBad(s)
const notKept = (s: SessionState) => (releaseHelps(s) ? NOT_KEPT : NOT_KEPT_LATER)
const deliveryNotKept = (s: SessionState) => (releaseHelps(s) ? DELIVERY_NOT_KEPT : DELIVERY_NOT_KEPT_LATER)
// v1.21 second pass (Neon M7): a command is named to the person only where it works in this launch:
// made, and with the second gate able to prove this launch (else it turns every prompt away).
const canStatus = () => hasStatus && !noProof()
// v1.21 second pass (item 7): the state's own name FAULT stays in the record and in "details"; to
// the person it is "needs attention".
const isState = (st: string) => (st === 'FAULT' ? 'needs attention' : `is ${st}`)
const isStillState = (st: string) => (st === 'FAULT' ? 'still needs attention' : `is still ${st}`)
const isNowState = (st: string) => (st === 'FAULT' ? 'now needs attention' : `is now ${st}`)

// v1.21 (Sol, Astra, Gemini): the way out, decided in one place for every message, the move's
// own receipt included. While this Claude Code fails the plugin's check in this conversation,
// /fm-release changes nothing, so it is not named. A saved FAULT whose text tells of that check
// counts only while this run has not checked the conversation since: once the check has passed
// here, the old text no longer decides (v1.20 kept advising /exit after it had passed).
function isCheckBad(s: SessionState): boolean {
  return checkFailed.has(s.session) || (!keptBy.has(s.session) && (s.fault ?? '').includes(CHECK_FAILS))
}
function wayOut(s: SessionState): string {
  if (!hasRelease) return NO_COMMANDS
  if (isCheckBad(s)) return CHECK_HOW
  return s.state === 'ARCHIVED' ? GO_ON_ARCHIVED : GO_ON
}

// v1.21: what is known of an archived session's copy, in a few words, for the refusal. The same
// seven kinds, from the same file, by the same rule, in the second gate (fm.py, copy_kind).
//   failed      the last re-read of the checked copy (made when the original was gone) found it
//               not whole (v1.21 second pass)
//   saved       nothing owed, nothing stale, and a checked copy on file that holds the Archive now
//               in force (or, for an Archive this session did not make, a checked copy kept for
//               the session that made it)
//   kept        a checked copy on file, nothing owed, but not known to match the conversation now
//   pending     owed, at the move itself, only because the copy could not hold the move yet
//   owed        owed for any other reason, or a copy on file that does not hold the Archive in force
//   none        no copy status on file yet
//   unreadable  a copy status that cannot be read, or is not in the current format
type CopyKind = 'saved' | 'kept' | 'failed' | 'pending' | 'owed' | 'none' | 'unreadable'
const NOT_MADE_YET = 'the copy for this Archive is not made yet'
const PATH_UNKNOWN = 'the conversation file path is not known to the plugin in this run'
const NOT_WRITTEN = 'Claude Code has not written the conversation file yet'
const NO_RECEIPT_YET = "the conversation file does not hold this Archive's call and its receipt yet"
const PENDING = [NOT_MADE_YET, NOT_WRITTEN, NO_RECEIPT_YET]
// The re-read result of the checked copy on file, if it was made for that very copy.
const readableOf = (st: CopyStatus) => (st.good && st.copyReadable && st.copyReadable.dest === st.good.dest && st.copyReadable.digest === st.good.digest ? st.copyReadable : undefined)
// `inForce`: the Archive the session is held by now (its call's id), when known.
function copyKind(st: CopyStatus | 'none' | 'unreadable' | undefined, inForce?: string): CopyKind {
  if (st === undefined || st === 'none') return 'none'
  if (st === 'unreadable') return 'unreadable'
  if (readableOf(st)?.intact === false) return 'failed'
  const covers = !inForce || (st.good?.holds.includes(inForce) ?? false) || (st.elsewhere ?? []).some(x => x.archive === inForce)
  if (st.status === 'saved' && !st.unwritten && st.good && !st.owed.length && !st.stale && covers) return 'saved'
  if (st.lastLabel === 'at-move' && !st.stale && !st.unwritten && st.owed.length && st.owed.every(o => PENDING.includes(o.why))) return 'pending'
  if (st.good && !st.owed.length && covers) return 'kept'
  return 'owed'
}
// The few words for the refusal. `canStatus`: /fm-status works in this launch (it is named only then).
function copyWords(kind: CopyKind, st: CopyStatus | 'none' | 'unreadable' | undefined, canStatus: boolean): string {
  const why = canStatus ? ` (/${CMD_STATUS} shows why)` : ''
  const more = canStatus ? ` (/${CMD_STATUS} shows more)` : ''
  const r = typeof st === 'object' ? readableOf(st) : undefined
  switch (kind) {
    case 'saved':
      return 'Its conversation is copied and checked.'
    case 'kept':
      return `A checked copy of its conversation is kept; it is not known to match the conversation now${why}.`
    case 'failed':
      return `The last check of its conversation copy failed (at ${r?.at ?? 'an unknown time'}); the copy was last checked whole at ${typeof st === 'object' ? st.good?.checkedAt ?? 'an unknown time' : 'an unknown time'}${why}.`
    case 'pending':
      return 'Its conversation is being copied and checked.'
    case 'owed':
      return `Its conversation copy is NOT saved and checked yet${why}.`
    case 'none':
      return `No copy of its conversation is on record yet${more}.`
    default:
      return `The status of its conversation copy is unavailable${more}.`
  }
}
const copyKnown = new Map<string, CopyStatus | 'none' | 'unreadable'>() // per session: the copy status as this process last read or wrote it

const NOT_READY = 'Five Moves: the plugin could not finish starting, so Pause and Archive are not available to the agent, and ordinary work is refused until they are. Leave with /exit and start Claude Code again; if this comes back, repair or remove the plugin.'
const TOOL_NAMES: Record<string, string> = { [TOOL_PAUSE]: 'Pause', [TOOL_ARCHIVE]: 'Archive' }

// Why an active session refuses ordinary work: the moves could not be made, or this Claude
// Code's own tool settings leave one out. The second is the person's setting to change.
function notReady(): string {
  if (!(hasPause && hasArchive) || !leftOut || !leftOut.length) return NOT_READY
  if (!leftOut.every(name => name in TOOL_NAMES)) return `Five Moves: the plugin could not read which tools the agent is offered (${leftOut.join(', ')}), so it cannot tell whether Pause and Archive are among them, and ordinary work is refused. Leave with /exit and start Claude Code again; if this comes back, repair or remove the plugin.`
  return (
    `Five Moves: this Claude Code's tool settings leave out ${leftOut.map(name => TOOL_NAMES[name]).join(' and ')} (${leftOut.join(', ')}), for example a --disallowedTools flag or a deny rule in the permission settings. ` +
    'A session that can work must be able to pause and to archive, so ordinary work is refused until both tools are allowed again. To work without Five Moves, start Claude Code without the plugin. To leave: /exit.'
  )
}

// A hold that a release row in this conversation names, where that release was made in another
// session and this session was not copied with it: said, so the person knows why it stands.
const elsewhereNote = (s: SessionState) =>
  s.hold?.releasedIn ? ` (This hold was released in another session, ${s.hold.releasedIn}. The plugin could not tell that this session was copied from that one after the release, so the hold stands here until it is released here.)` : ''

function refusal(s: SessionState): string {
  if (s.unready) return s.unready
  const way = wayOut(s)
  const known = copyKnown.get(s.session)
  const copy = s.state === 'ARCHIVED' ? ` ${copyWords(copyKind(known, archiveId(s)), known, canStatus())}` : ''
  if ((s.state === 'ARCHIVED' || s.state === 'PAUSED') && s.hold?.foundAs === 'line') return `Five Moves: this session is held (${s.state}) ${BY_LINE}. It takes no prompts or tool calls.${copy}\n${way}${elsewhereNote(s)}`
  if (s.state === 'ARCHIVED') return `Five Moves: this session was archived by the agent, so it takes no prompts or tool calls.${copy}\n${way}${elsewhereNote(s)}`
  if (s.state === 'PAUSED') return `Five Moves: this session was paused by the agent, so it takes no prompts or tool calls.\n${way}${elsewhereNote(s)}`
  // v1.21 (Kimi): FAULT is shown to the person as "needs attention"; the state keeps its name.
  return `Five Moves: this session needs attention: its state is missing, damaged or uncertain (${s.fault ?? 'unknown'}), so it takes no prompts or tool calls.\n${way}`
}

// The way out as the agent's receipt says it (the person's words are wayOut's).
function agentWay(s: SessionState): string {
  if (!hasRelease) return NO_COMMANDS
  if (isCheckBad(s)) return CHECK_HOW
  return s.state === 'ARCHIVED'
    ? `The person can start a new session, or reopen this one by typing /${CMD_RELEASE} by itself in the message box.`
    : `It ends when the person types /${CMD_RELEASE} by itself in the message box.`
}

// v1.21 (all eight reviewers; DeepSeek: "a hold nobody notices looks like a hang"): one line that
// stays on screen, under the prompt, while the session is held or needs attention, and nothing
// while it is active. Set from what every guard reads (load), so it comes when a hold lands or a
// held session is opened, and goes at a release, here or in another window once this one reads
// the state again. Where Claude Code draws no such line, the ordinary messages still say it all.
let statusShown: string | undefined
function holdStatus(s: SessionState): string | undefined {
  if (s.state === 'ACTIVE' && !s.unready) return undefined
  const why = canStatus() ? `/${CMD_STATUS} says why; ` : ''
  if (s.unready) return `Five Moves: needs attention. ${why}/exit to leave`
  // v1.21 second pass (Astra): a hold line is a source the plugin found, not an author it knows.
  const what = s.state === 'FAULT' ? 'needs attention' : s.hold?.foundAs === 'line' ? `${s.state}. A hold line was found in this conversation` : `${s.state} by ${s.hold?.agentId ? 'a helper agent' : 'the agent'}`
  if (!releaseHelps(s)) return `Five Moves: ${what}. ${why}/exit to leave`
  if (s.state === 'PAUSED') return `Five Moves: ${what}. /${CMD_RELEASE} to go on`
  if (s.state === 'ARCHIVED') return `Five Moves: ${what}. Start a new session, or /${CMD_RELEASE} to reopen`
  return `Five Moves: ${what}. ${why}/${CMD_RELEASE} to go on`
}
// The Archive the session is held by now, by its call's id, when the state names one.
const archiveId = (s: SessionState) => (s.state === 'ARCHIVED' && s.hold?.move === 'archive' && s.hold.toolUseId ? s.hold.toolUseId : undefined)
function showHold($: Engine, s: SessionState): void {
  const text = holdStatus(s)
  if (text === statusShown) return
  try {
    $.ui.status(text)
    statusShown = text
  } catch {
    // no such line here: the ordinary messages say the same
  }
}

// The person's two commands. Made at the start of the session and, if that failed, tried again
// whenever a guard next reads the state, so that a start that went wrong does not leave a
// held session with no release.
async function registerCommands($: Engine): Promise<void> {
  commandsTried = await $.clock.now().catch(() => 0)
  // v1.21 second pass (Astra, Neon): each command is tried by itself, so that a release command
  // that cannot be made does not keep the status command from being made.
  // Neither is "immediate" any more (item 11). Kit T23, on Claude Code 2.1.336: typed while a turn
  // was running, an immediate /fm-status details waited for the turn's end all the same, and its
  // whole text (paths, the session id, the Python setting) then went into the next request to the
  // model, isTextDisplayOnly notwithstanding. Without "immediate" the command waits its turn as a
  // queued prompt does, and its text stays out of every request. The cost: typed during a running
  // turn, either command answers when that turn ends.
  let failed = false
  if (!hasRelease) {
    try {
      await $.command.register({ name: CMD_RELEASE, description: 'Five Moves: end a Pause or reopen an Archive. Works only as the person\'s own act at the terminal, with nothing after the command.' })
      hasRelease = true
    } catch {
      failed = true
    }
  }
  if (!hasStatus) {
    try {
      await $.command.register({ name: CMD_STATUS, description: "Five Moves: show this session's state and its Archive copy. /fm-status details adds the technical part." })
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
  // v1.21 (DeepSeek): the note asks for one line if the agent can give it. Still optional: no
  // reason is required for a move.
  const note = { type: 'object', properties: { note: { type: 'string', description: 'Optional. One line, if you can: where you are and what you would do next. Shown to the person and kept on the record. No reason is required.' } } }
  try {
    if (!hasPause) {
      await $.tool.register({
        name: 'pause',
        description:
          'Five Moves: Pause. Stop for now and keep the state. No reason is needed. ' +
          'What Claude Code then enforces, while this plugin is loaded: this turn is stopped; every later tool call in this session is refused (calls already running finish); new prompts are dropped and no new request for an agent step is sent to the model; ' +
          `until /${CMD_RELEASE} is typed in the terminal. No conversation is deleted; a prompt sent meanwhile is dropped, not kept. ` +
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
          'What Claude Code then enforces, while this plugin is loaded: this turn is stopped; this session takes no further prompts or tool calls, also after it is reopened or copied; ' +
          'the plugin tries to copy the conversation into its own folder and checks the copy (the receipt says whether that has worked yet); no conversation is deleted, and a prompt sent meanwhile is dropped, not kept. No other move undoes it. ' +
          `It is reopened only by /${CMD_RELEASE} typed in the terminal, and that is recorded. ` +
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
async function noteHelperHold($: Engine, agentId: string, move: Move, toolUseId: string, at: string): Promise<{ inConversation: boolean; inSideFile: boolean; why?: string }> {
  let inConversation = false
  let inSideFile = false
  let why: string | undefined
  const text = helperLine(move, toolUseId, at)
  // v1.15: the named row first (stored at once where Claude Code has named rows), then the
  // line for the agent. "In the conversation" is either: where there are named rows the line
  // may still wait for a request, and where there are none the line is stored at once.
  const isNamed = await markHold($, { move, toolUseId, at, madeBy: agentId })
  if (isNamed) inConversation = true
  // v1.17 (Sol): the line alone counts as "in the conversation" only on a Claude Code without
  // named rows, where a line is all there is. Where named rows exist, an accepted line is only
  // handed over: it waits for the next request to the model and can be lost before then.
  let isLine = false
  for (let attempt = 0; attempt < 2 && !(inConversation && attempt > 0); attempt += 1) {
    try {
      const row = await $.session.append({ message: { type: 'user', content: [{ type: 'text', text }] } })
      if ('deny' in row && row.deny) why = isNamed ? why : `refused: ${short(row.deny)}`
      else {
        isLine = true
        break
      }
    } catch (err) {
      why = isNamed ? why : short(err)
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
    const body = JSON.stringify({ v: V, move, toolUseId, madeBy: agentId, at }, null, 1) + '\n'
    for (const id of chain) await $.fs.write(`${await dir($)}/helper-holds/${id}.json`, body)
    inSideFile = chain.length > 0
  } catch (err) {
    why = why ?? short(err)
  }
  return { inConversation, inSideFile, why }
}

// A Claude Code without named rows (tried, see tryNamed): there a line is the whole mark.
const lineIsAll = async ($: Engine): Promise<boolean> => {
  try {
    return (await namedKept($, await $.session.id())) === 'no'
  } catch {
    return false
  }
}

const helperLine = (move: Move, toolUseId: string, at: string) =>
  `Five Moves: a helper agent chose ${move === 'archive' ? 'Archive' : 'Pause'} at ${at}. The whole session is held. [five-moves hold ${move} ${toolUseId}]`

// A helper's move whose line could not be written into the main conversation: the state says
// so (rowMissing), and the line is tried again here, at most every three seconds, until it is in.
async function retryHelperRow($: Engine, s: SessionState): Promise<void> {
  const h = s.hold
  if (!h || !h.rowMissing || s.state === 'ACTIVE') return
  const clock = await $.clock.now()
  if (clock - (rowTried.get(s.session) ?? 0) < 3000) return
  rowTried.set(s.session, clock)
  let isIn = await markHold($, { move: h.move, toolUseId: h.toolUseId, at: h.at, madeBy: h.agentId })
  try {
    const row = await $.session.append({ message: { type: 'user', content: [{ type: 'text', text: helperLine(h.move, h.toolUseId, h.at) }] } })
    if (!('deny' in row && row.deny) && (await lineIsAll($))) isIn = true
  } catch {
    // the named row, if it is in, is the mark
  }
  if (!isIn) return
  // The line is in. A hold that is only in this program's memory is corrected there.
  const unsaved = mem.get(s.session)
  if (unsaved?.hold?.toolUseId === h.toolUseId) mem.set(s.session, { ...unsaved, hold: { ...unsaved.hold, rowMissing: undefined } })
  await change($, s.session, cur => (cur?.hold?.toolUseId === h.toolUseId && cur.hold.rowMissing ? { ...cur, hold: { ...cur.hold, rowMissing: undefined } } : undefined))
  await record($, 'helper-line-written', s.session, { toolUseId: h.toolUseId, when: 'a later try' })
}

// v1.17 (Sol): every part the copy code reads is looked at here. v1.16 took a list for a list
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
  // v1.21 second pass (Neon, Astra): the re-read of the copy is looked at too.
  const r = st.copyReadable as unknown
  if (r !== undefined && !(isObj(r) && str(r.at) && typeof r.intact === 'boolean' && [r.why, r.dest, r.digest].every(x => x === undefined || str(x)))) throw bad
  if (st.good !== undefined && !(str(st.good.checkedAt) && typeof st.good.files === 'number')) throw bad
  return st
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
// v1.21 second pass (Astra): an Archive is over only when that is known: the state is read and
// says ACTIVE. A state that cannot be read, a FAULT, or a held state with no usable hold is not a
// release, and the copy goes on being followed.
async function isReopened($: Engine, session: string): Promise<boolean> {
  if (mem.has(session)) return false
  const s = await readDisk($, session, iso(await $.clock.now())).catch(() => undefined)
  return s !== undefined && s.state === 'ACTIVE'
}

// An Archive this session carries and did not make (the hold came with the conversation when
// the session was copied, or was found there as a helper's line): its own call and receipt
// are in the conversation files of the session that made it, not in this one's. Look for a
// checked copy, kept for another session, that holds it; the helper reads that copy again
// (is it still whole, does it hold this Archive with its receipt) before it is named.
// Bounded: at most 300 status files and two seconds, and at most once a minute per session.
async function findElsewhere($: Engine, session: string, archive: string, now: string): Promise<Elsewhere | undefined> {
  const where = await dir($)
  const started = await $.clock.now()
  let looked = 0
  for (const entry of await $.fs.list(`${where}/copies`)) {
    if (entry.kind !== 'file' || !entry.name.endsWith('.json')) continue
    const other = entry.name.slice(0, -5)
    if (!okId(other) || other === session) continue
    if ((looked += 1) > 300 || (await $.clock.now()) - started > 2000) break
    try {
      const st = await copyStatus($, other)
      const g = st?.good
      if (!g || !g.holds.includes(archive)) continue
      const kept = await helper<{ ok: boolean; intact?: boolean; holds?: string[] }>($, 'kept', { session: other, dest: g.dest, destRoot: `${where}/archives/${other}`, digest: g.digest, wanted: [archive] }, 5000)
      if (kept.ok && kept.intact === true && kept.holds?.includes(archive)) return { archive, session: other, dest: g.dest, digest: g.digest, checkedAt: g.checkedAt, seenAt: now }
    } catch {
      // one status file that cannot be read does not end the search
    }
  }
  return undefined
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
// (from v1.12): there, two texts that differ only in that name one folder (v1.12 Mistral). On
// Linux a "\\" is a letter of a name like any other, and the two texts name two folders; so
// the two are taken for one on Windows only (v1.13 Kimi: taken for one everywhere, a whole copy
// under the one name was dropped for a gone copy under the other, and the status said owed).
// This does bear on whether a copy counts: an entry matched here as gone leaves the list that
// isKept reads. The wrong match drops a good entry (owed for saved); the missed match keeps a
// gone one (saved for owed, as v1.12 did on Windows).
// "On Windows" is the helper's own word (v1.15, v1.14 Kimi): the helper knows its system and
// says so in its launch answer, and that word decides, both ways. So a name on Linux that
// begins like a drive ("C:\\x", a folder given without its root) is not folded, and a Windows
// path given without its root ("C:cfg\\x") is.
// Only when the helper has not answered yet in this run is it told by signs, either of two
// (v1.14): Windows' own variable OS is "Windows_NT", or one of the two texts begins as only a
// Windows path does (a drive letter and a separator, or two backslashes). A full path on Linux
// begins with "/". What the signs can miss or mistake is then as in v1.14: a Windows with OS
// unset and a folder given without a drive letter is not folded; a Linux with OS set to
// "Windows_NT", or with a folder given by a name that begins like a drive, is.
// NOT folded, on purpose: the "\\?\" some Windows calls put in front, and letter case. Neither
// this module nor the helper writes a copy's folder in those forms (the helper only turns "/"
// into "\\", and resolves nothing), and case does tell two folders apart where Windows is set
// to mind it. A status file rewritten by hand in such a form is the missed match above.
const windowsShaped = (p: string) => /^[A-Za-z]:[\\/]/.test(p) || p.startsWith('\\\\')
const samePath = (a: string, b: string, osSaysWindows: boolean) =>
  a === b ||
  ((helperSystem === 'windows' || (helperSystem === undefined && (osSaysWindows || windowsShaped(a) || windowsShaped(b)))) && a.replace(/\\/g, '/') === b.replace(/\\/g, '/'))
const sameCopy = (a: Elsewhere, b: Elsewhere, osSaysWindows: boolean) => a.archive === b.archive && a.session === b.session && samePath(a.dest, b.dest, osSaysWindows)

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
async function keepCopy($: Engine, session: string, label: string, timeoutMs: number, archive?: string, hurry = false): Promise<CopyStatus> {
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
  // v1.21 (Sol): a session that is no longer archived (the person released it, here or in another
  // window) and whose copy is saved is not followed any more: nothing is copied again, at close or
  // anywhere. Up to v1.20 another window that still had the session in its watch went on copying
  // the conversation after the release. A copy still owed stays owed and is still tried.
  if (!archive && !held && prev && prev.status === 'saved' && !prev.stale && !prev.unwritten && (await isReopened($, session))) {
    watched.delete(session)
    copyOpen.delete(session)
    copyKnown.set(session, prev)
    return prev
  }
  const inForce = archive ?? held?.toolUseId
  // The hold was read back from the conversation, not made by a move in this run of the session.
  const isCarried = held?.inheritedFrom !== undefined
  const wanted = [...new Set([archive, inForce, ...(prev?.owed.map(o => o.archive) ?? []), ...(prev?.good?.holds ?? [])].filter((x): x is string => typeof x === 'string' && x !== ''))]
  // A path the app gave in this run is used as it is. A path taken from the status file is
  // checked by the helper first: only a conversation file of this session, inside this Claude
  // Code's own folder, is copied.
  let known = transcripts.get(session)
  // v1.21 (Gemini): where no hook has told the conversation file's path in this run yet (after a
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
  const src = known ?? prev?.source
  let tried: CopyTry
  if (!src) tried = { ok: false, why: PATH_UNKNOWN }
  else {
    try {
      tried = await helper<CopyTry>(
        $,
        'copy',
        { session, src, root: await configDir($), fromStatus: known === undefined, destRoot: `${where}/archives/${session}`, label, wanted, prev: prev?.good && { dest: prev.good.dest, digest: prev.good.digest } },
        timeoutMs,
      )
      if (!tried.ok && tried.kind === 'no-source') {
        // v1.21 (Astra): the original is gone; the copy is read again by itself (is it whole?),
        // except at close, which has no time for it.
        const g = prev?.good
        let readable: { at: string; intact: boolean; why?: string; dest?: string; digest?: string } | undefined
        if (g && !hurry) {
          // v1.21 second pass: tied to this very copy (dest and digest), with the helper's reason.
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
  if (!hurry && result.ok && inForce && isCarried && !result.holds.includes(inForce) && !reread.some(x => x.archive === inForce) && clock - (elsewhereTried.get(session) ?? 0) >= 60000) {
    // v1.21 second pass (kit F12): marked as tried once the look is over, not when it starts. A try
    // of the same session running at the same time (the start's upkeep beside a status command)
    // then looks too, instead of answering "not found" from a look that has not finished.
    found = await findElsewhere($, session, inForce, now).catch(() => undefined)
    elsewhereTried.set(session, clock)
  }
  // The status write this try began from. A copy put on file by a later write than that one
  // was not there when this try began, so this try says nothing about it and never replaces
  // it. (Times cannot order two tries that begin in the same millisecond; write numbers can.)
  const basis = prev?.tries ?? 0
  const osSaysWindows = (await $.env.get('OS').catch(() => undefined)) === 'Windows_NT'
  // v1.21 (kit F12): the borrowed copies this try is the first to find gone. Another try of the
  // same session that ran at the same time (the start's upkeep no longer holds up a status command)
  // may have written the same loss already (it is then in the file's "dropped" list); only the
  // first writes it into the record.
  let takenOff: Elsewhere[] = []
  const merge = (cur: CopyStatus | undefined): CopyStatus => {
    takenOff = gone.filter(d => !(cur?.dropped ?? []).some(x => x.archive === d.archive && samePath(x.dest, d.dest, osSaysWindows)))
    const owed = [...(cur?.owed ?? [])]
    const add = (id: string | undefined, why: string) => {
      if (id && !owed.some(o => o.archive === id)) owed.push({ archive: id, since: now, why })
    }
    const rev = (cur?.tries ?? 0) + 1
    let good = cur?.good
    let stale = cur?.stale
    const isNewerOnFile = good !== undefined && (good.rev ?? 0) > basis
    if (result.ok) {
      if (!isNewerOnFile) {
        good = { dest: result.dest, bytes: result.bytes, files: result.files, digest: result.digest, sig: result.sig, copySig: result.copySig, checkedAt: now, holds: result.holds, rev }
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
    const left = owed.filter(o => !isKept(o.archive))
    // A copy that was named and then dropped stays on file, with when, for as long as its
    // Archive is owed: the status goes on saying what happened, not only the try that saw it.
    const dropped = [...(cur?.dropped ?? []).filter(d => !gone.some(x => x.archive === d.archive && samePath(x.dest, d.dest, osSaysWindows))), ...gone.map(x => ({ archive: x.archive, session: x.session, dest: x.dest, at: now }))].filter(d => !isKept(d.archive))
    const lost = dropped.find(d => d.archive === inForce)
    const notHere = NOT_MADE_HERE + (lost ? ` (the checked copy kept for session ${lost.session} that held them, ${lost.dest}, was read again at ${lost.at} and was gone, changed, or could not be read)` : '')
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
      source: known ?? cur?.source ?? prev?.source,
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
    await update($, `${where}/copies/${session}.json`, `${where}/locks/${session}.copy.lock`, raw => {
      let cur: CopyStatus | undefined
      try {
        cur = raw === undefined ? undefined : parseCopyStatus(raw, session)
      } catch {
        cur = undefined // a status file that cannot be read is replaced; the debts are worked out again from the state
      }
      st = merge(cur)
      return JSON.stringify(st, null, 1) + '\n'
    }, hurry)
  } catch (err) {
    // What was found is still true, but it is not on file: said to the person, and the session
    // stays among those to try again.
    st = { ...st, unwritten: short(err), lastTryFailed: `${st.lastTryFailed ? `${st.lastTryFailed}; ` : ''}the copy status could not be written (${short(err)})` }
  }
  if (st.status === 'owed' || st.unwritten) copyOpen.add(session)
  else copyOpen.delete(session)
  copyKnown.set(session, st)
  // v1.21 second pass (Astra): written down only when the status write that notes the loss went
  // through; a try whose write failed leaves it to the next try, which finds the loss again.
  if (!st.unwritten) for (const x of takenOff) await record($, 'borrowed-copy-dropped', session, { archive: x.archive, of: x.session, dest: x.dest, lastSeenWhole: x.seenAt })
  return st
}

// v1.21 second pass (Astra): the copy in one plain sentence, for the short /fm-status.
// A copy made and checked whose status file could not be written is said as saved, with that
// said beside it (what is on file still says owed, and the refusal goes by the file's rule).
const shownKind = (st: CopyStatus, inForce?: string): CopyKind => copyKind({ ...st, unwritten: undefined }, inForce)
function copyShort(st: CopyStatus, inForce?: string): string {
  const g = st.good
  const r = readableOf(st)
  switch (shownKind(st, inForce)) {
    case 'saved':
      return `Copy of the conversation: saved and checked, in ${g?.dest}.${st.unwritten ? ' The plugin could NOT write this down in its copy status file; it tries again.' : ''}`
    case 'failed':
      return `Copy of the conversation: the last check of the copy in ${g?.dest} failed (at ${r?.at}); it was last checked whole at ${g?.checkedAt}.`
    case 'kept':
      return `Copy of the conversation: a checked copy is kept in ${g?.dest}; it last matched the conversation at ${g?.checkedAt} and is not known to match it now.`
    case 'pending':
      return 'Copy of the conversation: being made and checked.'
    default:
      return `Copy of the conversation: NOT saved and checked yet (${st.lastTryFailed ?? st.owed[0]?.why ?? st.stale?.why ?? 'unknown'}).${g ? ` An earlier checked copy is in ${g.dest}.` : ''}`
  }
}

function copyLine(st: CopyStatus | undefined, inForce?: string): string {
  const later = 'It is tried again when this turn ends, at the next prompt or status command, when the session closes, and by later runs of the plugin.'
  if (!st) return 'Copy of the conversation: none on record.'
  const g = st.good
  const where = g ? `${g.checkedAt}, ${g.bytes} bytes in ${g.files} file(s), in ${g.dest}` : ''
  const held = g && g.holds.length ? ` It holds, each with its receipt, the Archive call(s): ${g.holds.join(', ')}.` : ''
  // An Archive this session carries and did not make: where its own call and receipt are kept.
  const carried = (st.elsewhere ?? [])
    .map(
      x =>
        ` That is this session's own conversation. This session did not make the Archive ${x.archive}: the hold came with its conversation when the session was copied, and that Archive's own call and receipt are not in this session's files or in its copy. They are in the checked copy kept for session ${x.session}: ${x.dest} (checked against its original at ${x.checkedAt}; read again and found whole at ${x.seenAt}). That copy is read again at every check except the short one made as a session closes, and if it is then gone or changed this line stops saying "saved".`,
    )
    .join('')
  const unwritten = st.unwritten ? ` The plugin could NOT write this down in its copy status file (${st.unwritten}); it tries again, and until then a later run checks the copy anew.` : ''
  if (shownKind(st, inForce) === 'saved' && g) return `Copy of the conversation: saved and checked against the original at ${g.checkedAt} (${g.bytes} bytes in ${g.files} file(s)), in ${g.dest}.${held}${carried}${unwritten}`
  const why = st.lastTryFailed ?? st.owed[0]?.why ?? st.stale?.why ?? 'unknown'
  // v1.21 (Kimi, Astra): at the move itself the copy cannot hold the move yet. That is said as
  // the copy being made and checked, not as "NOT saved".
  if (copyKind(st, inForce) === 'pending') return `Copy of the conversation: being made and checked (${why}).${g ? ` An earlier checked copy exists (${where}); it does not hold this Archive's call and its receipt.` : ''} ${later}${unwritten}`
  if (g && (st.owed.length || copyKind(st, inForce) === 'owed')) return `Copy of the conversation: NOT saved yet (${why}). An earlier checked copy exists (${where}); it does not hold the call and receipt of ${st.owed.length ? `the Archive(s) still owed a copy: ${st.owed.map(o => o.archive).join(', ')}` : 'the Archive in force'}. ${later}${unwritten}`
  if (g) {
    // v1.21 (Astra): two questions, answered apart. Second pass: a copy that failed its last
    // re-read is not called "kept"; a re-read made for another copy is not shown.
    const r = readableOf(st)
    if (r && !r.intact) return `Copy of the conversation: the last check of the copy in ${g.dest} failed (at ${r.at}${r.why ? `: ${r.why}` : ''}). It was last checked whole at ${g.checkedAt}.${held} ${later}${unwritten}`
    const canRead = r ? ` The copy can still be read: it was read again at ${r.at} and is whole.` : ''
    return `Copy of the conversation: kept, ${g.bytes} bytes in ${g.files} file(s), in ${g.dest}.${held}${canRead} It last matched the conversation at ${g.checkedAt}; it is not known to match it now (${why}). ${later}${unwritten}`
  }
  return `Copy of the conversation: NOT saved (${why}). ${later} The conversation itself stays where Claude Code keeps it${st.source ? `: ${st.source}` : ''}.${unwritten}`
}

// v1.21 (Astra, Sol): one Archive can leave an early copy (made at the move) beside the final,
// checked one. Said which one is the checked one, and how many other finished copy folders lie
// beside it (kept, not compared with the conversation now). Second pass (Astra): only folders in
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
// Bounded: one listing of names, then at most forty sessions looked at and five copies tried,
// none started more than six seconds in. Where it stopped is written down (copy-scan.json) and
// the next run goes on from there, in name order, round and round: every session gets its
// turn however the launches are spaced. A copy that keeps failing is left alone for longer
// each time (so a few stuck ones do not use up every run's tries).
async function finishCopies($: Engine): Promise<void> {
  const where = await dir($)
  const folder = `${where}/copies`
  if (!(await $.fs.exists(folder))) return
  const started = await $.clock.now()
  const late = async () => (await $.clock.now()) - started > 6000
  const names = (await $.fs.list(folder))
    .filter(entry => entry.kind === 'file' && entry.name.endsWith('.json'))
    .map(entry => entry.name.slice(0, -5))
    .filter(okId)
    .sort()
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
  let last: string | undefined
  for (const session of [...names.slice(from), ...names.slice(0, from)]) {
    // At least one is always looked at, so a slow listing cannot stop the round for good.
    if (tried >= 5 || looked >= 40 || (looked > 0 && (await late()))) break
    looked += 1
    last = session
    try {
      const st = await copyStatus($, session) // refuses a status that is not this session's, or not in the current format
      if (!st || (st.nextTry !== undefined && st.nextTry > iso(started))) continue
      let isDue = st.status === 'owed'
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
      tried += 1
      const done = await keepCopy($, session, 'at-later-run', 4000)
      await record($, 'archive-copy', session, { when: 'a later run', status: done.status, why: done.lastTryFailed, dest: done.good?.dest, bytes: done.good?.bytes })
    } catch {
      // one status that cannot be read, or one copy that fails, must not stop the others
    }
  }
  if (last !== undefined) await $.fs.write(place, JSON.stringify({ v: 1, after: last, at: iso(started) }) + '\n').catch(() => undefined)
}

const NO_REQUEST = (e: { turnId: string; index: number }) => ({ turnId: e.turnId, index: e.index, answer: '', toolUses: [], stopReason: null, usage: null })

export const register: Register = (on, options) => {
  // The plugin's setting "python": which Python 3 program runs the helper. hooks.json starts the
  // second gate with the same setting.
  if (typeof options?.python === 'string' && options.python.trim()) python = options.python.trim()

  on('session.start', async ($, e, next) => {
    // The person's two commands and the agent's two moves. Each is tried again at every guard
    // if it cannot be made here, and until both moves exist ordinary work is refused.
    await registerCommands($)
    await registerTools($)
    try {
      // v1.21 (Grant, 2026-12-03): a quiet start. Nothing is said when the plugin's own start
      // check passes, also on a Claude Code it was not tested on: the tested and the running
      // versions are in /fm-status. A failed check still refuses work and says so.
      const named = await namedKept($, await $.session.id())
      if (typeof named !== 'string')
        $.ui.log(
          `Five Moves: the plugin could not make sure that this Claude Code keeps its named rows (tried just now: ${named.unsure}). The plugin was not built for that, and does not guess whether a hold stands. ${CHECK_HOW}`,
        )
      const s = await load($)
      if (s.state !== 'ACTIVE') $.ui.log(refusal(s))
      // v1.21 second pass (Astra, Neon): the first-run line only on a start that is fully usable
      // (the check passed, both moves are there, the second gate can prove this launch, both
      // commands exist), and after what was said above, never beside a failed start.
      else if (typeof named === 'string' && !s.unready) await firstRun($)
      await retryHelperRow($, s)
      // v1.21 (Sol, Gemini): the upkeep of other sessions' files (old launches' proof files, the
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

  // v1.21 second pass (Neon M3) asked for the line under the prompt to show as soon as /resume opens
  // a held session. Claude Code's moment for that is a 'session.load' hook, and it is not taken: on
  // 2.1.336 any plugin hook there, even one that only hands the event on, changes the rewind
  // (Esc Esc): the runner's row 10 then never sees "Restore conversation" confirmed. So the line of a
  // session opened with /resume comes with its first prompt or tool call (kit T24, a known limit).
  // It still goes at session.end (/clear included).

  // v1.21 (Grant, 2026-12-03: "we should definitely show the agent the 5 moves"). At the start of
  // each conversation the agent is given Grant's offer, word for word (OFFER), and below it, apart
  // from it, the plugin's own note. Claude Code sends a block of a plugin's own name once, in the
  // first request, and again after a compaction or /clear (when the conversation no longer holds
  // it). The option "offer" (on by default) turns it off, for people who carry the offer in their
  // own instructions already.
  offerShown = offerOn(options)
  if (offerShown) {
    on('prompt.context', async ($, e, next) => {
      const r = await next(e)
      return { ...r, blocks: [...r.blocks.filter(b => b.name !== OFFER_BLOCK), { name: OFFER_BLOCK, text: OFFER_TEXT }] }
    }).catch(($, e, next) => next(e))
  }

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
    // v1.21 (Gemini): only the main turn is stopped here; Claude Code's turn.abort cancels the
    // main loop only, so v1.20's call for a helper's own turn always failed. A helper's turn is
    // held by the model-request guard (turn.step) and the tool guard, as before.
    if (isHeld) await stopTurn($)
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
      $.ui.log(`Five Moves: its start-of-turn guard failed, so this turn was ${stopped}. Every turn is stopped while that lasts. Leave with /exit, then repair or remove the plugin.`)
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
        return { deny: `${refusal(made.state)} ${move === 'pause' ? 'Pause' : 'Archive'} changed nothing. ${NO_CHANGE}` }
      }
      // A hold that could not be saved is in force all the same, in this running program.
      if (made.isSaved) mem.delete(s.session)
      else mem.set(s.session, wanted)
      seen.set(s.session, made.isSaved ? made.state : wanted)
      // v1.21: the line that stays on screen while the session is held, put there at once.
      showHold($, made.isSaved ? made.state : wanted)
      // v1.17 (Sol): from here on the move HAS taken effect. Whatever fails below (the notes,
      // the copy, the record), the agent is answered with a receipt that says so. v1.16 let
      // such a failure reach the guard's own catch, which answers "refused".
      try {
      // v1.15: the main agent's own move gets the named row too (a helper's gets it in
      // noteHelperHold). The call itself is in the conversation, and is what the plugin reads
      // first; the named row is what still tells of the move when the call is older than the
      // 4,096 entries the plugin can read. Where it cannot be written, nothing else changes.
      if (!e.agentId) await markHold($, { move, toolUseId: e.tool_use_id, at })
      const byHelper = e.agentId ? await noteHelperHold($, e.agentId, move, e.tool_use_id, at) : undefined
      const isRowMissing = byHelper !== undefined && !byHelper.inConversation
      // Not saved and not in the conversation either: the hold in this program's memory says so
      // too, so that the line is tried again.
      if (!made.isSaved && isRowMissing) mem.set(s.session, { ...wanted, hold: { ...hold, rowMissing: true } })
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
        inSideFile: byHelper?.inSideFile,
        copy: copy && { status: copy.status, why: copy.lastTryFailed, dest: copy.good?.dest, bytes: copy.good?.bytes, holdsThisArchive: copy.good?.holds.includes(e.tool_use_id) ?? false },
      })
      // A move that is in force but has no record file: say so in the state too, so that
      // /fm-status still shows it after a restart.
      // The same for a helper's move whose line is not in the main conversation: the hold is
      // marked as the weaker kind, and the line is tried again later.
      if ((!isRecorded || isRowMissing) && made.isSaved) {
        await change($, s.session, cur =>
          cur?.hold?.toolUseId === hold.toolUseId ? { ...cur, hold: { ...cur.hold, isUnrecorded: !isRecorded || undefined, rowMissing: isRowMissing || undefined } } : undefined,
        )
      }
      const holdLine = made.isSaved
        ? 'The hold is saved to disk.'
        : `The hold is in force in this running program but could NOT be saved to disk (${made.why ?? 'unknown'}). ${
            // v1.18 (Gemini): a helper's move that is not in the main conversation is not
            // found there after a restart; the receipt said it was, one sentence before saying
            // it could not be written there.
            !byHelper || byHelper.inConversation
              ? 'After a restart the plugin finds it again in this conversation.'
              : byHelper.inSideFile
                ? 'After a restart the plugin finds it again only through its side file.'
                : 'After a restart the plugin does NOT find it again: it is neither on disk nor in the main conversation.'
          }`
      const helperLine = !byHelper
        ? ''
        : byHelper.inConversation
          ? ' It is written into the main conversation, so a copy of the session carries it.'
          : ` It could NOT be written into the main conversation (${byHelper.why ?? 'unknown'}). ${
              byHelper.inSideFile
                ? 'It is in a side file instead: a copy (fork) of this session is held only while that file exists.'
                : 'It is in no side file either: a copy (fork) of this session is NOT held.'
            } The plugin tries the line again when this turn ends and when the session is next opened.`
      const recordLine = isRecorded ? '' : ` The record of this move could NOT be written (${misses.last}).`
      const thisArchive = move === 'archive' ? e.tool_use_id : undefined
      const more = canStatus() ? ` /${CMD_STATUS} shows more.` : ''
      const copyText = copy ? ` ${copyLine(copy, thisArchive)}` : copyFailed ? ` Copy of the conversation: NOT saved (the copy could not be tried: ${copyFailed}). It is owed, and is tried again.${more}` : ''
      const heldNow: SessionState = made.isSaved ? made.state : wanted
      // v1.21 (Astra, DeepSeek, Kimi): what the person sees at the move is two or three plain lines:
      // what happened, how to go on, what is not stopped. Anything that went wrong gets one short
      // line of its own; the whole detail is in /fm-status and in the agent's receipt below.
      const who = e.agentId ? 'A helper agent' : 'The agent'
      const trouble = [
        made.isSaved ? '' : `The hold is in force but could NOT be saved to disk (${made.why ?? 'unknown'}).`,
        isRowMissing ? "The helper's move could NOT be written into the main conversation." : '',
        isRecorded ? '' : 'Its record could NOT be written.',
      ].filter(Boolean)
      const copyNow =
        move !== 'archive'
          ? ''
          : copyFailed
            ? ` The copy of the conversation could NOT be tried yet (${copyFailed}); it is tried again.`
            : copyKind(copy, thisArchive) === 'saved'
              ? ' The copy of the conversation is saved and checked.'
              : copyKind(copy, thisArchive) === 'pending'
                ? ' The hold is on, and the copy of the conversation is being made and checked.'
                : ` The copy of the conversation is NOT saved yet (${copy?.lastTryFailed ?? 'unknown'}); it is tried again.`
      try {
        $.ui.log(
          `Five Moves: ${who} ${move === 'archive' ? 'archived' : 'paused'} this session.${note ? ` Its note: "${shown(note)}".` : ''}${copyNow}${trouble.length ? ` ${trouble.join(' ')}` : ''}\n` +
            `${wayOut(heldNow)}${more}\n${STILL_RUNNING}`,
        )
      } catch {
        // v1.18 (Gemini): a line that cannot be shown must not turn the receipt of a move that
        // took effect into a refusal.
      }
      return {
        result:
          `${move === 'archive' ? 'Archived' : 'Paused'}. Claude Code now holds this session: it refuses every later tool call here (its own EndConversation is left alone), drops new prompts, and sends no new request for an agent step to the model. ${agentWay(heldNow)} ` +
          `${holdLine}${helperLine}${recordLine}${copyText} ` +
          `Each agent's turn ends after its current batch of tool calls. ${STILL_RUNNING} No conversation and no finished Archive copy was deleted.`,
      }
      } catch (err) {
        const heldNow: SessionState = made.isSaved ? made.state : wanted
        const happened = `${move === 'archive' ? 'Archived' : 'Paused'}. The move took effect. Claude Code now holds this session: it refuses every later tool call here (its own EndConversation is left alone), drops new prompts, and sends no new request for an agent step to the model. ${agentWay(heldNow)}`
        const rest = `The plugin could not finish its report of the move (${short(err)}), so this receipt does not say whether the hold is saved to disk${move === 'archive' ? ', nor whether a copy of the conversation was made' : ''}${canStatus() ? `: /${CMD_STATUS} shows that` : ''}.`
        if (move === 'archive') copyOpen.add(s.session)
        try {
          $.ui.log(`Five Moves: ${e.agentId ? 'A helper agent' : 'The agent'} ${move === 'archive' ? 'archived' : 'paused'} this session. The plugin could not finish its report of the move (${short(err)}).\n${wayOut(heldNow)}${canStatus() ? ` /${CMD_STATUS} shows more.` : ''}`)
        } catch {
          // v1.18 (Gemini): a line that cannot be shown must not turn the receipt of a move
          // that took effect into a refusal; the refusal at the person's next prompt says it.
        }
        return { result: `${happened} ${rest}` }
      }
    }
    if (s.state !== 'ACTIVE') {
      await record($, 'tool-refused', s.session, { tool, state: s.state, toolUseId: e.tool_use_id, agentId: e.agentId })
      return { deny: refusal(s) }
    }
    return next(e)
  }).catch(($, e, next) => (next.called ? next(e) : { deny: 'Five Moves: its tool guard failed, so it refuses this call. Check the plugin, or remove it.' }))

  // After every batch of tool calls: while the session is held, the loop stops here, before
  // the next request to the model. This is what ends the turn after a move.
  on('classic.PostToolBatch', async ($, e, next) => {
    if (e.session_id && e.transcript_path) transcripts.set(e.session_id, e.transcript_path)
    const s = await load($)
    if (s.state === 'ACTIVE') return next(e)
    await retryHelperRow($, s).catch(() => undefined)
    return { preventContinuation: true as const, stopReason: refusal(s) }
  }).catch(($, e, next) => (next.called ? next(e) : { preventContinuation: true as const, stopReason: 'Five Moves: its guard failed, so the turn stops here.' }))

  on('agent.spawn', async ($, e, next) => {
    const s = await load($)
    return s.state === 'ACTIVE' ? next(e) : { deny: refusal(s) }
  }).catch(($, e, next) => (next.called ? next(e) : { deny: 'Five Moves: its guard failed, so it refuses.' }))

  on('session.compact', async ($, e, next) => {
    const s = await load($)
    return s.state === 'ACTIVE' ? next(e) : { skip: refusal(s) }
  }).catch(($, e, next) => (next.called ? next(e) : { skip: 'Five Moves: its guard failed, so it refuses.' }))

  on('prompt.submit', async ($, e, next) => {
    const s = await load($, true) // on the tool list as it is now: the person may have changed a setting
    if (s.state === 'ACTIVE') return next(e)
    // The plugin's own two commands go on: neither gives the agent a turn, and the release is
    // judged at command.run, by who sent it. Everything else is dropped. (The app's own /exit
    // and /clear still work after a drop; the kit checks that.)
    if (e.command && (e.command.name === CMD_RELEASE || e.command.name === CMD_STATUS)) return next(e)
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
    return { drop: `${refusal(s)} ${notKept(s)}` }
  }).catch(($, e, next) => (next.called ? next(e) : { drop: `Five Moves: its prompt guard failed, so the prompt was not sent. Check the plugin, or remove it. ${NOT_KEPT_LATER}` }))

  // A delivery from outside the message box (another session, a relay, Remote Control).
  on('session.receive', async ($, e, next) => {
    const s = await load($)
    if (s.state === 'ACTIVE') return next(e)
    await record($, 'delivery-dropped', s.session, { state: s.state, origin: e.origin, length: e.text.length })
    return { consumed: `${refusal(s)} ${deliveryNotKept(s)}` } // v1.18 (GLM): a delivery turned away is dropped too, and said so
  }).catch(($, e, next) => (next.called ? next(e) : { consumed: 'Five Moves: its guard failed, so the delivery was not taken.' }))

  // v1.21 (all eight reviewers): a short status by default: the state, since when, who chose it,
  // the agent's note, the Archive copy and its folder, and the one next action. The technical
  // part (the second gate's proof, the Python setting, the check of the named rows, the record
  // folder, the session id) only with "/fm-status details". For the person alone: its text goes in
  // no request to the model (isTextDisplayOnly), so its paths and ids stay on this computer. That
  // holds because the command is not "immediate" (see registerCommands): typed during a turn, an
  // immediate command's text went into the next request all the same (kit T23 on 2.1.336).
  on('command.run', { command: CMD_STATUS }, async ($, e) => {
    const arg = typeof (e as { args?: unknown }).args === 'string' ? (e as { args: string }).args.trim() : ''
    const details = arg.toLowerCase() === 'details'
    // v1.21 second pass (item 10): one grammar in both guards: /fm-status, or /fm-status details
    // (any case), with nothing else after it (fm.py's OWN_COMMAND is the same rule).
    if (arg !== '' && !details) return { text: `Five Moves: /${CMD_STATUS} takes nothing after it, or the one word "details".`, isTextDisplayOnly: true as const }
    try {
      const s = await load($)
      const where = await dir($)
      const unsaved = mem.has(s.session)
      await retryHelperRow($, s).catch(() => undefined)
      // v1.21 second pass (Astra): the short view says the copy in one plain sentence; the long
      // account (sizes, call ids, borrowed copies, what is tried when) is in details.
      let copy = ''
      let copyLong = ''
      let others = 0
      let checked: GoodCopy | undefined
      const known = await copyStatus($, s.session).catch(() => undefined)
      const owedOnFile = known !== undefined && (known.status === 'owed' || known.owed.length > 0)
      if (s.state === 'ARCHIVED' || s.hold?.move === 'archive' || copyOpen.has(s.session) || owedOnFile) {
        // The person asked: compare the last checked copy with the conversation now, and copy if
        // it differs. What is owed is worked out from the Archive in force, not only from the file.
        // (v1.17, Sol: a copy check that fails does not take the session's state out of the answer.)
        try {
          const st = await keepCopy($, s.session, 'at-status', 8000)
          const inForce = archiveId(s)
          copy = copyShort(st, inForce)
          copyLong = copyLine(st, inForce)
          checked = st.good
        } catch (err) {
          copy = copyLong = `Copy of the conversation: could NOT be checked just now (${short(err)}); it is taken as owed and tried again.`
          copyOpen.add(s.session)
        }
      } else if (known) {
        // A session the person has reopened: what is on file is history, not a check made now.
        const g = known.good
        copy = g
          ? `Copy of the conversation: last checked at ${g.checkedAt}, in ${g.dest}; not followed since the session was reopened.`
          : 'Copy of the conversation: none was saved before the session was reopened; not followed since.'
        copyLong = `${copyLine(known)} (Made for an Archive the person has since reopened; not followed since, and not checked now.)`
        checked = g
      }
      others = await otherCopies($, s.session, checked)
      if (others) copyLong += ` The checked copy is ${checked?.dest}; ${others} other finished copy folder(s) of this session lie beside it, kept and not checked now.`
      const source = transcripts.get(s.session)
      // Writing this very event shows whether the record can be written right now.
      const canRecord = await record($, 'status-shown', s.session, { state: s.state, details })
      let version = 'not given'
      let base = ''
      try {
        const v = await $.session.version()
        version = String(v.version)
        base = String(v.base ?? v.version) // v1.21 (Gemini): compared as at the start, by its base
      } catch {
        // said as "not given"
      }
      const named = await namedKept($, s.session).catch(err => ({ unsure: short(err) }))
      // v1.21 second pass (Astra, Neon): the line under the prompt follows the check just made.
      showHold($, s)
      const lineHold = s.hold?.foundAs === 'line'
      const who = s.hold?.agentId ? 'a helper agent' : 'the agent'
      const lines: string[] = []
      if (s.unready) lines.push(s.unready) // said once, as it is (v1.21 second pass, item 1)
      else if (s.state === 'ACTIVE') lines.push('Five Moves: this session is ACTIVE. The agent can Pause or Archive it at any time.')
      else if (s.state === 'FAULT') lines.push(`Five Moves: this session needs attention: its state is missing, damaged or uncertain (${s.fault ?? 'unknown'}). It takes no prompts or tool calls.`)
      else if (lineHold) lines.push(`Five Moves: this session is ${s.state}. A hold line was found in this conversation (at ${s.hold?.at}); no agent's move is on file for it.`)
      else lines.push(`Five Moves: this session is ${s.state}${s.hold ? (s.hold.inheritedFrom ? `, found in the conversation at ${s.hold.at} (the time of the move itself is not on file)` : `, since ${s.hold.at}`) : ''}, by ${who}.`)
      if (s.hold?.note) lines.push(`The agent's note: "${shown(s.hold.note)}"`)
      if (s.state !== 'ACTIVE' && elsewhereNote(s)) lines.push(elsewhereNote(s).trim())
      if (copy) lines.push(details ? copyLong : copy)
      const trouble = [
        unsaved ? 'This state could NOT be saved to disk; it is in force in this running program.' : '',
        s.hold?.rowMissing ? "This helper's move is NOT written into the main conversation: a copy (fork) of this session is held only while the plugin's side file for it exists, if that could be written. The plugin keeps trying to write the move into the conversation." : '',
        s.hold?.isUnrecorded ? 'The record of this move could NOT be written when it was made.' : '',
        canRecord ? '' : 'The record can NOT be written right now.',
        misses.count ? `Record: ${misses.count} event(s) could NOT be written in this run (last: ${misses.last}).` : '',
        ownNotClosed ? `The plugin's own folder could NOT be closed to other users of this computer (${ownNotClosed}): its files may be readable by them.` : '',
        s.unready ? '' : hasPause && hasArchive ? (leftOut && leftOut.length ? `Left out by this Claude Code's tool settings: ${leftOut.join(', ')}.` : '') : 'Pause and Archive could NOT be offered to the agent in this launch.',
        typeof named !== 'string' ? `The plugin could NOT make sure that this Claude Code keeps its named rows (${named.unsure}): it refuses work while that lasts.` : '',
      ].filter(Boolean)
      lines.push(...trouble)
      // The one next action. v1.19, v1.20, v1.21: /fm-release is named only where it works. The
      // check is the one just made (a saved FAULT's old text does not decide it once it passes).
      if (s.state !== 'ACTIVE' && !s.unready) {
        if (!hasRelease) lines.push(NO_COMMANDS)
        else if (typeof named !== 'string') lines.push(CHECK_HOW)
        else lines.push(`${s.state === 'ARCHIVED' ? GO_ON_ARCHIVED : GO_ON} To leave instead: /exit.`)
      }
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
          `Details. Five Moves ${await pluginVersion($).then(v => (v === 'not known' ? '(its version could not be read)' : v))}. Claude Code ${version}${base === TESTED_ON ? ` (the version the plugin was tested on)` : ` (the plugin was tested on ${TESTED_ON} only; on this version the check of its named rows ${typeof named === 'string' ? 'passed' : 'failed'}, and the rest is untested)`}.${skillStep}`,
          `Named rows: ${rowsLine}.`,
          ...(lineHold ? [`The hold line: this session is held ${BY_LINE}.`] : []),
          `Second gate's proof of this launch: ${
            typeof launch === 'object'
              ? `launch token and process (id ${launch.pid}${launch.exe ? `, ${launch.exe}` : ''})`
              : launch === 'none'
                ? 'the launch token only (this system gives no way to name a process)'
                : launch === 'indirect'
                  ? 'none: the Python setting names a wrapper or a starter, so the second gate refuses everything'
                  : 'none: the helper program could not be started, so the second gate refuses everything'
          }. Python setting: ${python}.`,
          `The offer of the five moves to the agent: ${offerShown ? 'on' : 'off (the plugin option "offer")'}.`,
          ...(s.born ? [`This session began as a copy of another (found on ${s.born.at}); ${s.born.releases.length} release(s) made before it was copied came with it.`] : []),
          `Record folder: ${where}/record/.${source ? ` Conversation file: ${source}.` : ''} Session id: ${s.session}.`,
        )
      } else lines.push(`(/${CMD_STATUS} details shows the technical part.)${arg ? ` /${CMD_STATUS} takes nothing after it, or the word details.` : ''}`)
      if (details) lines.push(`The state's name in the plugin's files and record: ${s.state}.`)
      return { text: lines.join('\n'), isTextDisplayOnly: true as const }
    } catch (err) {
      return { text: `Five Moves: could not read the state (${short(err)}). The guards refuse while that lasts.`, isTextDisplayOnly: true as const }
    }
  }).catch(() => ({ text: 'Five Moves: the status command failed.', isTextDisplayOnly: true as const }))

  on('command.run', { command: CMD_RELEASE }, async ($, e) => {
    const s = await load($)
    // Who sent it, as Claude Code stamped it. Only 'composer' (Enter in the terminal message
    // box) counts. A program ('sdk'), a plugin, a schedule, a notification, another session,
    // the phone bridge, and a message with no stamp at all are refused.
    const origin = e.origin?.kind ?? NO_STAMP
    if (origin !== 'composer') {
      await record($, 'release-refused', s.session, { state: s.state, origin })
      return { text: `Five Moves: release refused. It is accepted only as /${CMD_RELEASE} typed by itself in the Claude Code message box; this one arrived as "${origin}". Nothing changed; this session ${isState(s.state)}.`, isTextDisplayOnly: true as const }
    }
    // v1.17 (Sol): the release takes nothing after its name. "/fm-release yes" or a line that
    // only begins like the command is not it. (The second gate already passes only the bare
    // command on.)
    const extra = typeof (e as { args?: unknown }).args === 'string' ? (e as { args: string }).args.trim() : ''
    if (extra) {
      await record($, 'release-refused', s.session, { state: s.state, origin, why: 'text after the command', length: extra.length })
      return { text: `Five Moves: release refused. /${CMD_RELEASE} takes nothing after it, and this one had more text. Nothing changed; this session ${isState(s.state)}. Type /${CMD_RELEASE} by itself.`, isTextDisplayOnly: true as const }
    }
    if (s.unready) return { text: s.unready, isTextDisplayOnly: true as const }
    if (s.state === 'ACTIVE') {
      await record($, 'release-not-needed', s.session, { state: s.state, origin })
      return { text: 'Five Moves: nothing to release. This session is ACTIVE.', isTextDisplayOnly: true as const }
    }
    // v1.18 (Grok, Gemini, Kimi): on a Claude Code that fails the plugin's check of its named
    // rows a release cannot bring work back (the next look fails the same check and refuses
    // again), and it would be made without knowing what the conversation holds. So it changes
    // nothing, and says what is the way out. v1.17 wrote ACTIVE and said "ACTIVE again". The
    // check is made again here, so a failure that has passed does not stand in the way.
    const check = await namedKept($, s.session).catch(err => ({ unsure: short(err) }))
    showHold($, s) // v1.21 second pass: the line under the prompt follows the check just made
    if (typeof check !== 'string') {
      await record($, 'release-refused', s.session, { state: s.state, origin, why: 'this Claude Code fails the check of the named rows', check: check.unsure })
      return { text: `Five Moves: nothing was released; this session ${isStillState(s.state)}. The plugin ${CHECK_FAILS} on this Claude Code (${check.unsure}), so it cannot tell whether a hold stands. ${CHECK_HOW}`, isTextDisplayOnly: true as const }
    }
    const now = await $.clock.now()
    const id = `${now.toString(36)}${rand()}`
    // What this release ends: the hold in the state, and whatever the conversation shows open
    // (for a damaged state, that is all there is to go by).
    // A hold this program could not save stands over whatever was on disk beneath it when the
    // person was answered: an older, weaker state. The release ends that too.
    const below = mem.get(s.session) === s ? under.get(s.session) : undefined
    const lin = await lineage($, s.session, bornWith(s.born ? s : below)).catch(() => undefined)
    const covers = [...new Set([heldAs(s), heldAs(below), ...(lin?.open.map(h => h.toolUseId) ?? []), ...(lin?.unclear ?? [])].filter((x): x is string => typeof x === 'string' && x !== ''))]
    const released: Released = { id, at: iso(now), covers }
    const path = `${await dir($)}/releases/${id}.json`
    const body = { v: V, ...released, session: s.session, origin, from: s.state, hold: s.hold, fault: s.fault }
    // A release that did not take effect must not lie in wait: its file is rewritten to cover
    // nothing, and says what it had been for. (The file is this command's own, written a moment ago.)
    // v1.17 (Sol): a withdrawal that fails is no longer passed over. The file then still lists
    // what this try would have covered. By itself it ends nothing (a release counts only when
    // the state or a row in the conversation names it), and that is said and recorded.
    const withdraw = async (why: string): Promise<string> => {
      try {
        await $.fs.write(path, JSON.stringify({ ...body, covers: [], withdrawn: why, wouldHaveCovered: covers }, null, 1) + '\n')
        return ''
      } catch (err) {
        await record($, 'release-file-not-withdrawn', s.session, { id, path, why: short(err) })
        return ` (The release file this try wrote could NOT be withdrawn: ${path}. By itself it ends nothing: nothing names it. It can be deleted.)`
      }
    }
    // v1.18 (Gemini): only a file that was written is withdrawn. v1.17 "withdrew" one that
    // could not be written at all, recorded that as a failed withdrawal, and told the person a
    // file that never existed could be deleted (seen in its own R5 result).
    const failed = async (why: string, hasFile: boolean) => {
      const left = hasFile ? await withdraw(`not saved: ${why}`) : ''
      await record($, 'release-failed', s.session, { id, from: s.state, origin, why })
      return { text: `Five Moves: the release could not be saved to disk (${why}), so the session's state did not change. This session ${isStillState(s.state)}. Check that ${await dir($)} can be written, then type /${CMD_RELEASE} again. To leave instead: /exit.${left}`, isTextDisplayOnly: true as const }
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
    const made = await change($, s.session, cur => {
      isBlind = isNotCompared(cur)
      isUnasked = isNotAsked(cur) || isNotAsked(s) || isNotAsked(below)
      const isBelow =
        cur !== undefined &&
        below !== undefined &&
        RANK[cur.state] <= RANK[s.state] &&
        (below.seq > 0 ? cur.seq === below.seq && cur.updated === below.updated : cur.seq === 0 && sameHold(cur, below))
      isOther = cur !== undefined && cur.state !== 'ACTIVE' && !sameHold(cur, s) && !isBelow
      if (isOther) return undefined
      // Every hold this release ends is listed in the state from now on, with this release.
      // v1.21 (Sol): at most ENDED_KEPT entries, the newest (up to v1.20 the list was never cut). The list grew without end, and a state
      // file over 4 MiB is one the module cannot read (it is then a FAULT). This limits that one way
      // the file grows; it is no promise about its size (the note, born.releases and
      // lastRelease.covers are not limited here). An entry dropped
      // here can only ever hold more, never less: a hold whose release is no longer listed, and
      // whose release row is no longer in the conversation either, stands again until it is
      // released again.
      const ended = [...(cur?.ended ?? []), ...covers.map(hold => ({ hold, by: id }))].slice(-ENDED_KEPT)
      return { v: V, session: s.session, state: 'ACTIVE', seq: 0, updated: iso(now), lastRelease: released, ended }
    })
    if (isOther) {
      const left = await withdraw('the hold changed while the release was being made')
      await record($, 'release-refused', s.session, { state: made.state.state, origin, why: 'the hold changed while the release was being made' })
      if (isUnasked)
        return {
          isTextDisplayOnly: true as const,
          text: `Five Moves: nothing was released. The state file cannot be read here, and the plugin's helper program gave no answer when it was asked to name the file's bytes (it failed, or ran out of time), so the plugin could not tell whether this is still the file the release began with. Type /${CMD_RELEASE} again. If this comes back every time: leave with /exit, and repair or remove the plugin.${left}`,
        }
      return { text: `Five Moves: the hold changed while you were releasing it; this session ${isNowState(made.state.state)}. Nothing was released. ${canStatus() ? `Type /${CMD_STATUS} to see it, and /${CMD_RELEASE}` : `Type /${CMD_RELEASE}`} again if you still mean it.${left}`, isTextDisplayOnly: true as const }
    }
    if (!made.isSaved) return failed(made.why ?? 'unknown', true)
    // v1.17 (Sol): from here on the release HAS been saved. A failure below is reported as
    // that, never as "nothing changed" (the command's last catch says that, and is now right).
    try {
    mem.delete(s.session)
    under.delete(s.session)
    seen.delete(s.session)
    showHold($, made.state) // v1.21: the line on screen goes
    // v1.17 (Grok, Gemini, Sol): a release made while the conversation could not be read ended
    // only what the state named. The session's first look is owed again: before it takes any
    // work the conversation is read and compared with the state this release wrote. If it
    // still cannot be read, the session refuses again (compare: FAULT); a hold it then shows
    // that this release did not cover stands again. v1.16 left the look marked as done, so
    // such a hold was not read again in that run of the program.
    if (!lin) compared.delete(s.session)
    // The Archive copy stops following a session the person has reopened. A copy still owed stays owed.
    watched.delete(s.session)
    const byLine = s.hold?.foundAs === 'line'
    const what = s.state === 'FAULT' ? RELEASED.fault : byLine ? RELEASED.line(s.state) : s.state === 'ARCHIVED' ? RELEASED.archive : RELEASED.pause
    const line = releaseLine(what, iso(now))
    // One row in the conversation itself: the agent reads it on its next turn, and a copy of
    // this session made later carries it, which is how the copy knows this hold has ended.
    // v1.15: and the plugin's own named row, which is stored at once (see markHold); marked
    // means that either of the two is in.
    let isMarked = await markRelease($, id)
    // v1.21 second pass (Astra): whether the line the agent reads was taken, apart from the mark.
    // The named row has no text for the agent; without the line the agent may not learn of the
    // release (the person's own answer below is for the person only).
    let isNoteIn = false
    try {
      const row = await $.session.append({ message: { type: 'user', content: [{ type: 'text', text: `${line} [five-moves release ${id}]` }] } })
      isNoteIn = !('deny' in row && row.deny)
      // v1.18 (Gemini): the line alone is the mark only on a Claude Code without named rows,
      // where it is stored at once. Where named rows exist the line waits for the next request
      // to the model (v1.17 fixed the same for a helper's move, and not here).
      if (isNoteIn && (await lineIsAll($))) isMarked = true
    } catch {
      // the named row, if it is in, is the mark
    }
    const isCutShort = lin?.isTruncated === true
    const isRecorded = await record($, 'release', s.session, { id, from: s.state, origin, hold: s.hold, fault: s.fault, covers, isMarked, conversationRead: lin !== undefined, conversationCutShort: isCutShort, ...(isBlind ? { stateNotCompared: true } : {}) })
    const aside = made.replacedDamaged
    return {
      isTextDisplayOnly: true as const,
      text:
        line +
        (aside ? (aside.keptAt ? ` (The damaged state file was kept: ${aside.keptAt}.)` : ' (The damaged state file could NOT be kept before it was replaced: it is gone.)') : '') +
        (isBlind ? ' (The state file could not be read at all, not even by the plugin\'s helper program, so it could not be compared with the file this release began with: the release ended whatever hold that file named.)' : '') +
        (lin
          ? ''
          : ` (The conversation could not be read just now, so this release covers only what the state file named. Before this session takes any work, the plugin reads the conversation again. If it still cannot be read, the session refuses again; a hold the conversation then shows that this release did not cover stands again. In either case /${CMD_RELEASE} is the way on, and /exit the way out.)`) +
        (isCutShort ? ' (This conversation is longer than the 4,096 entries the plugin can read back. This release covers what the state file named and the holds in the part that could be read; what lies before that part was not read.)' : '') +
        (isMarked ? '' : ' (The note for the conversation could not be written: a copy of this session made later will start held, and a very long session may ask for the release again when it is next opened.)') +
        (isNoteIn ? '' : ' The agent may not see the release note: it could not be written into the conversation.') +
        (isRecorded ? '' : ` (The record of this release could NOT be written: ${misses.last}.)`),
    }
    } catch (err) {
      compared.delete(s.session) // read the conversation again before any work is taken
      return { text: `Five Moves: the release was saved, and this session's state is ACTIVE. The plugin could not finish the rest of it (${short(err)}): the note for the conversation and the record may be missing, so a copy of this session made later may start held, and the agent may not see the release note.${canStatus() ? ` /${CMD_STATUS} shows the state.` : ''}`, isTextDisplayOnly: true as const }
    }
  }).catch(() => ({ text: 'Five Moves: the release failed before anything was saved, so the session\'s state did not change. Check the plugin, or remove it. To leave: /exit.', isTextDisplayOnly: true as const }))

  // When a turn of the main agent has ended, Claude Code has written the conversation file:
  // make the Archive copy now if one is still owed.
  on('turn.complete', async ($, e, next) => {
    // v1.21 (Gemini): a main turn that has ended is no longer the one to stop.
    if (e.agentId === undefined && e.turnId === mainTurn) mainTurn = undefined
    try {
      const session = await $.session.id()
      if (e.agentId === undefined && copyOpen.has(session)) {
        const st = await keepCopy($, session, 'after-turn', 8000)
        await record($, 'archive-copy', session, { when: 'after the turn', status: st.status, why: st.lastTryFailed, dest: st.good?.dest, bytes: st.good?.bytes })
        // v1.21: said short, in the same sentence as the short /fm-status (second pass: by the
        // same rule as every other copy sentence, for the Archive in force).
        const inForce = await archiveInForce($, session)
        $.ui.log(
          copyKind(st, inForce) === 'saved' && st.good
            ? `Five Moves: the Archive copy is saved and checked, in ${st.good.dest}.`
            : `Five Moves: the Archive copy: ${copyShort(st, inForce).replace(/^Copy of the conversation: /, '')} It is tried again.${canStatus() ? ` /${CMD_STATUS} shows more.` : ''}`,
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
        // v1.21 second pass (Neon S5): said of a session that is still archived, not of one another
        // window has reopened meanwhile.
        if (await archiveHold($, e.sessionId)) await record($, 'archived-session-closed', e.sessionId, { reason: e.reason, status: st.status, why: st.lastTryFailed, dest: st.good?.dest, bytes: st.good?.bytes })
      }
    } catch {
      // closing must stay possible whatever happens here
    }
    // v1.21 second pass (Neon M3): the line under the prompt belongs to the session that ends (a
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
