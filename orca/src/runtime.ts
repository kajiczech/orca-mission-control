import { execFile } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync } from 'node:fs'
import { mkdir, mkdtemp, readFile, rename, rm, writeFile } from 'node:fs/promises'
import { homedir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { promisify } from 'node:util'
import type { Activation } from './protocol'
import sources from './runtime.generated.js'

const execute = promisify(execFile)
// Clear inherited pairing and selectors. Orca treats the literal 'local' as a saved host name.
export const localOrca = { ORCA_ENVIRONMENT: '', ORCA_PAIRING_CODE: '' } as const
const root = join(homedir(), '.local', 'share', 'orca-mission-control')
const version = createHash('sha256').update(JSON.stringify(sources)).digest('hex')
export const home = resolve(process.env.MISSION_CONTROL_HOME || join(homedir(), 'mission-control'))
export const plugin = join(root, version)
export const path = ['/opt/homebrew/bin', '/usr/local/bin', join(homedir(), '.local/bin'),
  '/Applications/Orca.app/Contents/Resources/bin', process.env.PATH].join(':')

// Write an entire version to a private staging directory before making it available to terminals.
export async function provision(dest: string) {
  await mkdir(dirname(dest), { recursive: true, mode: 0o700 })
  const temp = await mkdtemp(join(dirname(dest), '.install-'))
  try {
    for (const [name, executable, text] of sources) {
      if ((name !== 'orca-plugin.json' && !/^(bin|skills)\//.test(name)) || name.split('/').includes('..'))
        throw Error('Invalid runtime file')
      const file = join(temp, name)
      await mkdir(dirname(file), { recursive: true })
      await writeFile(file, text, { flag: 'wx', mode: executable ? 0o700 : 0o600 })
    }
    try {
      await rename(temp, dest)
    } catch (error) {
      if (!['EEXIST','ENOTEMPTY'].includes((error as NodeJS.ErrnoException).code || '')) throw error
      for (const [name, , text] of sources)
        if (await readFile(join(dest, name), 'utf8') !== text) throw Error('Installed runtime differs from package')
    }
  } finally {
    await rm(temp, { recursive: true, force: true })
  }
}

export type State = { state: 'ready'; port: number; id: string; live?: boolean; activation?: Activation | null } |
  { state: 'new' | 'resume' | 'projects' | 'repair' | 'playbook' }
let installed: Promise<void> | undefined
export async function check(prepare = false, candidate = ''): Promise<State> {
  if (!prepare && !existsSync(join(home, 'config.toml')))
    return { state: existsSync(join(home, 'setup-draft.toml')) ? 'resume' : 'new' }
  installed ??= provision(plugin).catch(error => { installed = undefined; throw error })
  await installed
  const { stdout } = await execute('python3', ['-I', '-B', join(plugin, 'bin/mc-setup'), ...(prepare ? ['--prepare'] : ['--status', '--adopt'])],
    { cwd: plugin, timeout: 10000, env: { ...process.env, ...localOrca, PATH: path, MISSION_CONTROL_HOME: home, MC_CANDIDATE: candidate } })
  return JSON.parse(stdout)
}

export async function startAutomation(revision: string) {
  if (!/^[a-f0-9]{64}$/.test(revision)) return 'Reopen Mission Control to review the current settings.'
  try {
    await execute('python3', ['-I', '-B', join(plugin, 'bin/mc-setup'), '--start', revision],
      { cwd: home, timeout: 40000, env: { ...process.env, ...localOrca, PATH: path, MISSION_CONTROL_HOME: home } })
    return ''
  } catch (error) {
    const reason = error instanceof Error && 'stderr' in error && typeof error.stderr === 'string' && error.stderr.trim()
    return reason || 'Check the dispatcher and watchdog in your Mission Control workspace before retrying.'
  }
}

export async function prepareDesk(setup: boolean, candidate: string) {
  const role = setup ? 'setup' : 'desk'
  const { stdout } = await execute('python3', ['-I', '-B', join(plugin, 'bin/agents'), '--prepare', '--role', role],
    { cwd: plugin, timeout: 15000, env: { ...process.env, ...localOrca, PATH: path, MISSION_CONTROL_HOME: home,
      MC_CANDIDATE: candidate } })
  const { agent, prompt } = JSON.parse(stdout)
  if (typeof agent !== 'string' || !agent || typeof prompt !== 'string' || !prompt)
    throw Error('Invalid Front Desk launch request')
  return { agent, prompt }
}
