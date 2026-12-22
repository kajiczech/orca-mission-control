import { esc } from './markdown.js'
import { SPIN } from './text.js'

export function createReplies({post, redraw, snapshot}) {
  // Bridge the gap until the next snapshot, including refreshes already in flight.
  const needKey = e => JSON.stringify([e.project || '', e.ids]);
  const answered = new Set();
  function resolveBox(d, e){
    const agent = e.agent;
    const tip = 'reply-tip-' + encodeURIComponent(needKey(e));
    return `<div class="resolve" data-need="${esc(needKey(e))}" data-revision="${esc(e.revision)}">
      <input type="text" maxlength="1500" aria-label="Reply" aria-describedby="${tip}" enterkeyhint="send" placeholder="Reply to ${agent ? 'agent and dispatcher' : 'dispatcher'}">
      <span class="reply-action">
        <button class="respond" aria-describedby="${tip}" disabled>Respond</button>
        <span class="reply-tip" id="${tip}" role="tooltip">Respond or press Enter to send your reply and clear ${e.ids.length > 1 ? 'all '+e.ids.length+' requests' : 'this request'}. The agent will ask again if needed.</span>
      </span>
      <button class="close">Mark resolved</button>
      <span class="rstate" role="status"></span></div>`;
  }
  document.addEventListener('input', e => {
    if (e.target.matches('.resolve input')) {
      const box = e.target.closest('.resolve');
      delete box.dataset.changed;
      replyErrors.delete(box.dataset.need);
      replyState(box);
    }
  });
  const waiting = (el, text) => { el.innerHTML = SPIN + esc(text); };
  const sending = new Set(), replyErrors = new Map();
  function replyState(box){
    const field = box.querySelector('input'), busy = sending.has(box.dataset.need);
    field.disabled = busy || !!(snapshot().dry || snapshot().syncing);
    const changed = !!box.dataset.changed;
    box.querySelector('.respond').disabled = field.disabled || changed || !field.value.trim();
    const status = box.querySelector('.rstate'), error = replyErrors.get(box.dataset.need);
    status.classList.toggle('bad', !!error);
    status.textContent = changed ? 'Request or recipient changed. Check and edit your reply before sending.' : error || '';
    const close = box.querySelector('.close');
    close.disabled = field.disabled || changed;
    close.textContent = field.value.trim() ? 'Send & resolve' : 'Mark resolved';
    if (busy) waiting(status, 'Sending…');
  }
  // Enter always hands the work back. Only an explicit click marks it resolved.
  document.addEventListener('keydown', e => {
    if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229 || !e.target.matches?.('.resolve input')) return;
    e.preventDefault();
    e.stopPropagation();
    if (!e.repeat) answerNeed(e.target.closest('.resolve'), 'respond');
  }, true);
  async function answerNeed(box, action){
    const {need: key, revision, changed} = box.dataset;
    const field = box.querySelector('input'), note = field.value;
    if (changed || field.disabled || sending.has(key) || (action === 'respond' && !note.trim())) return;
    const [project, ids] = JSON.parse(key);
    sending.add(key);
    replyErrors.delete(key);
    replyState(box);
    const findBox = () => [...document.querySelectorAll('.resolve')].find(el => el.dataset.need === key);
    try {
      const r = await post('/' + action, {ids, project, note, revision});
      if (!r.ok) {
        replyErrors.set(key, r.status < 500 ? await r.text() : 'Could not confirm delivery. Check before retrying.');
        return;
      }
      drafts.delete(fieldKey(field));
      const current = findBox();
      if (current) current.querySelector('input').value = '';
      answered.add(key);
      redraw();
    } catch {
      replyErrors.set(key, 'Delivery unconfirmed. Check before retrying.');
    } finally {
      sending.delete(key);
      const current = findBox();
      if (current) replyState(current);
    }
  }
  // A refresh rebuilds the page: keep what the owner is typing (text, focus, cursor) in every note box.
  function fieldKey(f){
    const box = f.closest('[data-need]');
    return box ? 'resolve:' + box.dataset.need : f.dataset.n ? 'note:' + f.dataset.n : null;
  }
  const drafts = new Map();
  function keepTyping(render){
    let focus = null;
    document.querySelectorAll('input[type=text], textarea').forEach(f => {
      const k = fieldKey(f); if (!k) return;
      if (f.value) {
        if (!f.closest('[data-changed]')) drafts.set(k, {value: f.value, revision: f.closest('.resolve')?.dataset.revision});
      } else drafts.delete(k);
      if (f === document.activeElement) focus = {k, start: f.selectionStart, end: f.selectionEnd};
    });
    render();
    document.querySelectorAll('input[type=text], textarea').forEach(f => {
      const k = fieldKey(f); if (!k) return;
      const draft = drafts.get(k), box = f.closest('.resolve');
      if (draft && !f.value) f.value = draft.value;
      if (box && draft && draft.revision !== box.dataset.revision) box.dataset.changed = 'true';
      if (box) replyState(box);
      if (focus && focus.k === k) { f.focus(); f.setSelectionRange(focus.start, focus.end); }
    });
  }
  return {needKey, answered, resolveBox, answerNeed, keepTyping};
}
