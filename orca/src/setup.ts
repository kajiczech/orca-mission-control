import { button, el } from './dom'
import type { Activation, SetupStatus } from './protocol'

export function offerAutomation(plan: Activation, launch: (revision: string) => Promise<string>) {
  const box = document.getElementById('dry')!
  const labels: Record<string, string> = {
    tracker: 'update issues', push: 'push code', label: 'apply labels', merge: 'merge approved changes',
    approval: 'submit PR reviews', release: 'run workflows and manage GitHub releases',
  }
  const permissions = new Intl.ListFormat('en').format(plan.writes.map(k => labels[k] || k))
  const scope = el('p', '', 'Agents can work in the background on ' + plan.repos.join(', ') +
    '. They can ' + permissions + ' under your approval rules.')
  const note = el('p', '', 'You can preview the dashboard before starting.')
  note.setAttribute('role', 'status')
  const start = button('Start Autonomous', async () => {
    if (start.disabled) return
    start.disabled = true
    try {
      const error = await launch(plan.revision)
      if (error) {
        note.textContent = error
        start.disabled = false
        return
      }
      note.textContent = 'Starting agents. Actions will unlock when the watchdog checks in and the dashboard refreshes.'
    } catch {
      note.textContent = 'Startup could not be confirmed. Check the watchdog and dispatcher terminals in Orca.'
    }
  }, 'go')
  box.replaceChildren(el('strong', '', 'Autonomous mode'), scope, note, start)
  box.style.display = 'block'
}

// Do not mount the dashboard or start its refresh loop until a complete workspace exists.
export async function onboard(status: () => Promise<SetupStatus>, launch: () => Promise<string>,
                              ready: (plan?: Activation | null) => void, delay = 4000) {
  const style = el('style', '', `
    body{margin:0;background:#101216;color:#f0f2f6;font:14px/1.5 system-ui,sans-serif}
    main{max-width:320px;margin:12vh auto 0;padding:24px;text-align:center}
    h1{font-size:20px;letter-spacing:-.03em}
    p{color:#a6b0c1;font-size:13px;margin:10px auto 20px}
    button{border:0;border-radius:7px;background:#aac2ff;color:#102043;padding:9px 24px;
      font:600 14px system-ui;cursor:pointer}
    button:hover{background:#bdd0ff}button:disabled{opacity:.6}`)
  const note = el('p', '')
  note.setAttribute('role','status')
  const setup = button('Setup', async () => {
    setup.disabled = true
    try {
      const error = await launch()
      note.textContent = error || 'Continue in Front Desk. Your dashboard will appear here when setup finishes.'
    } catch {
      note.textContent = 'Could not open Front Desk. Select a local workspace '
        + 'and check Python 3.11+ and your default Orca agent.'
    } finally { setup.disabled = false }
  })
  let shown = ''
  const check = async (): Promise<void> => {
    const { state, activation } = await status().catch((): SetupStatus => ({ state: 'error' }))
    if (state === 'ready') {
      style.remove()
      ready(activation)
      return
    }
    if (state !== shown) {
      shown = state
      note.textContent = state === 'error' ? 'Check that Python 3.11 or later is available to Orca.' :
        state === 'new' ? 'Front Desk will find your repository and set up Autonomous mode. '
          + 'Review permissions before starting agents.' :
          'Continue setup in Front Desk. Your existing settings and boards will be preserved.'
    }
    if (!setup.isConnected) {
      document.head.append(style)
      document.body.replaceChildren(el('main', '', el('h1', '', 'Mission Control'), note, setup))
    }
    setTimeout(check, delay)
  }
  await check()
}
