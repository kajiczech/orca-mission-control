import { esc } from './markdown.js'
import { SPIN } from './text.js'

// Listen on the document, because a refresh rebuilds the cards.
export function onClick(selector, handle){
  document.addEventListener('click', e => {
    const target = e.target.closest(selector);
    if (target && !target.disabled) handle(target, e);
  });
}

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
      const response = await post(path, body);
      result = {text: await response.text(), ok: response.ok};
    } catch {
      result = {text: 'Could not confirm the result. Check it before you try again.'};
    }
    results.set(key, result);
    redraw();
    return result;
  }
  const busy = key => !!results.get(key)?.busy;
  const succeeded = key => !!results.get(key)?.ok;
  function resultState(key){
    const result = results.get(key);
    if (!result) return '';
    const kind = result.busy ? '' : result.ok ? 'ok' : 'bad';
    return `<span class="rstate ${kind}" role="status">${result.busy ? SPIN : ''}${esc(result.text)}</span>`;
  }
  return {post, perform, busy, succeeded, resultState};
}
