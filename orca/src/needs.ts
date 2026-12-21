import { createHash } from 'node:crypto'
import type { Snapshot } from './board'
import { origin, type Need, type Reply, type Receipt } from './protocol'

export type Entry = {
  id: string
  ids: string[]
  project?: string | null
  item?: string | null
  phase?: string
  kind?: string
  text: string
  extra: { text: string }[]
}
export type Worker = { tab: string; live: string; title: string; path?: string; idle: boolean }

// Match the dashboard's agentsFor order. Never accept a terminal or project from the panel.
function recipient(data: Snapshot, entry: Entry) {
  const project = data.projects.find((p) => p.id === entry.project)
  const item = project?.items.find((i) => i.Item === entry.item)
  const text = entry.text.toLowerCase()
  let firstIdle: Worker | undefined
  for (const p of project ? [project] : data.projects) {
    for (const task of p.items) {
      const name = task.Item.toLowerCase()
      const named =
        text.includes(name) ||
        task.Issues?.match(/[A-Z]+-\d+/g)?.some((id) => text.includes(id.toLowerCase()))
      if (item ? task !== item : !named) continue
      const base = task._path?.split('/').pop()
      for (const w of p.workers || []) {
        if (!w.tab || w.live !== 'live') continue
        if (!(base && w.path?.endsWith('/' + base)) && !w.title?.toLowerCase().startsWith(name)) continue
        if (!w.idle) return w
        firstIdle ??= w
      }
    }
  }
  return firstIdle
}

function resolution(data: Snapshot, entry: Entry) {
  const { id, ids, item, text } = entry
  const project = entry.project || ''
  const agent = recipient(data, entry)?.tab || ''
  const fields = { ids, project, line: (item ? item + ': ' : '') + text, agent }
  const lines = [text, ...entry.extra.map((e) => e.text)]
  const revision = createHash('sha256')
    .update(JSON.stringify([id, fields, lines]))
    .digest('hex')
  const card: Need = {
    id,
    revision,
    project,
    name: item || project || 'Request',
    text: lines.join('\n\n'),
    agent: !!agent,
    count: ids.length,
    ...(entry.kind && { kind: entry.kind }),
    status: entry.phase || (entry.kind === 'ask' ? 'Decision' : entry.kind || ''),
  }
  return { card, fields }
}

export function needs(data: Snapshot) {
  return data.needs.map((entry) => resolution(data, entry).card)
}

export async function resolveNeed(
  data: Snapshot,
  reply: Reply,
  send: typeof fetch,
): Promise<Receipt> {
  if (typeof reply.note !== 'string' || reply.note.length > 1500)
    return { ok: false, message: 'Use up to 1,500 characters.' }
  const entry = data.needs.find((n) => n.id === reply.id)
  const current = entry && resolution(data, entry)
  if (!current || current.card.revision !== reply.revision)
    return { ok: false, message: 'This request changed or closed. Refresh before replying.' }
  const { ids } = current.fields
  if (!ids.length || ids.length > 20 || ids.some((id) => !id || id.length > 300))
    return { ok: false, message: 'Open the full request to check this group.' }
  const action = reply.mode === 'respond' ? 'respond' : 'resolve'
  if (action === 'respond' && !reply.note.trim()) return { ok: false, message: 'Write a reply first.' }
  const response = await send(origin + '/' + action, {
    method: 'POST',
    redirect: 'error',
    signal: AbortSignal.timeout(18000),
    headers: { 'Content-Type': 'application/json', 'X-Mission-Control': action },
    body: JSON.stringify({ ...current.fields, note: reply.note.trim() }),
  })
  if (!response.ok)
    return { ok: false, message: 'Could not confirm delivery. Refresh the panel before retrying.' }
  return { ok: true, message: (await response.text()).slice(0, 200) }
}
