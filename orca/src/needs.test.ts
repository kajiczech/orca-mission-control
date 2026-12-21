import { assert, test } from 'orca/testing'
import type { Snapshot } from './board'
import { needs, resolveNeed } from './needs'

const data: Snapshot = {
  at: 123,
  projects: [
    {
      id: 'SHOP',
      name: 'Shop',
      items: [{ Item: 'cart', Issues: 'SHOP-1', Phase: 'QA', _path: '/work/cart' }],
      workers: [
        { tab: 'idle', title: 'cart: QA', live: 'live', idle: true },
        { tab: 'other', title: 'checkout', live: 'live', idle: false },
        { tab: 'current', item: 'cart', title: 'Build', path: '/work/cart', live: 'live', idle: false },
      ],
    },
  ],
  needs: [
    {
      id: 'one',
      agent: 'current',
      ids: ['one', 'two'],
      item: 'cart',
      project: 'SHOP',
      text: 'Choose a layout.',
      extra: [{ text: 'Also check the icon.' }],
    },
  ],
  releases: [],
  history: [],
}
const [card] = needs(data)
const reply = { id: card.id, revision: card.revision, note: '  Use compact.  ' }

test('uses dashboard resolution payload with all displayed IDs and the current agent', async () => {
  assert.equal(card.text, 'Choose a layout.\n\nAlso check the icon.')
  assert.equal(card.count, 2)
  const receipt = await resolveNeed(data, reply, async (url, init) => {
    assert.equal(url, 'https://panel.invalid/resolve')
    assert.equal(init?.method, 'POST')
    assert.equal(init?.redirect, 'error')
    assert.equal(new Headers(init?.headers).get('X-Mission-Control'), 'resolve')
    assert.deepEqual(JSON.parse(String(init?.body)), {
      ids: ['one', 'two'],
      project: 'SHOP',
      line: 'cart: Choose a layout.',
      agent: 'current',
      note: 'Use compact.',
    })
    return new Response('Recorded')
  })
  assert.deepEqual(receipt, { ok: true, message: 'Recorded' })
})

test('stale, closed, regrouped or oversized replies never reach the dashboard', async () => {
  const refuse = async () => {
    throw Error('Unexpected POST')
  }
  const current = data.needs[0]
  for (const snapshot of [
    { ...data, needs: [] },
    { ...data, needs: [{ ...current, text: 'Changed' }] },
    { ...data, needs: [{ ...current, ids: ['one', 'three'] }] },
    { ...data, projects: [] },
  ])
    assert.equal((await resolveNeed(snapshot, reply, refuse)).ok, false)
  assert.equal((await resolveNeed(data, { ...reply, note: 'x'.repeat(1501) }, refuse)).ok, false)
})

test('unassigned requests route to dispatcher and unsuccessful responses stay unresolved', async () => {
  const snapshot = { ...data, projects: [] }
  const [unassigned] = needs(snapshot)
  assert.equal(unassigned.agent, false)
  const receipt = await resolveNeed(
    snapshot,
    { ...reply, revision: unassigned.revision, note: '' },
    async (_, init) => {
      assert.equal(JSON.parse(String(init?.body)).agent, '')
      return new Response('Failed', { status: 500 })
    },
  )
  assert.equal(receipt.ok, false)
})

test('Respond requires a nonblank message and uses the reply endpoint', async () => {
  let sent = 0
  const send: typeof fetch = async (url, init) => {
    sent++
    assert.equal(url, 'https://panel.invalid/respond')
    assert.equal(new Headers(init?.headers).get('X-Mission-Control'), 'respond')
    return new Response('Sent')
  }
  assert.equal((await resolveNeed(data, { ...reply, mode: 'respond', note: '   ' }, send)).ok, false)
  assert.equal((await resolveNeed(data, { ...reply, mode: 'respond' }, send)).ok, true)
  assert.equal(sent, 1)
})
