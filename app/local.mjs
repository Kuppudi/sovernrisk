// Root npm commands coordinate the existing Python and Vite tools without a shell.
import { spawn, spawnSync } from 'node:child_process'
import { existsSync, mkdirSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const python = path.join(root, 'app', 'backend', '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
const children = new Set()
let stopping = false

function stopChildren(signal = 'SIGTERM') {
  stopping = true
  for (const child of children) {
    if (!child.pid) continue
    if (process.platform === 'win32') {
      spawnSync('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore' })
    } else {
      try { process.kill(-child.pid, signal) } catch (error) {
        if (error.code !== 'ESRCH') throw error
      }
    }
  }
}

export function run(command, args, options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { cwd: root, stdio: 'inherit', detached: process.platform !== 'win32', ...options })
    children.add(child)
    child.once('error', error => { children.delete(child); reject(error) })
    child.once('exit', (code, signal) => {
      children.delete(child)
      if (code === 0 || (stopping && signal)) resolve()
      else reject(new Error(`${path.basename(command)} exited ${code ?? signal}.`))
    })
  })
}

function npm(args, options) {
  const cli = process.env.npm_execpath
  if (!cli) throw new Error('Run this tool through npm run, for example npm run setup.')
  // Execute npm's JS entry point directly; .cmd wrappers cannot be spawned on Windows without a shell.
  return run(process.execPath, [cli, '--prefix', 'app/frontend', ...args], options)
}

export function bootstrapPython() {
  const old = path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
  const candidates = [
    ...(process.env.VEGA_PYTHON ? [[process.env.VEGA_PYTHON]] : []),
    ...(existsSync(old) ? [[old]] : []),
    ...(process.platform === 'win32' ? [['py', '-3.13']] : []),
    ['python3.13'], ['python3'], ['python'],
  ]
  for (const candidate of candidates) {
    const result = spawnSync(candidate[0], [...candidate.slice(1), '-c', 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'], { stdio: 'ignore' })
    if (result.status === 0) return candidate
  }
  throw new Error('Install Python 3.13, reopen the terminal, then run npm run setup. VEGA_PYTHON can select an existing interpreter.')
}

function requireEnvironment() {
  if (!existsSync(python)) throw new Error('Python environment missing. Run npm run setup first.')
}

export function requireInactiveLegacyEnvironment(active = process.env.VIRTUAL_ENV || '') {
  const normalized = value => path.resolve(value).toLowerCase()
  if (active && ['.venv', '.deployvenv', 'backend/.venv'].some(name => normalized(active) === normalized(path.join(root, name)))) {
    throw new Error('Your old root environment is active. Run deactivate in PowerShell, stop local apps/notebook kernels, then retry this command.')
  }
}

async function ensureEnvironment() {
  mkdirSync(path.join(root, 'app', 'backend', '.build'), { recursive: true })
  if (!existsSync(python)) {
    const bootstrap = bootstrapPython()
    await run(bootstrap[0], [...bootstrap.slice(1), '-m', 'venv', path.join(root, 'app', 'backend', '.venv')])
  }
}

const py = (module, args = []) => run(python, ['-m', module, ...args], {
  env: { ...process.env, PYTHONPATH: [path.join(root, 'app'), path.join(root, 'app/backend'), process.env.PYTHONPATH].filter(Boolean).join(path.delimiter) },
})

export async function main(command, args = []) {
  if (command === 'help' || args.includes('--help')) {
    console.log(`From the app/ folder (or use npm --prefix app from the repository root):
  npm run setup    Install Python/frontend dependencies and build the frontend
  npm run clean    Move old local folders/exports safely; no downloads or training
  npm run prepare  Download numerical inputs, citation PDFs and historical reports
  npm run train    Train both local models; do not start the server
  npm start        Build and serve the prepared simulator at http://127.0.0.1:8000
  npm run serve    Build and serve VEGA and invoices together, without training
  npm run dev      Serve Vite at http://127.0.0.1:5173 with the model API on port 8000
  npm run check    Run orchestration, frontend, backend and ML checks
  npm run package Create the manual-release ZIP under app/backend/dist (no deployment)
  npm run invoices:setup  Install dependencies and build the Azure-backed invoice workspace
  npm run invoices:check Check the existing Azure Blob and Cosmos configuration
  npm run invoices        Run the invoice workspace at http://127.0.0.1:8010/invoices
Use npm start -- --port 8001 for another API port. No automatic downloads or training occur at startup.`)
    return
  }
  if (command === 'clean') {
    requireInactiveLegacyEnvironment()
    await ensureEnvironment()
    await py('app.backend.scripts.migrate_local_layout', ['--archive-environment'])
    return
  }
  if (command === 'setup') {
    requireInactiveLegacyEnvironment()
    await ensureEnvironment()
    await py('app.backend.scripts.migrate_local_layout')
    await py('pip', ['install', '-r', 'app/requirements.lock', '-e', '.[dev,scenario]'])
    await py('pip', ['check'])
    await npm(['ci'])
    await npm(['run', 'build'])
    await py('app.backend.scripts.migrate_local_layout', ['--archive-environment'])
    console.log('Setup ready. Run npm run serve to open VEGA and invoices. The legacy simulator uses npm run prepare, npm run train, then npm start.')
    return
  }
  if (command === 'build') return npm(['run', 'build'])
  if (command === 'invoices:setup') {
    await ensureEnvironment()
    await py('pip', ['install', '-r', 'app/requirements.invoices.txt'])
    await py('pip', ['check'])
    await npm(['ci'])
    await npm(['run', 'build'])
    return
  }
  requireEnvironment()
  if (command === 'invoices:check') return py('backend.app.invoice_local', ['--check'])
  if (command === 'invoices') {
    await npm(['run', 'build'])
    return py('backend.app.invoice_local', args)
  }
  if (command === 'prepare') {
    await py('app.backend.scripts.prepare_scenario_inputs', ['--start-year', '1990', '--end-year', '2025'])
    await py('app.backend.scripts.prepare_scenario_evidence', ['--sources', 'docs/use-cases/scenario-evidence-sources.json'])
    await py('app.backend.scripts.collect_scenario_corpus', ['--start-year', '1990', ...[
      'macro poverty outlook', 'economic update', 'country economic memorandum', 'economic monitor', 'public expenditure review',
    ].flatMap(query => ['--query', query])])
  } else if (command === 'train') {
    await py('app.backend.scripts.run_local_simulator', ['--train', '--train-text', '--no-serve', ...args])
  } else if (command === 'serve') {
    await npm(['run', 'build'])
    await run(python, [path.join(root, 'run_app.py'), ...args])
  } else if (command === 'start') {
    await npm(['run', 'build'])
    await py('app.backend.scripts.run_local_simulator', args)
  } else if (command === 'dev') {
    const portIndex = args.indexOf('--port')
    const port = portIndex >= 0 ? args[portIndex + 1] : '8000'
    console.log(`Local development: http://127.0.0.1:5173 (API on port ${port})`)
    try {
      await Promise.race([
        py('app.backend.scripts.run_local_simulator', ['--reload', ...args]),
        npm(['run', 'dev', '--', '--port', '5173', '--strictPort'], { env: { ...process.env, API_PROXY_TARGET: `http://127.0.0.1:${port}` } }),
      ])
    } finally { stopChildren() }
  } else if (command === 'check') {
    await run(process.execPath, ['--test', 'app/backend/tests/local.test.mjs'])
    await npm(['test'])
    await npm(['run', 'build'])
    await py('pytest', ['-q', 'app/backend/tests', 'app/backend/ml/tests'])
  } else if (command === 'package') {
    await npm(['run', 'build'])
    await py('app.backend.scripts.package_app_service', args)
  } else throw new Error(`Unknown command: ${command}. Run npm run help.`)
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => stopChildren(signal))
  main(process.argv[2] || 'help', process.argv.slice(3)).catch(error => {
    stopChildren()
    console.error(error.message)
    process.exitCode = 1
  })
}
