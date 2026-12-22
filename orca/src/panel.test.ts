import { assert, test } from 'orca/testing'
import { createRequire } from 'node:module'
import { mount } from './dashboard.generated.js'

const { parseHTML } = createRequire(import.meta.url)('linkedom')
const run = { run_id: 42, sha: 'a', url: 'https://github.com/example/shop/actions/runs/42' }
const change = { title: 'Layout', author: 'A', merged: '2026-01-02', sha: 'a', number: 12, run }
const deployment = { sha: 'b', at: '2026-01-01', title: 'Current version', number: 10 }
const app = {
  repo: 'store',
  key: 'shop',
  name: 'Shop',
  environment: 'prod',
  live: deployment,
  latest: run,
  latest_ships: ['a', 'c'],
  prs: [change, { ...change, sha: 'c', number: 11, title: 'Checkout', run: { ...run, run_id: 41 } }],
  history: [
    {
      ...deployment,
      run_id: 39,
      target_sha: 'abcdef1',
      can_rerun: true,
      removes: [{ number: 10, title: 'Example' }],
      warnings: ['Check migrations'],
    },
    { ...deployment, run_id: 38, can_rerun: false, removes: [], warnings: [] },
  ],
}
const tick = () => new Promise((resolve) => setTimeout(resolve, 0))

test('Releases shows the actual scope, asks for confirmation and keeps rollback inside the panel', async () => {
  const page = parseHTML('<html><head></head><body></body></html>')
  Object.assign(globalThis, {
    window: page,
    document: page.document,
    ResizeObserver: class {
      observe() {}
      disconnect() {}
    },
  })
  const data = { areas: { releases: "on", team_reviews: "on" }, at: 1, projects: [], needs: [],
    releases: [structuredClone(app)], history: [] }
  const keys = new Map([['view', 'releases']])
  const questions: string[] = [],
    posts: string[] = []
  let accept = false
  const screen = mount({
    fetch: async (path: string, options: RequestInit) => {
      if (path === '/api') return Response.json(data)
      posts.push(path + ' ' + JSON.parse(String(options.body)).run_id)
      return new Response('Submitted')
    },
    confirm: async (text: string) => {
      questions.push(text)
      return accept
    },
    localStorage: {
      getItem: (key: string) => keys.get(key),
      setItem: (k: string, v: string) => keys.set(k, v),
    },
    location: { hash: '' },
    alert: () => {
      throw Error('unexpected alert')
    },
    interval: () => {},
  })
  await tick()
  const find = (s: string) => document.querySelector<HTMLElement>(s)!
  assert.equal(find('#err').textContent, '')
  const status = () => find('#updated').textContent!.split(' · ')[0]
  assert.equal(status(), 'Stale')
  data.at = Date.now() / 1000
  Object.assign(data, { watchdogAt: data.at - 601 })
  await screen.refresh()
  assert.equal(status(), 'Watchdog overdue')
  Object.assign(data, { watchdogAt: data.at, errors: { tracker: 'read failed' } })
  await screen.refresh()
  assert.equal(status(), 'Partial')
  Object.assign(data, { errors: {} })
  await screen.refresh()
  assert.equal(status(), 'Live')
  assert.equal(find('#dot').classList.contains('stale'), false)
  assert.equal(document.querySelectorAll('.relpr [data-latest]').length, 1)
  assert.equal(document.querySelectorAll('[data-upto]').length, 1)
  assert.equal(document.querySelectorAll('[data-rollback]').length, 1)
  assert.ok(find('#rollback').textContent?.includes('Check migrations'))
  find('[data-latest]').click()
  await tick()
  assert.ok(questions[0].includes('Layout') && questions[0].includes('Checkout'))
  assert.deepEqual(posts, [])
  accept = true
  for (const id of ['[data-upto]', '[data-rollback]', '[data-latest]']) {
    find(id).click()
    await tick()
  }
  assert.deepEqual(posts, ['/release 41', '/rollback 39', '/release 42'])
  assert.ok(questions[1].includes('Checkout') && !questions[1].includes('Layout'))
  assert.ok(questions[2].includes('abcdef1') && questions[2].includes('Check migrations'))
  data.releases[0].latest = { ...run, run_id: 45 }
  await screen.refresh()
  assert.ok(find('.latest [data-latest]'))
  assert.equal(document.querySelectorAll('[data-latest]').length, 1)
})

type GridResize = (rows: { target: HTMLElement; contentRect: { width: number } }[]) => void
let observed: GridResize | undefined

type Answer = (path: string) => Promise<Response> | undefined
async function replyScreen(extra: Record<string, unknown> = {}, answer: Answer = () => undefined) {
  const page = parseHTML('<html><head></head><body></body></html>')
  Object.assign(globalThis, {
    window: page,
    document: page.document,
    ResizeObserver: class {
      constructor(private callback: GridResize) {}
      observe(element: HTMLElement) {
        if (element.matches('.rev .shots')) observed = this.callback
      }
      disconnect() { observed = undefined }
    },
  })
  const need = { id: 'a', ids: ['a'], text: 'What next?', extra: [], kind: 'ask', revision: 'first' }
  const data = { areas: { releases: "on", team_reviews: "on" }, at: 1, projects: [], needs: [need], releases: [],
    history: [], ...extra }
  const keys = new Map<string, string>()
  const posts: string[] = []
  const messages: string[] = []
  const alerts: string[] = []
  const response = { status: 200 }
  const screen = mount({
    fetch: async (path: string, init: RequestInit) => {
      if (path === '/api') return Response.json(data)
      posts.push(path)
      const custom = answer(path)
      if (custom) return custom
      if (path === '/check-reviews') {
        assert.equal(init.method, 'POST')
        assert.equal(new Headers(init.headers).get('X-Mission-Control'), 'check-reviews')
        return new Response(response.status === 200 ? 'Requested' : 'Dispatcher unavailable', response)
      }
      messages.push(JSON.parse(String(init.body)).note)
      return new Response('Sent to dispatcher', response)
    },
    confirm: async () => true,
    localStorage: {
      getItem: (key: string) => keys.get(key),
      setItem: (k: string, v: string) => keys.set(k, v),
    },
    location: { hash: '' },
    alert: (text: string) => { alerts.push(text) },
    interval: () => {},
  })
  await tick()
  const field = () => document.querySelector<HTMLInputElement>('.resolve input')!
  const respond = () => document.querySelector<HTMLButtonElement>('.respond')!
  function type(value: string) {
    field().value = value
    field().dispatchEvent(new page.Event('input', { bubbles: true }))
  }
  function enter(options: Record<string, unknown> = {}) {
    const event = Object.assign(
      new page.Event('keydown', { bubbles: true, cancelable: true }),
      { key: 'Enter' },
      options,
    )
    field().dispatchEvent(event)
  }
  const status = () => document.querySelector('.resolve .rstate')?.textContent
  return { screen, data, posts, messages, alerts, field, respond, type, enter, status, need, response }
}

test('Reviews can request a scan even on an empty board and wait for confirmation', async () => {
  const check = { at: '2026-02-01 09:00', state: '' }
  const { screen, posts, response } = await replyScreen({ review_check: check })
  document.querySelector<HTMLElement>('[data-view="reviews"]')!.click()
  const button = document.querySelector<HTMLButtonElement>('#check-reviews')!
  const status = () => document.querySelector('#check-status')!.textContent!
  assert.ok(status().includes('09:00'))
  response.status = 409
  button.click()
  await tick()
  assert.equal(status(), 'Dispatcher unavailable')
  assert.equal(button.disabled, false)
  response.status = 200
  button.click()
  button.click()
  await tick()
  assert.deepEqual(posts, ['/check-reviews', '/check-reviews'])
  assert.equal(button.disabled, true)
  check.state = 'pending'
  await screen.refresh()
  assert.ok(status().includes('Waiting'))
  check.state = 'complete'
  await screen.refresh()
  assert.ok(status().includes('Check complete'))
  assert.equal(button.disabled, false)
  check.state = 'partial'
  await screen.refresh()
  assert.ok(status().includes('could not be checked'))
})

test('Reviews cannot request a scan while syncing or previewing', async () => {
  for (const extra of [{ dry: true }, { syncing: true }]) {
    const { posts } = await replyScreen(extra)
    document.querySelector<HTMLElement>('[data-view="reviews"]')!.click()
    const button = document.querySelector<HTMLButtonElement>('#check-reviews')!
    assert.equal(button.disabled, true)
    button.click()
    await tick()
    assert.deepEqual(posts, [])
  }
})

test('project switcher shows active and pending counts and links the current ID without a second heading', async () => {
  const first = { id: 'P-1', name: 'Checkout', items: [], prs: [], log: [], workers: [],
    tracker_url: 'https://linear.app/example/project/checkout' }
  const projects = [first, { ...first, id: 'P-2', name: 'Cart', active_count: 3, workers: [{ idle: false, title: 'Shop' }] }]
  const { screen } = await replyScreen({ projects,
    needs: [{ id: 'a', ids: ['a'], text: 'Continue?', project: 'P-2', extra: [], kind: 'ask' }] })
  const tabs = document.querySelectorAll<HTMLAnchorElement>('#tabs .tab')
  assert.equal(tabs.length, 2)
  assert.equal(tabs[0].getAttribute('aria-current'), 'page')
  assert.equal(tabs[1].querySelector('.warn')?.textContent, '1')
  assert.equal(tabs[1].querySelector('.count')?.textContent, '3')
  assert.equal(tabs[0].querySelector('.count'), null)
  assert.equal(tabs[1].title, 'Cart · 3 items · 1 agent · 1 pending')
  assert.ok(!tabs[1].textContent!.includes('agent'))
  assert.equal(document.querySelector('.project-ref a')?.getAttribute('href'), first.tracker_url)
  assert.equal(document.querySelector('.phead'), null)
  assert.equal(document.querySelectorAll('#tabs option').length, 2)
  projects.pop()
  await screen.refresh()
  assert.equal(document.querySelector('#tabs h2')?.textContent, 'Checkout')
  assert.equal(document.querySelector('#tabs .tab'), null)
  projects.pop()
  await screen.refresh()
  assert.ok(document.getElementById('tabs')!.hidden)
})

test('Needs you opens local plans in the viewer, including a request grouped under sign-off', async () => {
  const file = 'P-1/plans/checkout design & QA.md'
  const url = 'https://github.com/example/projects/P-1/plans/checkout.md'
  const links = ['projects/' + file, './projects/' + file, '/home/demo/projects/' + file,
    'projects/P-1/board.md', url]
  const { posts } = await replyScreen({
    needs: [{ id: 'phase', ids: ['phase', 'ask'], text: 'Sign off', kind: 'phase',
      extra: links.map(link => ({ kind: 'ask', text: 'Read this', link })) }],
  })
  const anchors = Array.from(document.querySelectorAll<HTMLAnchorElement>('.need .nw a'))
  const viewer = '/plan?f=' + encodeURIComponent(file)
  assert.deepEqual(anchors.map(a => a.getAttribute('href')), [viewer, viewer, viewer, '#P-1', url])
  assert.equal(anchors[0].textContent, 'View plan ↗')
  assert.deepEqual(posts, [])
})

test('local projects appear before the first sync and are replaced by live data', async () => {
  const { screen, data, field } = await replyScreen({
    local_only: true, syncing: true, read_only: true,
    projects: [{ id: 'shop', name: 'Shop', items: [{ Item: 'Cart <img>', Phase: 'DESIGN' }] }],
  })
  const startup = document.getElementById('startup')!
  assert.equal(startup.hidden, false)
  assert.ok(startup.textContent!.includes('Cart <img>'))
  assert.ok(startup.textContent!.includes('DESIGN'))
  assert.equal(startup.querySelector('img'), null)
  assert.equal(field(), null)
  Object.assign(data, { local_only: false, syncing: false, read_only: false, projects: [], at: Date.now() / 1000 })
  await screen.refresh()
  assert.equal(startup.hidden, true)
  assert.equal(field().disabled, false)
  assert.match(document.getElementById('updated')!.textContent!, /Live/)
})

test('a saved board shows its refresh status and cannot submit replies', async () => {
  const { field, posts, respond, type, enter } = await replyScreen({ syncing: true, read_only: true })
  assert.match(document.getElementById('updated')!.textContent!, /Refreshing/)
  assert.equal(field().disabled, true)
  type('Wait')
  enter()
  assert.equal(respond().disabled, true)
  assert.equal(document.querySelector<HTMLButtonElement>('.resolve .close')!.disabled, true)
  assert.deepEqual(posts, [])
})

test('Respond explains grouped replies in a tooltip without adding a help row', async () => {
  const { field, respond } = await replyScreen({
    needs: [{ id: 'a', ids: ['a', 'b'], text: 'What next?', extra: [], kind: 'ask' }],
  })
  const tip = document.querySelector('.reply-action [role="tooltip"]')!
  assert.equal(respond().getAttribute('aria-describedby'), tip.id)
  assert.equal(field().getAttribute('aria-describedby'), tip.id)
  assert.match(tip.textContent!, /press Enter .*clear all 2 requests/)
  assert.equal(document.querySelector('.resolve small'), null)
})

test('drafts survive tab switches and changed requests require checking before Respond', async () => {
  const { screen, posts, field, respond, type, enter, need } = await replyScreen()
  type('Hello')
  for (const name of ['history', 'projects'])
    document.querySelector<HTMLElement>('[data-view="' + name + '"]')!.click()
  assert.equal(field().value, 'Hello')
  need.revision = 'second'
  await screen.refresh()
  assert.equal(respond().disabled, true)
  assert.equal(field().value, 'Hello')
  enter()
  assert.deepEqual(posts, [])
  type('Checked')
  assert.equal(respond().disabled, false)
  respond().click()
  await tick()
  assert.deepEqual(posts, ['/respond'])
  assert.equal(field(), null)
  assert.match(document.getElementById('needs')!.textContent!, /Nothing needs you/)
})

test('Enter clears the request exactly once and a new round reappears', async () => {
  const { screen, posts, messages, field, type, enter, need } = await replyScreen()
  type('   ')
  enter()
  type('Follow up')
  enter({ isComposing: true })
  enter({ keyCode: 229 })
  enter({ repeat: true })
  assert.deepEqual(posts, [])
  enter()
  enter()
  await tick()
  assert.deepEqual(posts, ['/respond'])
  assert.deepEqual(messages, ['Follow up'])
  assert.equal(field(), null)
  await screen.refresh()
  assert.equal(field(), null)
  need.ids = ['next']
  need.id = 'next'
  await screen.refresh()
  assert.equal(field().value, '')
  assert.equal(document.querySelector('.resolve .close')?.textContent, 'Mark resolved')
})

test('Enter retains a failed reply for a deliberate retry', async () => {
  const { screen, posts, field, type, enter, status, response } = await replyScreen()
  response.status = 503
  type('Try later')
  enter()
  await tick()
  await screen.refresh()
  assert.equal(field().value, 'Try later')
  assert.ok(status()?.includes('Check before retrying'))
  assert.deepEqual(posts, ['/respond'])
})

test('a refused reply shows the reason', async () => {
  const { type, enter, status } = await replyScreen({}, async () =>
    new Response('Request changed or closed.', { status: 409 }))
  type('Go on')
  enter()
  await tick()
  assert.equal(status(), 'Request changed or closed.')
})

test('the same request id in two projects stays two requests', async () => {
  const need = { id: 'ok', ids: ['ok'], text: 'Continue?', extra: [], kind: 'ask' }
  const { posts, type, enter } = await replyScreen({ needs: [{ ...need, project: 'A' }, { ...need, project: 'B' }] })
  type('Yes')
  enter()
  await tick()
  assert.deepEqual(posts, ['/respond'])
  assert.equal(document.querySelectorAll('.resolve').length, 1)
})

test('a refresh cannot re-enable a running approval or lose its answer', async () => {
  let finish!: (response: Response) => void
  const review = { Item: 'review-7', Phase: 'READY', _review: { number: 7, title: 'Cart', head: 'abc' } }
  const { screen, posts } = await replyScreen({
    needs: [], projects: [{ id: 'REVIEWS', items: [review], workers: [], prs: [] }],
  }, () => new Promise(resolve => { finish = resolve }))
  document.querySelector<HTMLElement>('[data-view="reviews"]')!.click()
  const approve = () => document.querySelector<HTMLButtonElement>('.approve button')!
  approve().click()
  await tick()
  await screen.refresh()
  assert.equal(approve().disabled, true)
  approve().click()
  finish(new Response('Review changed.', { status: 409 }))
  await tick()
  assert.equal(document.querySelector('.approve .rstate')!.textContent, 'Review changed.')
  assert.equal(approve().disabled, false)
  approve().click()
  await tick()
  finish(new Response('Approved'))
  await tick()
  await screen.refresh()
  assert.equal(approve(), null)
  assert.deepEqual(posts, ['/approve?item=review-7', '/approve?item=review-7'])
})

test('freeing ports shows its result', async () => {
  const services = [{ state: 'STALE', ports: [4000], folder: '/shop', why: 'old', age_h: 9, pid: 1 }]
  const { posts, alerts } = await replyScreen({ services }, async () => new Response('Stopped 4000'))
  document.querySelector<HTMLElement>('[data-cleanup]')!.click()
  await tick()
  assert.deepEqual(posts, ['/freeports'])
  assert.deepEqual(alerts, ['Stopped 4000'])
})

test('links in text stay whole, never nest, and open workspaces in Orca', async () => {
  const issue_url = 'https://linear.app/x/issue/{key}'
  await replyScreen({
    repos: { a: { github: 'acme/shop', tracker: { key_pattern: '[A-Z]+-\\d+', issue_url } },
      b: { tracker: { key_pattern: 'SHOP-\\d+', issue_url } } },
    needs: [{ id: 'a', ids: ['a'], extra: [], kind: 'ask',
      text: 'SHOP-1 "https://x.com/a?b=1&c=2" (#12) <b> http://127.0.0.1:8765/open?path=%2Fshop' }],
  })
  const line = document.querySelector('.need .nw')!
  assert.deepEqual(Array.from(line.querySelectorAll('a'), a => a.getAttribute('href')), [
    'https://linear.app/x/issue/SHOP-1', 'https://x.com/a?b=1&c=2', 'https://github.com/acme/shop/pull/12',
    '/open?path=%2Fshop'])
  assert.equal(line.querySelector('a a, b'), null)
  assert.ok(line.textContent!.startsWith('SHOP-1 "x.com/a?b=1&c=2 ↗" (#12) <b> Open in Orca'))
})

test('a malformed step id or issue pattern cannot stop the page', async () => {
  const item = { Item: 'cart', Issues: 'SHOP-1', Phase: 'CHECK (a', _phase: { phase: null, unknown: 'CHECK' },
    _gates: { 'CHECK (a': { after: 'DESIGN', last: 'TODO' } } }
  await replyScreen({
    repos: { shop: { tracker: { key_pattern: '(SHOP', issue_url: 'https://example.com/{key}' } } },
    projects: [{ id: 'P', name: 'Shop', repo: 'shop', items: [item], issues: null, workers: [], prs: [], log: [] }],
  })
  assert.equal(document.querySelector('#err')!.textContent, '')
  assert.ok(document.querySelector('.box'))
})

test('the pipeline marks the step that the server found, also an added one', async () => {
  const phase_table = { order: ['DESIGN', 'BUILDING', 'DONE'], steps: [{ name: 'DESIGN', driver: 'WORKER' }] }
  const project = { id: 'P', name: 'Shop', repo: 'shop', issues: null, workers: [], prs: [], log: [] }
  const item = { Item: 'cart', Phase: 'BUILDING', _phase: { phase: 'BUILDING' } }
  await replyScreen({ phase_table, projects: [{ ...project, items: [item] }] })
  const now = () => document.querySelector('.dn.now')!.textContent
  assert.equal(now(), 'build')
  const added = { Item: 'cart', Phase: 'COPY_CHECK', _phase: { phase: null, unknown: 'COPY_CHECK' },
    _gates: { COPY_CHECK: { after: 'BUILDING', label: 'copy check', last: 'TODO' } } }
  await replyScreen({ phase_table, projects: [{ ...project, items: [added] }] })
  assert.equal(now(), 'copy check')
})

test('a card takes its title from any tracker key and reads a custom step as words', async () => {
  const item = { Item: 'cart', Issues: '#12', Phase: 'MY_LONG_STEP', _phase: { phase: 'MY_LONG_STEP' } }
  await replyScreen({
    repos: { shop: { github: 'acme/shop', tracker: {
      key_pattern: '#\\d+', issue_url: 'https://github.com/acme/shop/issues/{key}' } } },
    projects: [{ id: 'P', name: 'Shop', repo: 'shop', items: [item], workers: [], prs: [], log: [],
      issues: [{ key: '#12', title: 'Faster cart', state: 'IN_PROGRESS',
        url: 'https://github.com/acme/shop/issues/12' }] }],
  })
  assert.equal(document.querySelector('.box .name')!.textContent, 'Faster cart')
  assert.equal(document.querySelector('.box .pill.sp')!.textContent, 'my long step')
})

test('Releases retains the responsible agent and falls back to the dispatcher after teardown', async () => {
  const workers = [{ tab: 'agent-1', item: 'checkout', title: 'checkout: QA', live: 'live', idle: false }]
  const { screen, field } = await replyScreen({
    dispatcher: 'desk',
    projects: [
      {
        id: 'SHOP',
        show_tab: false,
        items: [{ Item: 'checkout', PR: '#1234' }],
        workers,
        prs: [{ number: 1234, title: 'Cart layout' }],
      },
    ],
    needs: [
      {
        id: 'one',
        ids: ['one'],
        project: 'SHOP',
        item: 'checkout',
        get agent() { return workers[0]?.tab || '' },
        text: 'Decide the release',
        extra: [],
        kind: 'ask',
      },
    ],
  })
  document.querySelector<HTMLElement>('[data-view="releases"]')!.click()
  const link = () => document.querySelector('.need .talk')?.getAttribute('href')
  assert.equal(link(), '/agent?terminal=agent-1')
  assert.ok(document.querySelector('.need')?.textContent?.includes('Cart layout'))
  assert.match(field().placeholder, /agent and dispatcher/)
  workers.length = 0
  await screen.refresh()
  assert.equal(link(), '/agent?terminal=desk')
  assert.equal(field().placeholder, 'Reply to dispatcher')
})

test('Reviews shows a single responsive row before a folded guide and preserves disclosure choices', async () => {
  const review = {
    Item: 'review-1234', Phase: 'READY', PR: '#1234',
    _review: { number: 1234, title: 'Update checkout', guide: '## My take\nLooks good.' },
    _shots: ['a.png', 'b.png', 'c.png', 'd.png'],
  }
  const { screen, posts } = await replyScreen({
    projects: [{ id: 'REVIEWS', items: [review], workers: [], prs: [] }],
    needs: [],
  })
  let columns = 2
  const grid = () => document.querySelector<HTMLElement>('.rev .shots')!
  const more = () => document.querySelector<HTMLButtonElement>('.review-more')!
  const guide = () => document.querySelector('details[data-k="1234-guide"]')!
  const visible = () => grid().querySelectorAll('a:not([hidden])').length
  const resize = () => observed?.([{ target: grid(), contentRect: { width: 400 } }])
  const previous = globalThis.getComputedStyle
  globalThis.getComputedStyle = () =>
    ({ gridTemplateColumns: Array(columns).fill('180px').join(' ') }) as CSSStyleDeclaration
  try {
    document.querySelector<HTMLElement>('[data-view="reviews"]')!.click()
    assert.ok(document.querySelector('.rev')!.innerHTML.indexOf('class="shots"') <
      document.querySelector('.rev')!.innerHTML.indexOf('Review guide'))
    assert.ok(!guide().hasAttribute('open'))
    resize()
    assert.equal(visible(), 2)
    assert.equal(more().textContent, 'Show 2 more')
    more().click()
    assert.equal(visible(), 4)
    guide().setAttribute('open', '')
    await screen.refresh()
    resize()
    assert.equal(visible(), 4)
    assert.ok(guide().hasAttribute('open'))
    more().click()
    columns = 1
    resize()
    assert.equal(visible(), 1)
    assert.equal(grid().querySelectorAll('a').length, 4)
    columns = 4
    resize()
    assert.ok(more().hidden)
    assert.deepEqual(posts, [])
  } finally {
    globalThis.getComputedStyle = previous
  }
})

test('Autonomous shows the approved scope and starts only once on request', async () => {
  const { offerAutomation } = await import('./setup')
  const page = parseHTML('<html><body><div id="dry"></div></body></html>')
  Object.assign(globalThis, { window: page, document: page.document })
  const starts: string[] = []
  offerAutomation({ revision: 'abc', repos: ['sample/shop'], writes: ['push', 'tracker'] },
    async revision => { starts.push(revision); return '' })
  const text = document.body.textContent!
  assert.match(text, /sample\/shop/)
  assert.match(text, /push code and update issues/)
  assert.ok(!text.includes('merge approved changes'))
  assert.deepEqual(starts, [])
  const start = document.querySelector('button')!
  assert.equal(start.textContent, 'Start Autonomous')
  start.click()
  start.click()
  await tick()
  assert.deepEqual(starts, ['abc'])
  assert.equal(start.disabled, true)
})

test('Setup is the only control before configuration and yields to the dashboard automatically', async () => {
  const { onboard } = await import('./setup')
  const page = parseHTML('<html><head></head><body></body></html>')
  Object.assign(globalThis, { window: page, document: page.document })
  let started = 0, mounted = 0
  await onboard(async () => ({ state: started ? 'ready' : 'projects' }), async () => { started++; return '' },
    () => { mounted++; document.body.replaceChildren() }, 1)
  assert.equal(started, 0)
  assert.equal(mounted, 0)
  assert.equal(document.querySelectorAll('button').length, 1)
  assert.equal(document.querySelector('button')!.textContent, 'Setup')
  document.querySelector('button')!.click()
  await tick()
  assert.equal(started, 1)
  assert.equal(mounted, 1)
})

test('the setup screen follows a changed state', async () => {
  const { onboard } = await import('./setup')
  const page = parseHTML('<html><head></head><body></body></html>')
  Object.assign(globalThis, { window: page, document: page.document })
  const states = ['error', 'new', 'ready']
  const notes: string[] = []
  await new Promise<void>(resolve => void onboard(async () => {
    notes.push(document.querySelector('p')?.textContent || '')
    return { state: states.shift()! }
  }, async () => '', () => resolve(), 1))
  assert.match(notes[1], /Python 3.11/)
  assert.match(notes[2], /find your repository/)
})

test('boards without tracker projects show distinct issue links and direct agent activity', async () => {
  const item = { Item: 'checkout', Issues: 'SHOP-1, SHOP-1', Phase: 'DESIGN', _phase: { phase: 'DESIGN' },
    _session: { at: Date.now(), newer: true, state: 'done' } }
  const p = { id: 'P', name: 'Checkout', repo: 'shop', items: [item], issues: null, workers: [], prs: [], log: [] }
  await replyScreen({ projects: [p], repos: { shop: { tracker: {
    key_pattern: 'SHOP-\\d+', issue_url: 'https://example.com/issues/{key}' } } } })
  assert.equal(document.querySelectorAll('.issues a').length, 1)
  assert.equal(document.querySelector('.issues a')?.getAttribute('href'), 'https://example.com/issues/SHOP-1')
  assert.ok(document.body.textContent?.includes('Newer than board update'))
  assert.ok(!document.body.textContent?.includes('cannot be read'))
  await replyScreen({ projects: [{ ...p, tracker_project: 'tracker-id' }] })
  assert.ok(document.querySelector('.issues')?.textContent?.includes('cannot be read'))
})

test('plans, guides and requests keep ordinary URLs and reject unsupported schemes', async () => {
  const links = ['javascript:void', 'Data:text/plain,example', 'file:///local', '//other.invalid/path',
    'http://localhost:9000/', 'https://example.org/a?x=1&y=2', '../guide', '#step']
  const guide = '## First look\n' + links.map((url, i) => '[Link' + i + '](' + url + ')').join(' ') +
    '\n\n<aside>plain text</aside>\n\n![image](data:text/plain,example)'
  const review = { Item: 'review-7', Phase: 'READY', PR: '#7', _review: { number: 7, title: 'Cart', guide } }
  const { screen } = await replyScreen({
    projects: [{ id: 'REVIEWS', items: [review], workers: [], prs: [] }],
    needs: [{ id: 'ask', ids: ['ask'], text: 'Read', kind: 'ask',
      extra: links.map(link => ({ kind: 'ask', text: 'Read this', link })) }],
  })
  const targets = (root: ParentNode, selector: string) =>
    Array.from(root.querySelectorAll(selector), a => a.getAttribute('href'))
  assert.deepEqual(targets(document, '.need .nw a'), links.slice(4))
  const plan = document.createElement('div')
  plan.innerHTML = screen.renderMarkdown(guide)
  assert.deepEqual(targets(plan, 'a'), links.slice(4))
  assert.equal(plan.querySelector('aside, img'), null)
  assert.ok(plan.textContent?.includes('<aside>plain text</aside>'))
  document.querySelector<HTMLElement>('[data-view="reviews"]')!.click()
  assert.deepEqual(targets(document, '.rev .guide a'), links.slice(4))
})

test('a screenshot opens full size, steps through its own row and closes with Escape', async () => {
  const item = { Item: 'cart', Phase: 'BUILDING', _phase: { phase: 'BUILDING' },
    _shots: ['01-home_page.png', '02-cart.png'] }
  await replyScreen({ projects: [{ id: 'P', name: 'Shop', items: [item], workers: [], prs: [], log: [] }] })
  const caption = () => document.querySelector('.lbtools span')!.textContent
  const key = (name: string) => document.dispatchEvent(
    Object.assign(new window.Event('keydown', { cancelable: true }), { key: name }))
  document.querySelector<HTMLElement>('.shots a img')!.click()
  const box = document.querySelector('#lightbox')!
  assert.ok(box.classList.contains('on'))
  assert.equal(caption(), 'home page · 1 / 2')
  key('ArrowRight')
  assert.equal(caption(), 'cart · 2 / 2')
  key('ArrowRight')
  assert.equal(caption(), 'home page · 1 / 2')
  document.querySelector<HTMLElement>('.lbzoom')!.click()
  assert.ok(document.querySelector('.lbimage')!.classList.contains('zoom'))
  assert.ok(box.classList.contains('on'))
  key('Escape')
  assert.ok(!box.classList.contains('on'))
})

test('History, outside writes and local servers are listed with their state', async () => {
  await replyScreen({
    history: [{ name: 'Shop', active: true, items: [
      { item: 'cart_totals', prs: [4], issues: [], done: '2026-01-02' },
      { item: 'late', prs: [], issues: [], pending: true }] }],
    actions: [{ at: '2026-01-02T10:00:00', kind: 'push', argv: ['git', 'push'], item: 'cart', exit_code: 1 }],
    services: [{ state: 'STALE', why: 'Its workspace is gone', ports: [3000], folder: '/tmp/app', age_h: 2, pid: 7 }],
    docker: [{ name: 'db', count: 1, ports: [5432] }],
  })
  assert.ok(document.querySelector('#actions')!.textContent!.includes('exit 1'))
  assert.ok(document.querySelector('.svchead')!.textContent!.includes('1 dev server · 1 Docker container'))
  assert.ok(document.querySelector('[data-cleanup]')!.textContent!.includes('Free 1 stale port'))
  document.querySelector<HTMLElement>('[data-view="history"]')!.click()
  const rows = Array.from(document.querySelectorAll('#histlist .relpr'), row => row.textContent!)
  assert.ok(rows[0].includes('Cart totals') && rows[0].includes('#4') && rows[0].includes('finished 2026-01-02'))
  assert.ok(rows[1].includes('verification pending'))
})

test('a link that Orca does not answer says so and can be used again', async () => {
  const { alerts } = await replyScreen({ dispatcher: 'desk' }, () => Promise.reject(Error('no connection')))
  const link = document.querySelector<HTMLElement>('.talk')!
  link.click()
  assert.ok(link.querySelector('.spin'))
  await tick()
  assert.ok(alerts[0].startsWith('Mission Control did not answer'))
  assert.ok(!link.querySelector('.spin'))
})

test('two PRs that ship in one run get one button, on the newest', async () => {
  const other = { ...run, run_id: 41 }
  const prs = [change, ...['c', 'd'].map(sha => ({ ...change, sha, run: other, no_run: 'ships above' }))]
  await replyScreen({ releases: [{ ...app, prs }] })
  document.querySelector<HTMLElement>('[data-view="releases"]')!.click()
  assert.deepEqual(Array.from(document.querySelectorAll('#rellist .relpr .acts'), cell => cell.textContent!.trim()),
    ['Release latest', 'Release up to here', 'ships above'])
})

test('a refresh without a change keeps the project tabs, so that focus and an open select stay', async () => {
  const projects = ['A', 'B'].map(id => ({ id, name: id, items: [], workers: [], prs: [], log: [] }))
  const { screen } = await replyScreen({ projects })
  const tab = document.querySelector('.tab')
  await screen.refresh()
  assert.ok(document.querySelector('.tab') === tab)
})
