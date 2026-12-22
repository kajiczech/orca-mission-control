import { esc } from './markdown.js'
import { linkTarget, readableTitle, SPIN, words } from './text.js'

export function createProjects({links, pipeline: steps, shots}) {
  const {prUrl, issueLink, linkify, orcaLink, agentLink, boardKeys, humanTestLinks} = links;
  const {STAGES, stageIndex, pipeline, phasePill} = steps, {SHOTS_CLOSED, shotTiles, shotHeading} = shots;
  function prPills(pr){
    const out = [];
    out.push(pr.state === 'MERGED' ? '<span class="pill p-ok">merged</span>' : pr.state === 'CLOSED' ? '<span class="pill p-bad">closed</span>' : '<span class="pill p-info">open</span>');
    if (pr.isInMergeQueue) out.push(`<span class="pill p-accent">merge queue · ${esc((pr.queue||'').toLowerCase())}</span>`);
    const rd = pr.reviewDecision;
    if (rd) out.push(`<span class="pill ${rd === 'APPROVED' ? 'p-ok' : rd === 'CHANGES_REQUESTED' ? 'p-warn' : 'p-mute'}">review: ${esc(words(rd))}</span>`);
    const ck = pr.checks;
    if (ck) out.push(`<span class="pill ${ck === 'SUCCESS' ? 'p-ok' : ck === 'FAILURE' || ck === 'ERROR' ? 'p-bad' : 'p-info'}">checks: ${esc(ck.toLowerCase())}</span>`);
    return out.join('');
  }

  function issuePill(state){
    const cls = {IN_REVIEW: 'p-info', IN_PROGRESS: 'p-accent', DONE: 'p-ok'}[state] || 'p-mute';
    return `<span class="pill ${cls}">${esc(words(state))}</span>`;
  }
  function costPill(c){
    if (!c) return '';
    const k = c.tokens >= 1e6 ? (c.tokens / 1e6).toFixed(1) + 'M' : Math.round(c.tokens / 1e3) + 'k';
    return `<span class="pill p-mute" title="tokens and agent minutes used by this item so far${c.over ? ' — over the step budget' : ''}">${c.over ? '⚠ ' : ''}${k} tokens · ${Math.round(c.minutes)} min</span>`;
  }
  function trackerIssues(p, linked){
    if (linked) {
      const rows = new Map();
      for (const it of p.items) for (const key of boardKeys(p, it)) {
        if (!rows.has(key)) rows.set(key, taskTitle(p, it));
      }
      return [...rows].map(([key, title]) => `<div class="issue">${issueLink(key, 'k', p.repo)}<span class="ti">${esc(title)}</span></div>`).join('')
        || '<div class="empty">No issues linked on this board.</div>';
    }
    return p.issues === null ? '<div class="empty">The tracker cannot be read now.</div>'
        : (p.issues || []).map(i => `<div class="issue ${['DONE', 'CANCELED'].includes(i.state) ? 'done' : ''}"><a class="k" href="${linkTarget(i.url)}" target="_blank">${esc(i.key)}</a>
        <span class="ti">${esc(i.title)}</span>${issuePill(i.state)}</div>`).join('') || '<div class="empty">No issues in the tracker project.</div>';
  }
  function sessionActivity(it){
    if (!it._session) return '';
    const {at, state} = it._session;
    const time = new Date(at).toLocaleString([], {month:'short', day:'numeric', hour:'2-digit', minute:'2-digit'});
    const label = state === 'running' ? 'Agent working' : 'Last agent activity';
    return `<div class="latest">${label} · ${esc(time)}${it._session.newer ? ' · Newer than board update' : ''}</div>`;
  }
  function taskTitle(project, item){
    const keys = boardKeys(project, item);
    const issue = project.issues?.find(i => keys.includes(i.key));
    const number = String(item.PR || '').match(/#(\d+)/)?.[1];
    const pr = project.prs.find(p => String(p.number) === number);
    return readableTitle(issue?.title || item._review?.title || pr?.title || item.Item.replace(/[-_]+/g, ' '));
  }
  function projectHtml(p){
      const used = new Set();
      const prByNum = Object.fromEntries(p.prs.map(pr => [String(pr.number), pr]));
      const cards = p.items.filter(it => !it._in_history && it._phase.phase !== 'DONE').map(it => {
        const ph = it._phase;
        const agents = p.workers.filter(w => w.item === it.Item);
        agents.forEach(w => used.add(w.id));
        const prs = [...String(it.PR || '').matchAll(/#(\d+)\b/g)].map(m => m[1]);
        const prHtml = prs.map(n => {
          const pr = prByNum[n];
          const rel = pr?.release;
          const relPill = rel ? `<a class="relbtn ${rel.state === 'failed' ? 'bad' : ''}" href="${linkTarget(rel.url)}" target="_blank">${rel.state === 'releasing' ? SPIN : '<span class="dot"></span>'}${rel.state === 'failed' ? 'Release failed — open the deploy run' : rel.state === 'approval' ? 'Prod deploy waits for your approval — approve it' : 'Releasing — watch the deploy'} ↗</a>` : '';
          return `<div class="pr"><a class="pill p-info" href="${prUrl(n, p.repo)}" target="_blank">PR #${n} ↗</a>${pr ? prPills(pr) : ''}</div>${pr && pr.title ? `<a class="prtitle" href="${prUrl(n, p.repo)}" target="_blank">${esc(pr.title)}</a>` : ''}${relPill}`;
        }).join('') || '<div class="empty">No PR yet.</div>';
        const issues = boardKeys(p, it);
        const issueHtml = issues.map(k => issueLink(k, undefined, p.repo)).join(' ');
        const agentHtml = agents.map(w => `<div class="agent"><span class="ad ${w.live === 'live' ? 'live' : 'other'}"></span>
          <div style="flex:1"><div class="t">${esc(w.title.split(':').slice(1).join(':').trim() || w.title)}</div><div class="w">${w.idle ? 'idle (kept)' : esc(w.live)}</div></div>${agentLink(w)}</div>`).join('')
          || '<div class="empty">No agent running.</div>';
        const ws = String(it.Worktree || it['Orca workspace (branch)'] || '').split('/').pop();
        const st = stageIndex(ph.phase);
        const finished = st === STAGES.length - 1;
        const early = st >= 0 && st <= 1;
        const plans = it._plans || [];
        const show = {
          pr: !early || prs.length > 0,
          agents: !finished && agents.length > 0,
          plans: plans.length > 0,
          tracker: !finished && issues.length > 0 && (early || ph.side),
          shots: (it._shots || []).length > 0,
          wait: !finished,
          ws: !finished,
        };
        return `<div class="box">
          <div class="top"><span class="name" data-item="${esc(it.Item)}" title="${esc(it.Item)}">${esc(taskTitle(p, it))}</span>${phasePill(it.Phase, ph)}${costPill(it._cost)}<span style="margin-left:auto">${orcaLink(it._path)}</span></div>
          ${pipeline(ph, it)}
          ${ph.phase === 'OWNER_TRY' ? humanTestLinks(p, it) : ''}
          ${show.wait ? `<div class="wait">${linkify(it['Waiting for'])}</div>` : ''}
          ${show.wait && it._latest ? `<div class="latest"><time>${esc(it._latest.at.startsWith(new Date().toLocaleDateString('sv')) ? it._latest.at.slice(11) : it._latest.at.slice(5, 10).replace('-', '.') + ' ' + it._latest.at.slice(11))}</time> ${linkify(it._latest.text.slice(0, 280))}</div>` : ''}
          ${show.wait ? sessionActivity(it) : ''}
          ${(it.ship_blockers || []).length ? `<div class="blockers" title="${esc((it.label_blockers || []).length ? 'Not labelled: ' + it.label_blockers.join('; ') : '')}"><b>Not queued yet:</b> ${it.ship_blockers.map(esc).join(' · ')}</div>` : ''}
          ${show.pr ? `<div class="sub"><h4>Pull request</h4>${prHtml}</div>` : ''}
          ${show.agents ? `<div class="sub"><h4>Agents</h4>${agentHtml}</div>` : ''}
          ${show.shots ? `<details class="sub shotbox" data-sk="${esc(p.id + '/' + it.Item)}" ${SHOTS_CLOSED.has(p.id + '/' + it.Item) ? '' : 'open'}><summary><h4>${shotHeading(it)}</h4></summary><div class="shots">${shotTiles(p, it)}</div></details>` : ''}
          ${show.plans ? `<div class="sub"><h4>Plans and reviews</h4><div class="plans">${(it._plans || []).map(f => `<a class="pill sp" href="/plan?f=${encodeURIComponent(p.id + '/plans/' + f)}" target="_blank">${esc(f.replace(String(it.Item) + '-', '').replace(/\.md$/, ''))} ↗</a>`).join('')}</div></div>` : ''}
          ${show.tracker ? `<div class="sub"><h4>Issues</h4><div>${issueHtml}</div></div>` : ''}
          ${show.ws && ws ? `<div class="ws">workspace · ${esc(ws.slice(0, 60))}</div>` : ''}
        </div>`;
      }).join('') || '<div class="empty">No items.</div>';
      const others = p.workers.filter(w => !used.has(w.id));
      const othersHtml = others.length ? `<h2 style="margin-top:16px">Other agents</h2><div class="card">${others.map(w => `<div class="agent"><span class="ad ${w.live === 'live' ? 'live' : 'other'}"></span><div style="flex:1"><div class="t">${esc(w.title)}</div><div class="w">${esc(w.workspace)} · ${esc(w.live)}</div></div>${agentLink(w)}</div>`).join('')}</div>` : '';
      const linked = p.issues === null && !p.tracker_project && !p.tracker_url;
      const logHtml = [...p.log].reverse().map(l => {
        const m = l.match(/^(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})?\s*(.*)$/);
        return `<li>${m && m[2] ? `<time>${m[2]}</time>` : ''}${linkify(m ? m[3] : l)}</li>`;
      }).join('');
      return `<div class="project">
        <div class="boxes">${cards}</div>
        ${othersHtml}
        <div class="grid" style="margin-top:16px">
          <div><h2>Recent activity</h2><ul class="log">${logHtml}</ul></div>
          <div><h2>${linked ? 'Issues on this board' : 'All tracker issues'}</h2><div class="card issues">${trackerIssues(p, linked)}</div></div>
        </div></div>`;
  }
  return {projectHtml, taskTitle};
}
