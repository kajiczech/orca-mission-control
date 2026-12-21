import { onboard, offerAutomation } from './setup'
import { mount } from './dashboard.generated.js'
import { button, div, el } from './dom'
import { origin, type Action, type Request } from './protocol'

const dashboard = window as Window & { lastData?: { _revisions?: Record<string, string> } }
const bridge = window.orca.plugin
const request = (input: Request) =>
  bridge.request('dashboard.request', input, { timeoutMs: input.path === '/freeports' ? 310000 : 95000 })
const storage = (() => {
  try {
    return window.localStorage
  } catch {
    const memory = new Map<string, string>()
    return {
      getItem: (key: string) => memory.get(key) || null,
      setItem: (key: string, value: string) => memory.set(key, value),
    }
  }
})()
const location = {
  origin,
  get hash() {
    return ''
  },
  set hash(id: string) {
    storage.setItem('project', decodeURIComponent(id.replace(/^#/, '')))
    redraw()
  },
}
function redraw() {
  const data = dashboard.lastData
  if (data) app.redraw()
}

const style = el(
  'style',
  '',
  `
dialog{padding:18px;border:1px solid var(--edge);background:var(--card);color:var(--fg);border-radius:12px;width:min(92vw,640px);max-height:90vh}
dialog::backdrop{background:#080a0fbb}
dialog .body{white-space:pre-wrap;overflow:auto;max-height:68vh;font-size:13px;margin:12px 0}
dialog .guide{max-height:72vh;overflow:auto;margin-top:12px}
dialog .acts{justify-content:flex-end}
#dry:has(button){background:var(--card);color:var(--fg);border:1px solid var(--edge);padding:16px}
#dry p{margin:8px 0 12px;color:var(--muted)}
#dry button{background:var(--action);color:var(--on-action);padding:7px 12px}
.paneltools{display:flex;gap:6px;flex-wrap:wrap}
.paneltools button{font-size:12px;padding:5px 9px}
.paneltools [hidden]{display:none}

@media(max-width:670px){.paneltools{order:2;width:100%}}
@media(min-width:901px) and (max-width:1100px){.views{order:3;flex-basis:100%;margin-left:0}}
.shots img:not([src]){background:var(--soft)}
`,
)
function modal(title: string, content: HTMLElement, action?: string) {
  return new Promise<boolean>((resolve) => {
    const dialog = el('dialog', '')
    const close = button(action ? 'Cancel' : 'Close', () => dialog.close('cancel'))
    const yes = action && button(action, () => dialog.close('yes'), 'go')
    dialog.append(el('h3', '', title), content, div('acts', close, yes))
    dialog.onclose = () => {
      dialog.remove()
      resolve(dialog.returnValue === 'yes')
    }
    document.body.append(dialog)
    dialog.showModal()
    close.focus()
  })
}
const alert = (message: string) => modal('Mission Control', div('body', message))
const confirm = (message: string) =>
  modal(
    'Confirm action',
    div('body', message),
    message.startsWith('Approve')
      ? 'Approve on GitHub'
      : message.startsWith('Roll back')
        ? 'Start rollback'
        : 'Release to production',
  )

async function open(action: Action) {
  try {
    const status = await bridge.request('open', action, { timeoutMs: 45000 })
    if (status) await alert(status)
  } catch {
    await alert(action.kind === 'desk'
      ? 'Could not open Front Desk. Check your default agent in Orca Settings → Agents and its terminal setup.'
      : 'Orca could not open this selection. Check your workspace and try again.')
  }
}
function revision(path: string, body: string) {
  const tags = dashboard.lastData?._revisions || {}
  const input = JSON.parse(body)
  if (input.ids) return tags['need:' + JSON.stringify(input.ids)]
  if (input.app) return tags['app:' + input.repo + '/' + input.app]
  return tags['review:' + new URL(path, origin).searchParams.get('item')]
}

let reading = false
async function api(path: string, init?: RequestInit) {
  const body = typeof init?.body === 'string' ? init.body : undefined
  const read = path === '/api'
  if (read) reading = true
  try {
    const result = await request(body ? { path, body, revision: revision(path, body) } : { path })
    if (read && result.status === 428) {
      window.location.reload()
      throw Error('Setup required')
    }
    return new Response(result.text, { status: result.status })
  } catch {
    if (read) throw Error('The panel could not refresh. Retrying automatically.')
    return new Response('Could not confirm the result. Check the current state before retrying.', {
      status: 503,
    })
  } finally {
    if (read) reading = false
  }
}
const tools = div('paneltools', button('Open Front Desk', () => open({ kind: 'desk' }), 'go'))

let app: ReturnType<typeof mount>
function start() {
  app = mount({
    fetch: api,
    localStorage: storage,
    location,
    confirm,
    alert,
    interval: (refresh: () => void, ms: number) =>
      setInterval(() => {
        if (!reading && !document.querySelector('dialog[open],#lightbox.on,.rstate.wait,.astate .spin'))
          void refresh()
      }, ms),
  })
  document.head.append(style)
  document.querySelector('h1')!.after(tools)
  document.addEventListener('click', links)
}
void onboard(
  () => bridge.request('status', null),
  () => bridge.request('open', { kind: 'setup' }, { timeoutMs: 45000 }),
  plan => {
    start()
    if (plan) offerAutomation(plan, revision => bridge.request('startAutomation', { revision }, { timeoutMs: 45000 }))
  },
)

// Only the dashboard's fixed local routes are forwarded to the worker.
document.addEventListener('click', async (e) => {
  if ((e.target as Element).closest('[data-cleanup]')) {
    e.preventDefault()
    e.stopImmediatePropagation()
    if (await modal('Free stale ports', div('body', 'Stop the stale development servers listed here?'), 'Free ports')) {
      const result = await request({path: '/freeports'}).catch(() => null)
      await alert(result?.text || 'Could not confirm cleanup.')
    }
    return
  }
}, true)
async function links(e: MouseEvent) {
  const a = (e.target as Element).closest('a')
  if (!a || e.defaultPrevented) return
  e.preventDefault()
  const href = a.getAttribute('href') || ''
  try {
    if (href.startsWith('#')) {
      location.hash = href
      return
    }
    if (href.startsWith('/plan?')) {
      const md = await request({ path: href })
      const content = div('guide')
      content.innerHTML = app.renderMarkdown(md.text)
      await modal('Plan and review', content)
    } else if (href.startsWith(origin + '/open?')) {
      await api(href.slice(origin.length))
    } else await open({ kind: 'link', url: href })
  } catch {
    await alert('This selection is unavailable. Refresh and try again.')
  }
}

// Cache only visible board attachments, reusing their pixels across 15-second renders.
const images = new Map<string, Promise<string>>()
let active = 0
const queue: HTMLImageElement[] = []
function drain() {
  while (active < 3 && queue.length) {
    const image = queue.shift()!
    if (!image.isConnected) continue
    const path = image.dataset.shot!
    active++
    const source = images.get(path) || request({ path }).then((r) => r.text)
    images.set(path, source)
    source
      .then(
        (url) => {
          image.src = url
        },
        () => {
          images.delete(path)
          image.alt = 'Preview unavailable'
        },
      )
      .finally(() => {
        active--
        drain()
      })
  }
}
new MutationObserver(() => {
  const nodes = Array.from(document.querySelectorAll<HTMLImageElement>('.shots img[data-shot]'))
  const current = new Set(nodes.map((n) => n.dataset.shot))
  for (const path of images.keys()) if (!current.has(path)) images.delete(path)
  for (const img of nodes)
    if (!img.dataset.requested) {
      img.dataset.requested = 'yes'
      queue.push(img)
    }
  drain()
}).observe(document.body, { subtree: true, childList: true })
