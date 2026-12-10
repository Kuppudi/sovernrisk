import assert from 'node:assert/strict'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { run, root, requireInactiveLegacyEnvironment } from '../../local.mjs'

test('command runner preserves paths with spaces and shell metacharacters', async () => {
  const directory = await mkdtemp(path.join(os.tmpdir(), 'vega local '))
  const filename = path.join(directory, 'literal & result.txt')
  try {
    await run(process.execPath, ['-e', 'require("node:fs").writeFileSync(process.argv[1], "verified")', filename], { stdio: 'ignore' })
    assert.equal(await readFile(filename, 'utf8'), 'verified')
  } finally { await rm(directory, { recursive: true, force: true }) }
})

test('failed commands reject rather than allowing the next setup step to succeed', async () => {
  await assert.rejects(run(process.execPath, ['-e', 'process.exit(7)'], { stdio: 'ignore' }), /exited 7/)
})

test('active old environments explain deactivation before any setup or cleanup', () => {
  for (const directory of ['.venv', '.deployvenv', 'backend/.venv']) {
    assert.throws(() => requireInactiveLegacyEnvironment(path.join(root, directory)), /deactivate/)
  }
  assert.doesNotThrow(() => requireInactiveLegacyEnvironment(path.join(root, 'app/backend/.venv')))
  assert.doesNotThrow(() => requireInactiveLegacyEnvironment(''))
})
