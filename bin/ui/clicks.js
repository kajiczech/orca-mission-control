import { esc } from './markdown.js'
import { SPIN } from './text.js'

export function createClicks({fetch, redraw}) {
  const post = (path, body) => fetch(path, {method: 'POST', body: body && JSON.stringify(body),
    headers: {'Content-Type': 'application/json', 'X-Mission-Control': path.slice(1).split('?')[0]}});
  // Running clicks and their last answer. A refresh rebuilds the cards, so the page elements cannot hold them.
  const results = new Map();
  async function perform(key, pending, path, body){
    if (results.get(key)?.busy) return;
    results.set(key, {text: pending, busy: true});
    redraw();
    let result;
    try {
      const r = await post(path, body);
      result = {text: await r.text(), ok: r.ok};
    } catch {
      result = {text: 'Could not confirm the result. Check it before you try again.'};
    }
    results.set(key, result);
    redraw();
    return result;
  }
  function resultState(key){
    const r = results.get(key);
    if (!r) return '';
    return `<span class="rstate ${r.busy ? '' : r.ok ? 'ok' : 'bad'}" role="status">${r.busy ? SPIN : ''}${esc(r.text)}</span>`;
  }
  return {post, perform, results, resultState};
}
