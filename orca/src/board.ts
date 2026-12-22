import { actionTimeout, origin, type Request, type Result } from './protocol'

type Snapshot = {
  at: number
  repos?: Record<string, { tracker?: { issue_url?: string } | null }>
  projects: { id: string; items: { Item: string; _shots?: string[] }[] }[]
}

function get(path: string, timeout: number, send: typeof fetch) {
  return send(origin + path, { redirect: 'error', signal: AbortSignal.timeout(timeout) })
}

// A custom tracker handler names its own site. Only that exact host may open besides the built-in ones.
export function trackerHosts(data: Pick<Snapshot, 'repos'>) {
  return Object.values(data.repos || {}).flatMap(({ tracker }) =>
    tracker?.issue_url && URL.canParse(tracker.issue_url) ? [new URL(tracker.issue_url).host] : [])
}

async function snapshot(send: typeof fetch) {
  const response = await get('/api', 5000, send)
  if (response.status === 503) throw new DOMException('Syncing', 'TimeoutError')
  if (!response.ok) throw Error('Panel unavailable')
  const data: Snapshot = await response.json()
  if (!Number.isFinite(data.at) || !Array.isArray(data.projects)) throw Error('Invalid dashboard')
  return data
}

async function screenshot(path: string, file: string, send: typeof fetch): Promise<Result> {
  const [project, folder, item, ...rest] = file.split('/')
  const { projects } = await snapshot(send)
  const row = projects.find(p => p.id === project)?.items.find(i => i.Item === item)
  if (folder !== 'screenshots' || !row?._shots?.includes(rest.join('/'))) throw Error('Unknown screenshot')
  const response = await get(path, 15000, send)
  const mime = response.headers.get('content-type') || ''
  if (!response.ok || !/^image\/(png|jpeg|gif|webp)$/.test(mime)) throw Error('Invalid screenshot')
  const image = Buffer.from(await response.arrayBuffer())
  if (image.length > 3 * 1024 * 1024) throw Error('Image too large')
  return { status: 200, text: 'data:' + mime + ';base64,' + image.toString('base64') }
}

async function plan(path: string, file: string, send: typeof fetch): Promise<Result> {
  if (!/^[^/]+\/plans\/[^/]+\.md$/.test(file)) throw Error('Invalid plan')
  const response = await get(path, 15000, send)
  if (!response.ok || !response.headers.get('content-type')?.startsWith('text/markdown'))
    throw Error('Plan unavailable')
  return { status: 200, text: (await response.text()).slice(0, 200000) }
}

export const isAction = (path: string) =>
  /^\/(respond|resolve|release|rollback|freeports|check-reviews|approve\?item=review-\d+|(agent|open|sim|testtab)\?.*)$/
    .test(path)

// The collector compares each action with the revision that the page showed. This side only limits what may be asked.
async function act({ path, body }: Request, send: typeof fetch): Promise<Result> {
  if (body !== undefined && (typeof body !== 'string' || body.length > 64000)) throw Error('Invalid body')
  const response = await send(origin + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Mission-Control': path.slice(1).split('?')[0] },
    redirect: 'error',
    signal: AbortSignal.timeout(actionTimeout),
    body,
  })
  return { status: response.status, text: await response.text() }
}

export async function dashboardRequest(request: Request, send: typeof fetch): Promise<Result> {
  const { path } = request
  if (typeof path !== 'string' || path.length > 4096 || /[#\\]/.test(path)) throw Error('Invalid path')
  if (path === '/api') return { status: 200, text: JSON.stringify(await snapshot(send)) }
  if (isAction(path)) return act(request, send)
  const url = new URL(path, origin), file = url.searchParams.get('f') || ''
  if (file.split('/').some(part => !part || part === '.' || part === '..')) throw Error('Invalid attachment')
  if (path.startsWith('/shot?')) return screenshot(path, file, send)
  if (path.startsWith('/plan?')) return plan(path, file, send)
  throw Error('Unsupported dashboard request')
}
