// A file-backed offline host for the registered status command. Python and the
// config root come from the calling unittest. No browser or Claude session starts.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { closeSync, existsSync, openSync, promises as fs, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { register } from '../../five-moves/hooks/register.ts'

const [python, root] = process.argv.slice(2)
const plugin = fileURLToPath(new URL('../../five-moves/', import.meta.url))
const session = 'archive-test'
const archive = 'toolu_receipt'
const src = join(root, session + '.jsonl')
const write = async (path, data) => {
  await fs.mkdir(dirname(path), { recursive: true })
  await fs.writeFile(path, data)
}
const row = (role, content) => JSON.stringify({ type: role, message: { role, content: [content] } }) + '\n'
const now = new Date().toISOString()
await write(join(root, 'five-moves', 'sessions', session + '.json'), JSON.stringify({
  v: 2, seq: 1, state: 'ARCHIVED', updated: now, session, hold: { move: 'archive', at: now, toolUseId: archive },
}))
await write(src, row('assistant', { type: 'tool_use', id: archive, name: 'mcp__five-moves__archive', input: {} }))
const env = { CLAUDE_CONFIG_DIR: root, OS: process.env.OS }
function run(argv, options) {
  const input = join(root, 'helper-input')
  const output = join(root, 'helper-output')
  writeFileSync(input, options.stdin ?? '')
  const fds = [openSync(input, 'r'), openSync(output, 'w')]
  try {
    const child = spawnSync(argv[0], argv.slice(1), { stdio: [...fds, 'inherit'], timeout: options.timeoutMs })
    if (child.error) throw child.error
    return { exitCode: child.status, stdout: readFileSync(output, 'utf8'), stderr: '' }
  } finally {
    for (const fd of fds) closeSync(fd)
  }
}
const host = {
  plugin: { root: plugin }, clock: { now: async () => Date.now() },
  env: { get: async k => env[k], set: async (k, v) => { env[k] = v } },
  fs: {
    exists: async path => existsSync(path), read: async path => fs.readFile(path, 'utf8'), write,
    stat: async path => ({ realPath: await fs.realpath(path), kind: (await fs.stat(path)).isDirectory() ? 'directory' : 'file' }),
    list: async path => (await fs.readdir(path, { withFileTypes: true })).map(d => ({ name: d.name, kind: d.isDirectory() ? 'directory' : 'file' })),
    rename: fs.rename, remove: fs.unlink,
  },
  process: { run: async (argv, options) => run(argv, options) },
  session: { id: async () => session, cwd: async () => root, info: async () => ({ transcriptPath: src }),
    version: async () => ({ version: '2.1.341' }), messages: async () => [], append: async () => ({}) },
  command: { register: async () => ({}) }, tool: { register: async () => ({}), list: async () => [] },
}
let status
register((name, ...args) => {
  if (name === 'command.run' && args[0].command === 'fm-status') status = args.at(-1)
  return { catch() {} }
}, { python })

async function inspect() {
  const { text } = await status(host, { args: '' })
  const result = run([python, '-I', join(plugin, 'hooks', 'fm.py'), 'index'], { stdin: JSON.stringify({ root, write: true }), timeoutMs: 10000 })
  assert.equal(result.exitCode, 0, result.stderr)
  const index = JSON.parse(result.stdout)
  assert.equal(index.ok, true, index.why)
  return { text, page: await fs.readFile(index.path, 'utf8') }
}
const early = await inspect()
assert.match(early.text, /Archive copy: (being made|NOT saved)/)
assert.match(early.text, /Archive receipts confirmed: 0\. Still owed: 1\./)
assert.match(early.page, /An Archive copy is still owed\./)
const record = join(root, 'five-moves', 'copies', session + '.json')
const earlyFolder = JSON.parse(await fs.readFile(record)).good.dest
await fs.appendFile(src, row('user', { type: 'tool_result', tool_use_id: archive, content: 'Archived.' }))
const later = await inspect()
const folder = JSON.parse(await fs.readFile(record)).good.dest
assert.notEqual(folder, earlyFolder)
assert.ok(existsSync(join(earlyFolder, session + '.jsonl')))
assert.match(later.text, /Archive copy: saved and checked/i)
assert.ok(later.text.includes(folder), later.text)
assert.match(later.text, /Saved conversations: one on this computer/)
assert.match(later.page, /Archive receipt confirmed\./)
assert.doesNotMatch(later.page, /An Archive copy is still owed\./)

await fs.unlink(record)
for (const write of [false, true]) {
  const result = run([python, '-I', join(plugin, 'hooks', 'fm.py'), 'index'], { stdin: JSON.stringify({ root, write }), timeoutMs: 10000 })
  const index = JSON.parse(result.stdout)
  if (write) assert.match(await fs.readFile(index.path, 'utf8'), /Archive receipt not confirmed/)
  else assert.equal(index.unconfirmed, 1)
}
