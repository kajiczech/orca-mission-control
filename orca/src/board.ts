import { createHash } from 'node:crypto'
import { needs, resolveNeed, type Entry, type Worker } from './needs'
import { origin, type Request, type Result } from './protocol'

type Task = {
  Item: string
  Issues?: string
  Phase: string
  _path?: string
  _shots?: string[]
  _review?: { number?: number | string; head?: string; approved?: boolean }
}
type Deployment = {
  revision?: string
  repo: string
  key: string
  error?: string
  latest?: { run_id: number }
  prs?: { run?: { run_id: number } }[]
  history?: { run_id: number; can_rerun: boolean }[]
}
export type Snapshot = {
  at: number
  needs: Entry[]
  releases: Deployment[]
  history: unknown[]
  repos?: Record<string, { tracker?: { issue_url?: string } | null }>
  projects: { id: string; name: string; items: Task[]; workers?: Worker[] }[]
}

export function get(path: string, timeout: number, send: typeof fetch) {
  return send(origin + path, { redirect: 'error', signal: AbortSignal.timeout(timeout) })
}
// A custom tracker handler names its own site. Only that exact host may open besides the built-in ones.
export function trackerHosts(data: Pick<Snapshot, 'repos'>) {
  return Object.values(data.repos || {}).flatMap(({ tracker }) =>
    tracker?.issue_url && URL.canParse(tracker.issue_url) ? [new URL(tracker.issue_url).host] : [])
}
function revision(value: unknown) {
  return createHash('sha256').update(JSON.stringify(value)).digest('hex')
}

// Tie confirmations to what was displayed, including warnings and rollback scope.
export function revisions(data: Snapshot) {
  const tags: Record<string, string> = {}
  needs(data).forEach((n, i) => {
    tags['need:' + JSON.stringify(data.needs[i].ids)] = n.revision
  })
  for (const app of data.releases || []) tags['app:' + app.repo + '/' + app.key] = revision(app)
  for (const t of data.projects.find((p) => p.id === 'REVIEWS')?.items || []) {
    if (!t._review?.approved && t._review?.head && !/^DONE/.test(t.Phase))
      tags['review:' + t.Item] = revision([t.Item, t._review.head])
  }
  return tags
}
const stale = { status: 409, text: 'This selection changed. Refresh and check it again.' }
async function post(data: Snapshot, req: Request, send: typeof fetch): Promise<Result> {
  const { path, body } = req
  const input = JSON.parse(body!)
  const tags = revisions(data)
  if (!req.revision) return stale
  if (path === '/respond' || path === '/resolve') {
    const entry = data.needs.find((n) => JSON.stringify(n.ids) === JSON.stringify(input.ids))
    if (!entry) return stale
    const result = await resolveNeed(
      data,
      {
        id: entry.id,
        revision: req.revision,
        note: input.note,
        mode: path === '/resolve' ? 'resolve' : 'respond',
      },
      send,
    )
    return { status: result.ok ? 200 : 409, text: result.message }
  }
  const review = path.match(/^\/approve\?item=(review-\d+)$/)
  let action, payload
  if (review) {
    if (tags['review:' + review[1]] !== req.revision || typeof input.note !== 'string') return stale
    action = 'approve'
    const item = data.projects.find(p => p.id === 'REVIEWS')?.items.find(i => i.Item === review[1])
    payload = { note: input.note, head: item?._review?.head }
  } else if (path === '/release' || path === '/rollback') {
    const { repo, app, run_id } = input
    const a = data.releases.find((r) => r.repo === repo && r.key === app)
    if (!a || a.error || !Number.isSafeInteger(run_id) || tags['app:' + repo + '/' + app] !== req.revision) return stale
    const allowed =
      path === '/rollback'
        ? a.history?.some((h) => h.can_rerun && h.run_id === run_id)
        : a.latest?.run_id === run_id || a.prs?.some((p) => p.run?.run_id === run_id)
    if (!allowed) return stale
    action = path.slice(1)
    payload = { repo, app, run_id, revision: a.revision }
  } else throw Error('Unsupported request')
  const result = await send(origin + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Mission-Control': action },
    redirect: 'error',
    signal: AbortSignal.timeout(85000),
    body: JSON.stringify(payload),
  })
  return { status: result.status, text: await result.text() }
}

async function snapshot(send: typeof fetch) {
  const response = await get('/api', 5000, send)
  if (response.status === 503) throw new DOMException('Syncing', 'TimeoutError')
  if (!response.ok) throw Error('Panel unavailable')
  const data: Snapshot = await response.json()
  if (!Number.isFinite(data.at) || !Array.isArray(data.projects) || !Array.isArray(data.needs))
    throw Error('Invalid dashboard')
  return data
}
async function attachment(path: string, send: typeof fetch): Promise<Result> {
  const u = new URL(path, origin)
  const file = u.searchParams.get('f') || ''
  const parts = file.split('/')
  if (parts.some((s) => !s || s === '.' || s === '..')) throw Error('Invalid attachment')
  if (u.pathname === '/shot') {
    const [id, dir, item, ...rest] = parts
    const data = await snapshot(send)
    const task = data.projects.find((p) => p.id === id)?.items.find((t) => t.Item === item)
    if (dir !== 'screenshots' || !task?._shots?.includes(rest.join('/'))) throw Error('Unknown screenshot')
  } else if (parts.length !== 3 || parts[1] !== 'plans' || !file.endsWith('.md')) throw Error('Invalid plan')
  const response = await get(path, 15000, send)
  if (!response.ok) throw Error('Attachment unavailable')
  if (u.pathname === '/plan') {
    if (!response.headers.get('content-type')?.startsWith('text/markdown')) throw Error('Plan unavailable')
    return { status: 200, text: (await response.text()).slice(0, 200000) }
  }
  const mime = response.headers.get('content-type')
  if (!mime || !/^image\/(png|jpeg|gif|webp)$/.test(mime)) throw Error('Invalid screenshot')
  const image = Buffer.from(await response.arrayBuffer())
  if (image.length > 3 * 1024 * 1024) throw Error('Image too large')
  return { status: 200, text: 'data:' + mime + ';base64,' + image.toString('base64') }
}
export const isButtonAction = (path: string) => path === '/freeports' || path === '/check-reviews'
  || /^\/(agent|open|sim|testtab)\?/.test(path)

export async function dashboardRequest(req: Request, send: typeof fetch): Promise<Result> {
  const { path, body } = req
  if (typeof path !== 'string' || path.length > 4096 || path.includes('#') || path.includes('\\'))
    throw Error('Invalid path')
  if (body !== undefined) {
    if (typeof body !== 'string' || body.length > 64000) throw Error('Invalid body')
    return post(await snapshot(send), req, send)
  }
  if (path === '/api') {
    const data = await snapshot(send)
    return { status: 200, text: JSON.stringify({ ...data, _revisions: revisions(data) }) }
  }
  if (/^\/(shot|plan)\?f=/.test(path)) return attachment(path, send)
  if (!isButtonAction(path)) throw Error('Unsupported dashboard action')
  const response = await send(origin + path, {
    method: 'POST',
    headers: { 'X-Mission-Control': path.slice(1).split('?')[0] },
    redirect: 'error',
    signal: AbortSignal.timeout(path === '/freeports' ? 300000 : 90000),
  })
  return { status: response.status, text: await response.text() }
}
