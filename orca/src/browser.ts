import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { path } from './runtime'

const execute = promisify(execFile)

async function orca(...args: string[]) {
  const { stdout } = await execute('orca', [...args, '--json'],
    { timeout: 8000, maxBuffer: 4 * 1024 * 1024, env: { ...process.env, PATH: path } })
  if (!JSON.parse(stdout).ok) throw Error('Orca action failed')
}

type Link = { workspace: string; url: string; dashboardPort: number; trackers: string[] }

export async function showLink({ workspace, url, dashboardPort, trackers }: Link, call = orca) {
  const u = new URL(url)
  const web = u.protocol === 'https:'
    && (['github.com', 'linear.app', ...trackers].includes(u.host) || u.hostname.endsWith('.sentry.io'))
  const local = ['localhost', '127.0.0.1'].includes(u.hostname) && ['http:', 'https:'].includes(u.protocol)
    && u.port && u.port !== String(dashboardPort)
  if (u.username || u.password || (!web && !local)) throw Error('Unsupported link')
  await call('tab', 'create', '--worktree', 'path:' + workspace, '--url', u.href, '--focus')
}
