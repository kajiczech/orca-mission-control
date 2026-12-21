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
  let sequence = 0
  const pending = new Map<number, { resolve: (value: Response) => void; reject: (error: Error) => void }>()
  let closed = false
  const stop = () => {
    if (closed) return
    closed = true
    child.stdin.end()
    for (const entry of pending.values()) entry.reject(Error('Panel collector disconnected'))
    pending.clear()
  }
  child.on('error', stop)
  child.stdin.on('error', stop)
  child.on('close', stop)
  const lines = createInterface({ input: child.stdout })
  lines.on('line', line => {
    try {
      const { id, body, status, mime } = JSON.parse(line)
      const next = pending.get(id)
      if (!next) return stop()
      next.resolve(new Response(Buffer.from(body, 'base64'), { status, headers: { 'Content-Type': mime } }))
      pending.delete(id)
    } catch {
      stop()
    }
  })
  const send: typeof fetch = async (url, init) => {
    const input = new URL(String(url))
    if (input.origin !== origin || input.username || input.password) throw Error('Invalid panel route')
    if (closed || pending.size >= 32) throw Error('Collector unavailable')
    const id = ++sequence
    const request = JSON.stringify({ id, path: input.pathname + input.search, method: init?.method,
      action: new Headers(init?.headers).get('X-Mission-Control'), body: init?.body })
    const signal = init?.signal
    signal?.throwIfAborted()
    return new Promise<Response>((resolve, reject) => {
      // A late reply still consumes its own ID. Never replay a timed-out action.
      const abort = () => reject(signal?.reason)
      signal?.addEventListener('abort', abort, { once: true })
      const done = () => signal?.removeEventListener('abort', abort)
      pending.set(id, {
        resolve: value => { done(); resolve(value) },
        reject: error => { done(); reject(error) },
      })
      child.stdin.write(request + '\n')
    })
  }
  return { send, stop, live, get closed() { return closed } }
}
