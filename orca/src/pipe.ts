import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { join } from 'node:path'
import { origin } from './protocol'
import { home, plugin, path, localOrca } from './runtime'

// Each panel worker owns one collector. When Orca stops the worker, EOF ends the child.
export function startPipe(live: boolean) {
  const child = spawn('python3', ['-I', '-B', join(plugin, 'bin/dashboard'), '--stdio'], {
    cwd: home, stdio: ['pipe', 'pipe', 'inherit'],
    env: { ...process.env, ...localOrca, MISSION_CONTROL_HOME: home, MC_PLUGIN: plugin,
      MC_DRY: live ? '0' : '1',
      PATH: join(plugin, 'bin/shim') + ':' + path },
  })
  const pending: Array<{ resolve: (value: Response) => void; reject: (error: Error) => void }> = []
  let closed = false
  const stop = () => {
    if (closed) return
    closed = true
    child.stdin.end()
    for (const entry of pending.splice(0)) entry.reject(Error('Panel collector disconnected'))
  }
  child.on('error', stop)
  child.stdin.on('error', stop)
  child.on('close', stop)
  const lines = createInterface({ input: child.stdout })
  lines.on('line', line => {
    const next = pending.shift()
    if (!next) return stop()
    try {
      const { body, status, mime } = JSON.parse(line)
      next.resolve(new Response(Buffer.from(body, 'base64'), { status, headers: { 'Content-Type': mime } }))
    } catch {
      next.reject(Error('Invalid panel data'))
      stop()
    }
  })
  const send: typeof fetch = async (url, init) => {
    const input = new URL(String(url))
    if (input.origin !== origin || input.username || input.password) throw Error('Invalid panel route')
    if (closed || pending.length >= 32) throw Error('Collector unavailable')
    const request = JSON.stringify({ path: input.pathname + input.search, method: init?.method,
      action: new Headers(init?.headers).get('X-Mission-Control'), body: init?.body })
    const signal = init?.signal
    signal?.throwIfAborted()
    return new Promise<Response>((resolve, reject) => {
      // A late reply still consumes its own slot. Never replay a timed-out action.
      const abort = () => reject(signal?.reason)
      signal?.addEventListener('abort', abort, { once: true })
      const done = () => signal?.removeEventListener('abort', abort)
      pending.push({
        resolve: value => { done(); resolve(value) },
        reject: error => { done(); reject(error) },
      })
      child.stdin.write(request + '\n')
    })
  }
  return { send, stop, live, get closed() { return closed } }
}
