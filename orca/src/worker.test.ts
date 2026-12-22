import { assert, mockHost, mountWorker, test } from 'orca/testing'
import type { OrcaWorkerApi } from 'orca/worker'
import { frontDesk, open } from './worker'
import { home, localOrca } from './runtime'
import { origin } from './protocol'
import { dashboardRequest, revisions, trackerHosts, type Snapshot } from './board'
import { showLink } from './browser'

async function harness(titles: string[] = [], truncated = false) {
  const host = mockHost({
    results: {
      'terminal.list': { terminals: titles.map((title, i) => ({ title, id: String(i) })), truncated },
      'terminal.create': { terminalId: 'new' },
      'agent.launch': { terminalId: 'native' },
    },
  })
  let api!: OrcaWorkerApi
  const worker = await mountWorker(
    {
      default(orca) {
        api = orca
      },
    },
    { host },
  )
  return { api, worker, host, creates: () => host.callsOf('terminal.create') as {command: string}[] }
}

const local = { id: 'home', path: '/local', name: 'local', kind: 'worktree' as const, hostId: 'local', branch: 'main' }
const target = { ...local, candidate: '/checkout', rows: [local], truncated: false }
const prepareDesk = async () => ({ agent: 'gemini', prompt: 'Read the instructions' })

test('reuses the front desk and refuses ambiguous or incomplete lists', async () => {
  for (const [titles, truncated] of [
    [['mission-control-dispatcher', 'Mission Control · Front Desk'], false],
    [['Mission Control · Front Desk', 'Mission Control · Front Desk'], false],
    [[], true],
  ] as const) {
    const { api, worker, creates } = await harness([...titles], truncated)
    if (titles[0] === 'mission-control-dispatcher') assert.equal((await frontDesk(api, target, true, prepareDesk)).terminalId, '1')
    else await assert.rejects(frontDesk(api, target, false, prepareDesk), /uniquely/)
    assert.deepEqual(creates(), [])
    await worker.deactivate()
  }
})

test('opening Front Desk upgrades a fixed dry session once without sending it commands', async () => {
  const { api, worker, host } = await harness(['Mission Control · Front Desk'])
  await api.storage.set('frontDesk', { home, workspaceId: target.id, terminalId: '0' })
  assert.equal((await frontDesk(api, target, false, prepareDesk)).terminalId, 'native')
  host.respond('terminal.list', { terminals: [{ id: 'native', title: 'Desk' }], truncated: false })
  assert.equal((await frontDesk(api, target, false, prepareDesk)).terminalId, 'native')
  assert.equal(host.callsOf('agent.launch').length, 1)
  assert.deepEqual(host.callsOf('terminal.sendText'), [])
  await worker.deactivate()
})

test('Orca launches the default and reuses the saved terminal after a rename or workspace switch', async () => {
  const { api, worker, host, creates } = await harness(['mission-control-dispatcher'])
  const desk = await frontDesk(api, target, false, prepareDesk)
  assert.equal(desk.terminalId, 'native')
  assert.deepEqual(host.callsOf('agent.launch'), [{ workspaceId: 'home', ...await prepareDesk() }])
  host.respond('terminal.list', { terminals: [{ id: 'native', title: 'Agent chose this title' }], truncated: false })
  const next = await frontDesk(api, { ...target, id: 'other' }, false, async () => { throw Error('duplicate launch') })
  assert.equal(next.workspace.id, 'home')
  assert.equal(next.terminalId, 'native')
  assert.equal(host.callsOf('agent.launch').length, 1)
  assert.deepEqual(creates(), [])
  await worker.deactivate()
})

test('rechecks the default after a closed desk and never substitutes another agent on failure', async () => {
  const { api, worker, host, creates } = await harness()
  await frontDesk(api, target, false, prepareDesk)
  await assert.rejects(frontDesk(api, target, false, async () => { throw Error('no default') }), /no default/)
  assert.equal(host.callsOf('agent.launch').length, 1)
  const updated = { agent: 'pi', prompt: 'Front Desk' }
  await frontDesk(api, target, false, async () => updated)
  assert.deepEqual(host.callsOf('agent.launch')[1], { workspaceId: 'home', ...updated })
  assert.deepEqual(creates(), [])
  await worker.deactivate()
})

test('an incomplete list never starts a duplicate desk after the title changes', async () => {
  const { api, worker, host } = await harness()
  await frontDesk(api, target, false, prepareDesk)
  host.respond('terminal.list', { terminals: [], truncated: true })
  await assert.rejects(frontDesk(api, target, false, prepareDesk), /Incomplete/)
  await assert.rejects(frontDesk(api, { ...target, rows: [], truncated: true }, false, prepareDesk), /Incomplete/)
  assert.equal(host.callsOf('agent.launch').length, 1)
  await worker.deactivate()
})

test('repository links open in Orca and reject unexpected origins and schemes', async () => {
  const calls: string[][] = []
  const call = async (...args: string[]) => {
    calls.push(args)
  }
  const base = 'https://github.com/example/shop/'
  for (const url of [
    'file:///tmp/test',
    'javascript:alert(1)',
    'https://github.com.invalid/example/shop/pull/12',
  ])
    await assert.rejects(showLink('/home', url, call))
  for (const suffix of ['pull/12', 'commit/123abcd', 'actions/runs/42'])
    await showLink('/home', base + suffix, call)
  assert.equal(calls.length, 3)
})

test('a custom tracker opens on its own host only', async () => {
  const calls: string[][] = []
  const call = async (...args: string[]) => { calls.push(args) }
  const hosts = trackerHosts({ repos: {
    shop: { tracker: { issue_url: 'https://acme.atlassian.net/browse/{key}' } },
    docs: { tracker: {} }, api: { tracker: null }, old: { tracker: { issue_url: 'not a url' } },
  } })
  assert.deepEqual(hosts, ['acme.atlassian.net'])
  await showLink('/home', 'https://acme.atlassian.net/browse/SHOP-1', call, 8765, hosts)
  for (const url of ['http://acme.atlassian.net/browse/SHOP-1', 'https://other.atlassian.net/browse/SHOP-1',
    'https://user:pass@acme.atlassian.net/browse/SHOP-1'])
    await assert.rejects(showLink('/home', url, call, 8765, hosts))
  assert.equal(calls.length, 1)
})
const data: Snapshot = {
  at: 1,
  needs: [],
  history: [],
  projects: [
    {
      id: 'REVIEWS',
      name: 'Reviews',
      items: [
        { Item: 'review-12', Phase: 'READY', _review: { number: 12, head: 'abc' }, _shots: ['web/demo.png'] },
      ],
    },
  ],
  releases: [
    {
      repo: 'store',
      key: 'shop',
      latest: { run_id: 42 },
      prs: [{ run: { run_id: 41 } }],
      history: [
        { run_id: 39, can_rerun: true },
        { run_id: 38, can_rerun: false },
      ],
    },
  ],
}
function server() {
  const actions: string[] = []
  const send: typeof fetch = async (url, init) => {
    if (url === origin + '/api') return Response.json(data)
    if (String(url).startsWith(origin + '/shot?'))
      return new Response('test', { headers: { 'content-type': 'image/png' } })
    assert.equal(init?.method, 'POST')
    assert.equal(init?.redirect, 'error')
    actions.push(new Headers(init?.headers).get('X-Mission-Control')!)
    return new Response('ok')
  }
  return { actions, send }
}
test('review checks use a fixed local POST without caller-supplied arguments', async () => {
  const { actions, send } = server()
  await assert.rejects(dashboardRequest({ path: '/check-reviews?to=other' }, send))
  assert.equal((await dashboardRequest({ path: '/check-reviews', body: '{}' }, send)).status, 409)
  await dashboardRequest({ path: '/check-reviews' }, send)
  assert.deepEqual(actions, ['check-reviews'])
})
test('deployment, rollback and approval are scoped to displayed, unchanged, eligible targets', async () => {
  const { actions, send } = server()
  const tags = revisions(data)
  const run = (path: string, run_id: number, revision = tags['app:store/shop']) =>
    dashboardRequest({ path, body: JSON.stringify({ repo: 'store', app: 'shop', run_id }), revision }, send)
  for (const result of [
    await run('/release', 42, 'changed'),
    await dashboardRequest({ path: '/release', body: JSON.stringify({ repo: 'other', app: 'shop', run_id: 42 }),
      revision: tags['app:store/shop'] }, send),
    await run('/rollback', 38),
    await run('/rollback', 42),
    await run('/release', 39),
  ])
    assert.equal(result.status, 409)
  const approve = { path: '/approve?item=review-12', body: '{"note":"Reviewed"}' }
  assert.equal((await dashboardRequest({ ...approve, revision: 'old' }, send)).status, 409)
  assert.deepEqual(actions, [])
  await run('/release', 42)
  await run('/release', 41)
  await run('/rollback', 39)
  await dashboardRequest({ ...approve, revision: tags['review:review-12'] }, send)
  assert.deepEqual(actions, ['release', 'release', 'rollback', 'approve'])
})
test('all Orca navigation buttons use authenticated POSTs', async () => {
  const { actions, send } = server()
  for (const route of ['open', 'testtab', 'agent', 'sim'])
    await dashboardRequest({ path: '/' + route + '?p=x' }, send)
  assert.deepEqual(actions, ['open', 'testtab', 'agent', 'sim'])
})

test('plans cross the panel bridge as Markdown without scraping HTML', async () => {
  const path = '/plan?f=DEMO/plans/notes.md'
  const text = '# A plan with <literal> text'
  const response = (type: string) => async () => new Response(text, { headers: { 'Content-Type': type } })
  assert.equal((await dashboardRequest({ path }, response('text/markdown; charset=utf-8'))).text, text)
  await assert.rejects(dashboardRequest({ path }, response('text/html')))
})

test('attachments stay scoped to the current card and routes are constrained', async () => {
  const { send } = server()
  const path = '/shot?f=REVIEWS/screenshots/review-12/web/demo.png'
  assert.equal((await dashboardRequest({ path }, send)).text, 'data:image/png;base64,dGVzdA==')
  for (const invalid of [
    'https://outside.test/api',
    '//outside.test',
    '/release',
    '/plan?f=../file.md',
    path + 'x',
    path.replace('/web/', '/../'),
  ])
    await assert.rejects(dashboardRequest({ path: invalid }, send))
})

test('Setup uses the focused local checkout once, never sends text or starts a service', async () => {
  const path = "/sample/Alex's app"
  const host = mockHost({ results: {
    'workspace.list': { workspaces: [{ id: 'here', kind: 'worktree', hostId: 'local', path, name: 'app', branch: 'trunk' }], truncated: false },
    'workspace.readContext': {workspaceId: 'here', displayName: 'app', branch: 'trunk', terminals: []},
    'terminal.list': { terminals: [], truncated: false },
    'agent.launch': {terminalId: 'fresh'},
    'terminal.focus': {focused: true},
  }})
  let api!: OrcaWorkerApi
  const worker = await mountWorker({ default(orca) { api = orca } }, {host})
  const requested: boolean[] = []
  const result = await open(api, {kind: 'setup'}, async prepare => {
    requested.push(Boolean(prepare))
    return {state: 'projects'}
  }, async (setup, candidate) => {
    assert.ok(setup)
    assert.equal(candidate, path)
    return prepareDesk()
  })
  assert.equal(result, '')
  assert.deepEqual(requested, [true])
  assert.deepEqual(host.callsOf('agent.launch'), [{workspaceId: 'here', ...await prepareDesk()}])
  assert.deepEqual(host.callsOf('terminal.create'), [])
  assert.deepEqual(host.callsOf('terminal.focus'), [{terminalId: 'fresh'}])
  assert.deepEqual(host.callsOf('terminal.sendText'), [])
  host.respond('terminal.list', { terminals: [{ id: 'fresh', title: 'Help me set up' }], truncated: false })
  assert.equal(await open(api, {kind: 'desk'}, async () => ({state: 'ready', port: 8765, id: 'test'}), prepareDesk), '')
  assert.equal(host.callsOf('agent.launch').length, 1)
  assert.equal(host.callsOf('terminal.focus').length, 2)
  assert.deepEqual(host.callsOf('terminal.create'), [])
  await worker.deactivate()
})

test('panel, setup and Front Desk clear remote selection without selecting a host named local', () => {
  const env = { ...{ ORCA_ENVIRONMENT: 'remote', ORCA_PAIRING_CODE: 'example' }, ...localOrca }
  assert.equal(env.ORCA_ENVIRONMENT, '')
  assert.equal(env.ORCA_PAIRING_CODE, '')
})
