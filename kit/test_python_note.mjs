// node --experimental-transform-types kit/test_python_note.mjs
// Each child gets only the previous start's files. Its module and environment are fresh.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'
import { register } from '../five-moves/hooks/register.ts'

const A = '/usr/bin/python3'
const B = '/opt/manual/python3'
const note = '/cfg/five-moves/python-found.json'

async function start({ files, python, available, failNote }) {
  const env = { CLAUDE_CONFIG_DIR: '/cfg', PATH: '/usr/bin' }
  const checks = []
  const saves = []
  function write(path, text) {
    if (failNote && path === note) throw new Error('note write refused')
    files[path] = text
  }
  const host = {
    plugin: { root: '/plugin' },
    clock: { now: async () => 1800000000000 },
    env: { get: async key => env[key], set: async (key, value) => { env[key] = value } },
    config: {
      list: async () => [{ key: 'five-moves.python', value: python }],
      set: async ({ value }) => { saves.push(value); return { value } },
    },
    fs: {
      stat: async path => {
        if (path === '/ws') return { realPath: path, kind: 'directory' }
        if (available.includes(path)) return { realPath: path, kind: 'file' }
        throw new Error('ENOENT')
      },
      exists: async path => Object.hasOwn(files, path),
      read: async path => {
        if (Object.hasOwn(files, path)) return files[path]
        throw new Error('ENOENT')
      },
      list: async () => [],
      write: async (path, text) => write(path, text),
      remove: async path => { delete files[path] },
      rename: async (from, to) => { write(to, files[from]); delete files[from] },
    },
    process: {
      run: async ([program, , , op]) => {
        if (!available.includes(program)) throw new Error('ENOENT')
        if (op === 'check') checks.push(program)
        const answer = op === 'check' ? { ok: true, python: program, base: program, executable: program, version: '3.10' } : { proof: 'none' }
        return { exitCode: 0, stdout: JSON.stringify(answer) }
      },
    },
  }
  let sessionStart
  register((name, ...args) => {
    if (name === 'session.start') sessionStart = args.at(-1)
    return { catch() {} }
  }, { python })
  await sessionStart(host, { cwd: '/ws', isInteractive: true, surface: 'terminal' }, () => {})
  return { files, checks, saves, warning: env.FIVE_MOVES_NOTE_FAILED }
}

function nextStart(files, python, available, failNote = false) {
  const tmp = mkdtempSync(join(tmpdir(), 'fm-python-note-'))
  try {
    const state = join(tmp, 'start.json')
    writeFileSync(state, JSON.stringify({ files, python, available, failNote }))
    const child = spawnSync(process.execPath, [...process.execArgv, fileURLToPath(import.meta.url), 'start', state], {
      stdio: 'inherit', timeout: 10000,
    })
    assert.equal(child.status, 0)
    return JSON.parse(readFileSync(state, 'utf8'))
  } finally {
    rmSync(tmp, { recursive: true })
  }
}

if (process.argv[2] === 'start') {
  const state = process.argv[3]
  writeFileSync(state, JSON.stringify(await start(JSON.parse(readFileSync(state, 'utf8')))))
} else {
  for (const first of [A, '']) {
    test(first ? 'failed given note, then manual B' : 'failed first retirement, then manual B', () => {
      const failed = nextStart({}, first, first ? [A] : [], true)
      assert.equal(failed.files[note], undefined)
      if (first) assert.ok(failed.checks.includes(A))
      const manual = nextStart(failed.files, B, [A, B])
      assert.ok(manual.checks.includes(B))
      const gone = nextStart(manual.files, B, [A])
      assert.ok(gone.checks.includes(A))
      assert.deepEqual(gone.saves, [])
      assert.deepEqual(manual.saves, [])
      assert.equal(JSON.parse(manual.files[note]).python, '')
      assert.ok(failed.warning)
    })
  }
  test('a fresh process completes the given note for unchanged A', () => {
    const failed = nextStart({}, A, [A], true)
    const retry = nextStart(failed.files, A, [A])
    assert.ok(retry.checks.includes(A))
    assert.equal(JSON.parse(retry.files[note]).given, true)
    assert.equal(retry.warning, '')
  })
}
