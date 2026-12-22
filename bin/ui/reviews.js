import { esc, renderMarkdown } from './markdown.js'
import { linkTarget, words } from './text.js'

export function createReviews({confirm, snapshot, links, clicks, shots}) {
  const {ghBase, prUrl, orcaLink, humanTestLinks, talkLinks} = links, {perform, results, resultState} = clicks;
  const {shotTiles, shotHeading} = shots;
  // The grid's resolved tracks follow the actual panel width. Keep every link for lightbox navigation.
  function fitReviewShots(button){
    const grid = button.previousElementSibling;
    const tracks = getComputedStyle(grid).gridTemplateColumns;
    if (!tracks || tracks === 'none') return;
    const columns = tracks.split(' ').length;
    const expanded = button.getAttribute('aria-expanded') === 'true';
    const extra = grid.children.length - columns;
    [...grid.children].forEach((a, i) => { a.hidden = !expanded && i >= columns; });
    button.hidden = extra <= 0;
    if (extra > 0) button.textContent = expanded ? 'Show first row' : 'Show ' + extra + ' more';
  }
  const reviewGridObserver = new ResizeObserver(entries => {
    for (const {target, contentRect} of entries)
      if (contentRect.width && target.isConnected) fitReviewShots(target.nextElementSibling);
  });
  function reviewGuide(r){
    if (!r.guide) return '<p class="muted">The short summary of the PR comes in a minute.</p>';
    // Order for reading: what the PR changes, then my take, then the rest; the top title and header lines are dropped.
    const body = r.guide.replace(/^(Test here|Simulator):.*\n+/gm, '');
    const parts = body.split(/^(?=## )/m), head = parts[0].startsWith('## ') ? '' : parts.shift();
    const rank = t => /^## What (the PR )?change/i.test(t) ? 0 : /^## (My take|First look)/i.test(t) ? 1 : 2;
    const ordered = parts.map((t, i) => [rank(t), i, t]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]).join('');
    const html = renderMarkdown(ordered.replace(/^## My take \(for [^)]*\)/m, '## My take'));
    const box = document.createElement('div'); box.innerHTML = html;
    // `path/file.ts:123` -> that line on the PR head
    box.querySelectorAll('code').forEach(c => { const m = c.textContent.match(/^([\w./@()\[\]-]+\.[a-z]{1,5}):(\d+)(?:-(\d+))?$/); if (m && r.head) { const a = document.createElement('a'); a.href = `${ghBase(r.repo)}/blob/${r.head}/${m[1]}#L${m[2]}${m[3] ? '-L' + m[3] : ''}`; a.target = '_blank'; c.replaceWith(a); a.appendChild(c); } });
    return box.innerHTML;
  }
  // Plain words for the review phase the dispatcher writes on the board.
  function reviewStatus(phase){
    const t = String(phase || '').toUpperCase();
    if (/READY/.test(t)) return 'ready for you';
    if (/QA|TEST|REDO/.test(t)) return 'agent is testing';
    if (/PREPAR|QUEUED|SETUP|START/.test(t)) return 'preparing';
    if (/DONE/.test(t)) return 'done';
    if (/APPROVED/.test(t)) return '';  // the ✓ Approved badge already says it
    return words(t);
  }
  function sinceVerdict(guide){
    const m = String(guide || '').match(/^Recheck:\s*(.+)$/m);
    if (!m) return '<div class="m">The agent is judging whether a re-check is worth it…</div>';
    const worth = /worth/i.test(m[1]) && !/not needed/i.test(m[1]);
    return `<div class="verdict ${worth ? 'bad' : 'ok'}">${worth ? '⟳ Re-check: ' : '✓ No re-check needed: '}${esc(m[1].replace(/^(worth it|not needed)\s*[—-]\s*/i, ''))}</div>`;
  }
  function renderReviews(rev){
    const items = rev ? rev.items.filter(it => !/DONE/.test(it.Phase || '')) : [];
    const el = document.getElementById('revlist');
    reviewGridObserver.disconnect();
    const full = new Set([...el.querySelectorAll('.review-more[aria-expanded="true"]')].map(b => b.closest('details').dataset.k));
    const open = new Set([...el.querySelectorAll('details[open]')].map(x => x.dataset.k));
    const closed = new Set([...el.querySelectorAll('details:not([open])')].map(x => x.dataset.k));
    const notes = Object.fromEntries([...el.querySelectorAll('textarea[data-n]')].map(t => [t.dataset.n, t.value]));
    el.innerHTML = items.length ? items.map(it => {
      const r = it._review || {}, n = r.number || String(it.PR || '').match(/\d+/)?.[0] || '';
      const ph = String(it.Phase || '').match(/[A-Z_]{4,}/)?.[0] || it.Phase || '';
      const url = prUrl(n, rev.repo), sent = results.get(approveKey(n, r.head)), approved = r.approved || sent?.ok;
      const shots = shotTiles(rev, it);
      const files = (r.files || []).map(f => `<div><a href="${url}/files" target="_blank">${esc(f.path)}</a> <span class="add">+${f.add}</span> <span class="del">-${f.del}</span></div>`).join('');
      const det = (k, title, body) => `<details data-k="${n}-${k}" ${open.has(n + '-' + k) || (k === 'shots' && !closed.has(n + '-' + k)) ? 'open' : ''}><summary>${title}</summary>${body}</details>`;
      const expanded = open.has(n + '-all') || ((!r.approved || r.since) && !closed.has(n + '-all'));
      return `<details class="card rev ${approved ? 'done' : ''}" data-k="${n}-all" ${expanded ? 'open' : ''}><summary class="revsum">
        <div class="revhead"><div><div class="t">${approved ? '<span class="pill p-ok appr">✓ Approved</span> ' : ''}${r.since ? `<span class="pill p-warn appr">changed since your approval</span> ` : ''}${esc(r.title || it['Last event'] || it.Item)}</div>
          <div class="m">${esc(r.author || '')} · ${esc(it.Issues || '')} · ${esc(r.branch || '')} · +${r.additions ?? '?'} −${r.deletions ?? '?'} in ${(r.files || []).length} files · ${esc(it.Ports || '')}</div></div>
          ${reviewStatus(it.Phase) ? `<span class="pill ${/READY/.test(ph) ? 'p-ok' : 'p-warn'}">${esc(reviewStatus(it.Phase))}</span>` : ''}</div></summary>
        <div class="acts">${it._human && (it._human.url || (it._human.simulators || []).length) ? humanTestLinks(rev, it) : ''}
          <a class="pill p-info" href="${url}" target="_blank">PR #${esc(n)} ↗</a><a class="pill p-info" href="${url}/files" target="_blank">Files changed ↗</a>${orcaLink(it._path)}${talkLinks(snapshot(), rev, it)}</div>
        ${shots ? det('shots', shotHeading(it), `<div class="shots">${shots}</div><button type="button" class="review-more" hidden aria-expanded="${full.has(n + '-shots')}"></button>`) : (it._shot_pending ? '<p class="muted">Screenshots are being taken…</p>' : '')}
        ${r.since ? `<div class="since"><b>Changed since your approval</b> · <a href="${linkTarget(r.since.url)}" target="_blank">diff since approval ↗</a>${sinceVerdict(r.guide)}
          <div class="files">${r.since.commits.map(c => `<div>${esc(c.sha)} ${c.merge ? '<span class="m">merged the base branch into the branch (no own change)</span>' : esc(c.title)} <span class="m">${esc(c.author || '')}</span></div>`).join('')}</div>
          <div class="files m">${r.since.files.map(f => `${esc(f.path)} <span class="add">+${f.add}</span> <span class="del">-${f.del}</span>`).join('<br>')}</div></div>` : ''}
        ${det('guide', 'Review guide', `<div class="guide">${reviewGuide(r)}</div>`)}
        ${files ? det('files', `Changed files · ${(r.files || []).length}`, `<div class="files">${files}</div>`) : ''}
        <div class="approve">${approved ? '<span class="pill p-ok">✓ You approved this PR</span>' : `<textarea data-n="${n}" data-head="${esc(r.head)}" placeholder="Optional comment with the approval">${esc(notes[n] || '')}</textarea><button ${sent?.busy ? 'disabled' : ''}>✓ Approve on GitHub</button>${resultState(approveKey(n, r.head))}`}</div>
      </details>`;
    }).join('') : '<div class="card muted">No review requests right now. When a teammate asks you to review a PR, it shows here.</div>';
    el.querySelectorAll('.review-more').forEach(b => reviewGridObserver.observe(b.previousElementSibling));
  }
  const approveKey = (n, head) => `approve:${n}:${head}`;
  async function approvePr(box){
    const field = box.querySelector('textarea'), {n, head} = field.dataset, note = field.value;
    if (!(await confirm(`Approve PR #${n} on GitHub as you?`, 'Approve on GitHub'))) return;
    const result = await perform(approveKey(n, head), 'approving…', `/approve?item=review-${n}`, {note, head});
    if (result?.ok) document.querySelector(`.rev[data-k="${n}-all"]`)?.removeAttribute('open');
  }
  return {renderReviews, fitReviewShots, approvePr};
}
