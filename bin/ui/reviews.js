import { onClick } from './clicks.js'
import { esc, renderMarkdown } from './markdown.js'
import { link, pill, words } from './text.js'

const approveKey = (number, head) => `approve:${number}:${head ?? ''}`;
const isDone = phase => /DONE/.test(phase || '');
export const isReady = phase => /READY/.test(phase || '');

// Plain words for the review phase the dispatcher writes on the board.
function reviewStatus(phase){
  const text = String(phase || '').toUpperCase();
  if (isReady(text)) return 'ready for you';
  if (/QA|TEST|REDO/.test(text)) return 'agent is testing';
  if (/PREPAR|QUEUED|SETUP|START/.test(text)) return 'preparing';
  if (/APPROVED/.test(text)) return '';  // the ✓ Approved badge already says it
  return words(text);
}
const lineCount = file => `<span class="add">+${file.add}</span> <span class="del">-${file.del}</span>`;

// The order for reading: what the PR changes, then the agent's opinion, then the rest.
// The title and the header lines above the first section are for the agents.
function orderedGuide(guide){
  const rank = part => /^## What (the PR )?change/i.test(part) ? 0 : /^## (My take|First look)/i.test(part) ? 1 : 2;
  const parts = guide.replace(/^(Test here|Simulator):.*\n+/gm, '').split(/^(?=## )/m);
  return parts.filter(part => part.startsWith('## ')).sort((a, b) => rank(a) - rank(b)).join('')
    .replace(/^## My take \(for [^)]*\)/m, '## My take');
}
// A guide of a changed PR has the line "Recheck: worth it — why" or "Recheck: not needed — why".
function recheckVerdict(guide){
  const verdict = String(guide || '').match(/^Recheck:\s*(.+)$/m)?.[1];
  if (!verdict) return '<div class="m">The agent is judging whether a re-check is worth it…</div>';
  const worth = /worth/i.test(verdict) && !/not needed/i.test(verdict);
  const reason = verdict.replace(/^(worth it|not needed)\s*[—-]\s*/i, '');
  return `<div class="verdict ${worth ? 'bad' : 'ok'}">`
    + `${worth ? '⟳ Re-check: ' : '✓ No re-check needed: '}${esc(reason)}</div>`;
}
function changedSinceApproval({since, guide}){
  const commits = since.commits.map(({sha, merge, title, author}) => `<div>${esc(sha)}
    ${merge ? '<span class="m">merged the base branch into the branch (no own change)</span>' : esc(title)}
    <span class="m">${esc(author)}</span></div>`);
  const files = since.files.map(file => `${esc(file.path)} ${lineCount(file)}`);
  return `<div class="since"><b>Changed since your approval</b> · ${link(since.url, 'diff since approval ↗', '')}
    ${recheckVerdict(guide)}
    <div class="files">${commits.join('')}</div>
    <div class="files m">${files.join('<br>')}</div></div>`;
}

export function createReviews({confirm, snapshot, links, clicks, shots}) {
  const {ghBase, prUrl, prPill, orcaLink, humanTestLinks, talkLinks} = links;
  const {perform, busy, succeeded, resultState} = clicks;
  const list = document.getElementById('revlist');

  function reviewGuide({guide, repo, head}){
    if (!guide) return '<p class="muted">The short summary of the PR comes in a minute.</p>';
    const box = document.createElement('div');
    box.innerHTML = renderMarkdown(orderedGuide(guide));
    // `path/file.ts:123` -> that line on the PR head
    if (head) for (const code of box.querySelectorAll('code')) {
      const place = code.textContent.match(/^([\w./@()\[\]-]+\.[a-z]{1,5}):(\d+)(?:-(\d+))?$/);
      if (!place) continue;
      const [, file, first, last] = place, a = document.createElement('a');
      a.href = `${ghBase(repo)}/blob/${head}/${file}#L${first}${last ? '-L' + last : ''}`;
      a.target = '_blank';
      code.replaceWith(a);
      a.appendChild(code);
    }
    return box.innerHTML;
  }

  // What the owner opened, closed and typed on the cards before this refresh.
  function cardState(){
    const keys = selector => new Set([...list.querySelectorAll(selector)].map(el => el.closest('details').dataset.k));
    const open = keys('details[open]'), closed = keys('details:not([open])');
    const notes = new Map([...list.querySelectorAll('textarea[data-n]')].map(field => [field.dataset.n, field.value]));
    return {
      isOpen: (key, byDefault = false) => open.has(key) || (byDefault && !closed.has(key)),
      allShots: keys('.review-more[aria-expanded="true"]'),
      note: number => notes.get(String(number)) || '',
    };
  }
  function approveBox(number, head, state){
    const key = approveKey(number, head);
    return `<textarea data-n="${number}" data-head="${esc(head)}"
        placeholder="Optional comment with the approval">${esc(state.note(number))}</textarea>
      <button ${busy(key) ? 'disabled' : ''}>✓ Approve on GitHub</button>${resultState(key)}`;
  }
  function reviewCard(project, item, state){
    const review = item._review || {}, {since, files = []} = review;
    const number = review.number || String(item.PR || '').match(/\d+/)?.[0] || '';
    const url = prUrl(number, project.repo), status = reviewStatus(item.Phase);
    const approved = review.approved || succeeded(approveKey(number, review.head));
    const cardKey = number + '-all', shotsKey = number + '-shots';
    const part = (name, title, body, byDefault) => {
      const key = `${number}-${name}`;
      return `<details data-k="${key}" ${state.isOpen(key, byDefault) ? 'open' : ''}>
        <summary>${title}</summary>${body}</details>`;
    };
    const facts = [review.author, item.Issues, review.branch,
      `+${review.additions ?? '?'} −${review.deletions ?? '?'} in ${files.length} files`, item.Ports];
    const canTest = item._human?.url || item._human?.simulators?.length;
    const gallery = !item._shots?.length
      ? item._shot_pending ? '<p class="muted">Screenshots are being taken…</p>' : ''
      : part('shots', shots.shotHeading(item), `<div class="shots">${shots.shotTiles(project, item)}</div>
        <button type="button" class="review-more" hidden aria-expanded="${state.allShots.has(shotsKey)}">
        </button>`, true);
    const fileRows = files.map(file => `<div>${link(url + '/files', esc(file.path), '')} ${lineCount(file)}</div>`);
    return `<details class="card rev ${approved ? 'done' : ''}" data-k="${cardKey}"
        ${state.isOpen(cardKey, !review.approved || !!since) ? 'open' : ''}>
      <summary class="revsum"><div class="revhead">
        <div><div class="t">${approved ? pill('p-ok appr', '✓ Approved') : ''}
            ${since ? pill('p-warn appr', 'changed since your approval') : ''}
            ${esc(review.title || item['Last event'] || item.Item)}</div>
          <div class="m">${facts.map(esc).join(' · ')}</div></div>
        ${status ? pill(isReady(item.Phase) ? 'p-ok' : 'p-warn', status) : ''}</div></summary>
      <div class="acts">${canTest ? humanTestLinks(project, item) : ''}
        ${prPill(number, project.repo)}${link(url + '/files', 'Files changed ↗', 'pill p-info')}
        ${orcaLink(item._path)}${talkLinks(snapshot(), project, item)}</div>
      ${gallery}
      ${since ? changedSinceApproval(review) : ''}
      ${part('guide', 'Review guide', `<div class="guide">${reviewGuide(review)}</div>`)}
      ${files.length
        ? part('files', `Changed files · ${files.length}`, `<div class="files">${fileRows.join('')}</div>`) : ''}
      <div class="approve">${approved ? pill('p-ok', '✓ You approved this PR')
        : approveBox(number, review.head, state)}</div>
    </details>`;
  }
  function renderReviews(project){
    const items = (project?.items || []).filter(item => !isDone(item.Phase)), state = cardState();
    gridObserver.disconnect();
    list.innerHTML = items.map(item => reviewCard(project, item, state)).join('')
      || '<div class="card muted">No review requests right now. '
        + 'When a teammate asks you to review a PR, it shows here.</div>';
    for (const button of list.querySelectorAll('.review-more')) gridObserver.observe(button.previousElementSibling);
  }

  // --- the gallery shows its first row until the owner asks for more ---

  // The grid decides how many columns fit. The hidden links stay on the page for the full-size view.
  function fitGallery(button){
    const grid = button.previousElementSibling, tracks = getComputedStyle(grid).gridTemplateColumns;
    if (!tracks || tracks === 'none') return;
    const columns = tracks.split(' ').length, extra = grid.children.length - columns;
    const expanded = button.getAttribute('aria-expanded') === 'true';
    [...grid.children].forEach((shot, index) => { shot.hidden = !expanded && index >= columns; });
    button.hidden = extra <= 0;
    if (extra > 0) button.textContent = expanded ? 'Show first row' : `Show ${extra} more`;
  }
  const gridObserver = new ResizeObserver(entries => {
    for (const {target, contentRect} of entries)
      if (contentRect.width && target.isConnected) fitGallery(target.nextElementSibling);
  });
  onClick('.review-more', button => {
    button.setAttribute('aria-expanded', String(button.getAttribute('aria-expanded') !== 'true'));
    fitGallery(button);
  });

  onClick('.approve button', async button => {
    const field = button.closest('.approve').querySelector('textarea');
    const {n: number, head} = field.dataset, note = field.value;
    if (!(await confirm(`Approve PR #${number} on GitHub as you?`, 'Approve on GitHub'))) return;
    const result = await perform(approveKey(number, head), 'approving…',
      `/approve?item=review-${number}`, {note, head});
    if (result?.ok) list.querySelector(`.rev[data-k="${number}-all"]`)?.removeAttribute('open');
  });
  return {renderReviews};
}
