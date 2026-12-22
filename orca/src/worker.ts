import { dashboardRequest, isButtonAction, trackerHosts } from './board'
import { showLink } from './browser'
import type { Action } from './protocol'
import { check, home, prepareDesk, startAutomation, type State } from './runtime'
import { startPipe } from './pipe'
import type { OrcaWorkerApi } from 'orca/worker'

const deskTitle = 'Mission Control · Front Desk'
type Ready = Extract<State, { state: 'ready' }>
type LocalTarget = Awaited<ReturnType<typeof workspace>>

export async function workspace(api: OrcaWorkerApi) {
  const { workspaces, truncated } = await api.host.call('workspace.list')
  const rows = workspaces.filter(w => w.hostId === 'local' || w.hostId === null)
  const current = await api.host.call('workspace.readContext')
  const active = rows.find(w => w.id === current?.workspaceId)
  const target = rows.find(w => w.path === home) || active
  if (!target) throw Error('Select a local Orca workspace first.')
  return { id: target.id, path: target.path, candidate: active?.path || '', rows, truncated }
}

// An agent can rename its tab. Remember the terminal itself across panel and worker restarts.
export async function frontDesk(api: OrcaWorkerApi, target: LocalTarget, setup: boolean, prepare = prepareDesk) {
  const saved = await api.storage.get('frontDesk')
  // Old sessions were permanently dry. Preserve their transcripts and replace them on the next desk request.
  if (saved && typeof saved === 'object' && !Array.isArray(saved) && saved.home === home &&
      (setup || saved.followsWatchdog === true)) {
    const previous = target.rows.find(w => w.id === saved.workspaceId)
    if (!previous && target.truncated) throw Error('Incomplete workspace list')
    if (previous) {
      const list = await api.host.call('terminal.list', { workspaceId: previous.id })
      const terminal = list.terminals.find(t => t.id === saved.terminalId)
      if (terminal) return { terminalId: terminal.id, workspace: previous }
      if (list.truncated) throw Error('Incomplete terminal list')
    }
  }

  const workspaceId = target.id
  const list = await api.host.call('terminal.list', { workspaceId })
  const desks = list.terminals.filter(t => t.title === deskTitle)
  if (desks.length > 1 || list.truncated) throw Error('Cannot identify the front desk uniquely')
  let terminalId = setup ? desks[0]?.id : undefined
  const followsWatchdog = !terminalId
  if (!terminalId) {
    const { agent, prompt } = await prepare(setup, target.candidate)
    const result = await api.host.call('agent.launch', { workspaceId, agent, prompt })
    terminalId = result.terminalId
  }
  await api.storage.set('frontDesk', { home, workspaceId, terminalId, followsWatchdog })
  return { terminalId, workspace: target }
}

export async function open(api: OrcaWorkerApi, action: Action, inspect = check, prepare = prepareDesk,
                           trackers: string[] = []) {
  const target = await workspace(api)
  const setup = action.kind === 'setup'
  const state = await inspect(setup, target.candidate)
  if (!setup && state.state !== 'ready') return 'Finish Setup first.'
  if (action.kind === 'link' && state.state === 'ready')
    return showLink(target.path, action.url, undefined, state.port, trackers)
  if (!setup && action.kind !== 'desk') throw Error('Unsupported action')
  const { terminalId } = await frontDesk(api, target, setup, prepare)
  const { focused } = await api.host.call('terminal.focus', { terminalId })
  return focused ? '' : 'Front Desk is open. Select the agent’s terminal to continue.'
}

export default function activate(api: OrcaWorkerApi) {
  api.panels.handle('status', async () => {
    const result = await check()
    return { state: result.state, activation: result.state === 'ready' ? result.activation : null }
  })
  api.panels.handle('startAutomation', ({ revision }) => startAutomation(revision))
  let pipe: ReturnType<typeof startPipe> | undefined
  let busy = false
  let current: Ready | undefined
  let trackers: string[] = []
  api.panels.handle('dashboard.request', async (request) => {
    const write = request.body !== undefined || isButtonAction(request.path)
    if (write && busy) return { status: 409, text: 'An action is already running.' }
    if (write) busy = true
    try {
      if (!current || request.path === '/api' || write) {
        const state = await check()
        current = state.state === 'ready' ? state : undefined
      }
      if (!current) return { status: 428, text: 'Setup required' }
      const live = current.live === true
      if (!pipe || pipe.closed || pipe.live !== live) {
        pipe?.stop()
        pipe = startPipe(live)
      }
      const result = await dashboardRequest(request, pipe.send)
      if (request.path === '/api') trackers = trackerHosts(JSON.parse(result.text))
      return result
    } catch (error) {
      if (request.path === '/api' && error instanceof Error && error.name === 'TimeoutError')
        return { status: 503, text: 'Starting' }
      throw error
    } finally {
      if (write) busy = false
    }
  })
  let opening = false
  api.panels.handle('open', async (action) => {
    if (opening) return 'Another workspace is opening.'
    opening = true
    try {
      return await open(api, action, check, prepareDesk, trackers)
    } finally {
      opening = false
    }
  })
}
