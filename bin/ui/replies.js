import { onClick } from './clicks.js'
import { esc } from './markdown.js'
import { SPIN } from './text.js'

// The reply box under each request. The owner's text must survive every refresh and every failed send.
export function createReplies({post, redraw, snapshot}) {
  const needKey = need => JSON.stringify([need.project || '', need.ids]);
  // Requests that were answered here. Hides them until the next snapshot, also when a refresh is already in flight.
  const answered = new Set();
  const sending = new Set(), errors = new Map(), drafts = new Map();

  const isOpen = need => !answered.has(needKey(need));
  function forgetAnswered(needs){
    const listed = new Set(needs.map(needKey));
    for (const key of answered) if (!listed.has(key)) answered.delete(key);
  }

  function resolveBox(need){
    const key = needKey(need), tip = 'reply-tip-' + encodeURIComponent(key);
    const requests = need.ids.length > 1 ? `all ${need.ids.length} requests` : 'this request';
    const reader = need.agent ? 'agent and dispatcher' : 'dispatcher';
    return `<div class="resolve" data-need="${esc(key)}" data-revision="${esc(need.revision)}">
      <input type="text" maxlength="1500" aria-label="Reply" aria-describedby="${tip}" enterkeyhint="send"
        placeholder="Reply to ${reader}">
      <span class="reply-action">
        <button class="respond" aria-describedby="${tip}" disabled>Respond</button>
        <span class="reply-tip" id="${tip}" role="tooltip">
          Respond or press Enter to send your reply and clear ${requests}. The agent will ask again if needed.</span>
      </span>
      <button class="close">Mark resolved</button>
      <span class="rstate" role="status"></span></div>`;
  }
  function updateBox(box){
    const field = box.querySelector('input'), status = box.querySelector('.rstate');
    const respond = box.querySelector('.respond'), close = box.querySelector('.close');
    const {need: key, changed} = box.dataset, busy = sending.has(key), error = errors.get(key);
    field.disabled = busy || !!(snapshot().dry || snapshot().syncing);
    close.disabled = field.disabled || !!changed;
    respond.disabled = close.disabled || !field.value.trim();
    close.textContent = field.value.trim() ? 'Send & resolve' : 'Mark resolved';
    status.classList.toggle('bad', !!error);
    if (busy) status.innerHTML = SPIN + 'Sending…';
    else status.textContent = changed
      ? 'Request or recipient changed. Check and edit your reply before sending.' : error || '';
  }

  async function answer(box, action){
    const {need: key, revision, changed} = box.dataset, field = box.querySelector('input'), note = field.value;
    if (changed || field.disabled || sending.has(key) || (action === 'respond' && !note.trim())) return;
    const [project, ids] = JSON.parse(key);
    // A refresh can replace the box while the reply is on its way.
    const currentBox = () => [...document.querySelectorAll('.resolve')].find(el => el.dataset.need === key);
    sending.add(key);
    errors.delete(key);
    updateBox(box);
    try {
      const response = await post('/' + action, {ids, project, note, revision});
      if (!response.ok) {
        errors.set(key, response.status < 500 ? await response.text()
          : 'Could not confirm delivery. Check before retrying.');
        return;
      }
      drafts.delete(draftKey(field));
      const current = currentBox();
      if (current) current.querySelector('input').value = '';
      answered.add(key);
      redraw();
    } catch {
      errors.set(key, 'Delivery unconfirmed. Check before retrying.');
    } finally {
      sending.delete(key);
      const current = currentBox();
      if (current) updateBox(current);
    }
  }
  onClick('.resolve .respond', button => answer(button.closest('.resolve'), 'respond'));
  onClick('.resolve .close', button => answer(button.closest('.resolve'), 'resolve'));
  // Enter always hands the work back. Only an explicit click marks it resolved.
  document.addEventListener('keydown', e => {
    if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229 || !e.target.matches?.('.resolve input')) return;
    e.preventDefault();
    e.stopPropagation();
    if (!e.repeat) answer(e.target.closest('.resolve'), 'respond');
  }, true);
  document.addEventListener('input', e => {
    const box = e.target.closest('.resolve');
    if (!box) return;
    delete box.dataset.changed;
    errors.delete(box.dataset.need);
    updateBox(box);
  });

  // --- a refresh rebuilds the page: keep the text, focus and cursor of every reply and approval comment ---

  function draftKey(field){
    const {need} = field.closest('[data-need]')?.dataset || {};
    return need ? 'resolve:' + need : field.dataset.n ? 'note:' + field.dataset.n : null;
  }
  const textFields = () => [...document.querySelectorAll('input[type=text], textarea')].filter(draftKey);
  function keepTyping(render){
    let focus = null;
    for (const field of textFields()) {
      const key = draftKey(field);
      if (!field.value) drafts.delete(key);
      else if (!field.closest('[data-changed]'))
        drafts.set(key, {value: field.value, revision: field.closest('.resolve')?.dataset.revision});
      if (field === document.activeElement) focus = {key, start: field.selectionStart, end: field.selectionEnd};
    }
    render();
    for (const field of textFields()) {
      const key = draftKey(field), draft = drafts.get(key), box = field.closest('.resolve');
      if (draft && !field.value) field.value = draft.value;
      if (box && draft && draft.revision !== box.dataset.revision) box.dataset.changed = 'true';
      if (box) updateBox(box);
      if (focus?.key === key) {
        field.focus();
        field.setSelectionRange(focus.start, focus.end);
      }
    }
  }
  return {isOpen, forgetAnswered, resolveBox, keepTyping};
}
