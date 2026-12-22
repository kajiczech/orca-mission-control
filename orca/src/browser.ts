import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
const execute = promisify(execFile)
const cli = '/Applications/Orca.app/Contents/Resources/bin/orca'
async function orca(...args: string[]) {
  const { stdout } = await execute(cli, [...args, '--json'], { timeout: 8000, maxBuffer: 4 * 1024 * 1024 })
  const reply = JSON.parse(stdout)
  if (!reply.ok) throw Error('Orca action failed')
  return reply.result
}
export async function showLink(home: string, url: string, call = orca, port = 8765, trackers: string[] = []) {
  const u = new URL(url)
  const web =
    u.protocol === 'https:' &&
    (['github.com', 'linear.app', ...trackers].includes(u.host) || u.hostname.endsWith('.sentry.io'))
  const local =
    ['localhost', '127.0.0.1'].includes(u.hostname) &&
    ['http:', 'https:'].includes(u.protocol) &&
    u.port &&
    u.port !== String(port)
  if (u.username || u.password || (!web && !local)) throw Error('Unsupported link')
  await call('tab', 'create', '--worktree', 'path:' + home, '--url', u.href, '--focus')
  return ''
}
