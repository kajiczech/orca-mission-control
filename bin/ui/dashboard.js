import { reviewCheck } from './review-check.js'
import { allowedUrl, esc, renderMarkdown } from './markdown.js'

const linkTarget = value => allowedUrl(value) ? esc(value) : '#'

export function start({fetch, confirm, alert, localStorage, location, interval, shotAttribute}) {
  let PHASES = ['DESIGN','PLAN_REVIEW','SIGNOFF','BUILDING','OWNER_TRY','AUDIT','REVIEW','MANUAL_TEST','PUSHED','SHEPHERD','APPROVAL','QUEUE','SHIP_CHECK','DONE'];
  let ALIAS = {HUMAN_TEST:'OWNER_TRY',BRAINSTORM:'DESIGN',PLAN:'DESIGN',CI:'SHEPHERD',LABELLED:'APPROVAL',MERGED:'SHIP_CHECK',RELEASED:'SHIP_CHECK',VERIFIED:'SHIP_CHECK'};
  // Repos and trackers come from /api (config.toml and each tracker's `describe`).
  let REPOS = {}, DEFAULT_REPO = null;
  const ghBase = repo => `https://github.com/${(REPOS[repo || DEFAULT_REPO] || {}).github || ''}`;
  const prUrl = (n, repo) => `${ghBase(repo)}/pull/${n}`;
  function trackers(){
    const seen = new Set();
    return Object.values(REPOS).map(r => r.tracker || {}).filter(t => t.key_pattern && t.issue_url && !t.key_pattern.startsWith('#'))
      .filter(t => !seen.has(t.key_pattern) && seen.add(t.key_pattern));
  }
  function issueUrl(key, repo){
    const options = repo && REPOS[repo]?.tracker?.key_pattern ? [REPOS[repo].tracker] : trackers();
    const t = options.find(t => new RegExp('^(?:' + t.key_pattern + ')$').test(key));
    return t?.issue_url ? t.issue_url.replace('{key}', encodeURIComponent(key.replace(/^#/, ''))) : null;
  }
  function issueLink(key, cls = 'lnk lin-l', repo){
    const url = issueUrl(key, repo);
    return allowedUrl(url) ? `<a class="${cls}" href="${esc(url)}" target="_blank">${esc(key)}</a>` : esc(key);
  }
  function urlLabel(url){
    const u = url.replace(/&amp;/g, '&');
    if (u.startsWith(location.origin + '/open?')) return 'Open in Orca ↗';
    const m = u.match(/github\.com\/([\w.-]+\/[\w.-]+)\/pull\/(\d+)/);
    if (m) return `${m[1] === (REPOS[DEFAULT_REPO] || {}).github ? '' : m[1].split('/')[1] + ' '}PR #${m[2]} ↗`;
    return u.replace(/^https?:\/\//, '').slice(0, 40) + ' ↗';
  }
  function linkifyText(html){
    let out = html.replace(/(^|[\s(,])#(\d{1,6})\b/g, (m, pre, n) => `${pre}<a class="lnk pr-l" href="${prUrl(n)}" target="_blank">#${n}</a>`);
    for (const t of trackers())
      out = out.replace(new RegExp('(?<![\\w/-])(?:' + t.key_pattern + ')(?![\\w-])', 'g'), k => issueLink(k));
    return out;
  }
  function linkify(html){
    // Raw URLs become links first; the #PR and issue-key rules run only on the text between them.
    return html.split(/(https?:\/\/[^\s<]+[^\s<.,;)])/).map((part, i) =>
      i % 2 ? `<a class="lnk" href="${part}" target="_blank">${urlLabel(part)}</a>` : linkifyText(part)).join('');
  }
  function orcaLink(path){
    return path ? `<a class="pill p-accent" href="/open?path=${encodeURIComponent(path)}" target="_blank" title="Switch Orca to this workspace">Open in Orca ↗</a>` : '';
  }
  function agentLink(w){
    return w.tab ? `<a class="pill p-ok" href="/agent?terminal=${encodeURIComponent(w.tab)}" target="_blank" title="Switch Orca to this agent's tab">Watch ↗</a>` : '';
  }
  function prLinks(text, repo){
    const nums = [...String(text || '').matchAll(/#(\d{1,6})\b/g)].map(m => m[1]);
    return nums.map(n => `<a class="pill p-info" href="${prUrl(n, repo)}" target="_blank">PR #${n} ↗</a>`).join('');
  }

  let SIDES = ['SIGNOFF_OWNER','BLOCKED_OWNER','BLOCKED_APPROVAL','FAILED','QUEUED','PAUSED','READY'];
  let SIDE_ALIAS = {};
  let DRIVERS = {SIGNOFF: 'OWNER', OWNER_TRY: 'OWNER'};
  function phaseOf(text){
    const t = String(text || '').toUpperCase();
    const found = [...SIDES, ...Object.keys(SIDE_ALIAS)].find(s => new RegExp('(^|[^A-Z0-9_])' + s + '([^A-Z0-9_]|$)').test(t));
    const side = SIDE_ALIAS[found] || found;
    let best = -1, bestPos = Infinity;
    for (const name of [...PHASES, ...Object.keys(ALIAS)]) {
      const m = t.match(new RegExp('\\b' + name + '\\b'));
      if (m && m.index < bestPos) { bestPos = m.index; best = PHASES.indexOf(ALIAS[name] || name); }
    }
    return {index: best, side};
  }

  // The five stages of the pipeline. A step of config.toml that is not listed joins the stage of the step before it.
  const STAGES = [['Design', ['DESIGN','PLAN_REVIEW','SIGNOFF']], ['Build', ['BUILDING','OWNER_TRY']],
    ['Check', ['AUDIT','REVIEW','MANUAL_TEST']], ['Ship', ['PUSHED','SHEPHERD','APPROVAL','QUEUE']],
    ['Live', ['SHIP_CHECK','DONE']]];
  const STEP_LABEL = {DESIGN:'design', PLAN_REVIEW:'plan review', SIGNOFF:'your sign-off', BUILDING:'build', OWNER_TRY:'you try it',
    AUDIT:'audit', REVIEW:'review', MANUAL_TEST:'manual test', PUSHED:'push', SHEPHERD:'CI', APPROVAL:'approval', QUEUE:'queue',
    SHIP_CHECK:'release', DONE:'done'};
  const stepLabel = id => STEP_LABEL[id] || id.replace(/_/g, ' ').toLowerCase();
  function stageIndex(name){
    const at = PHASES.indexOf(name);
    for (let i = at; i >= 0; i--) {
      const s = STAGES.findIndex(([, ids]) => ids.includes(PHASES[i]));
      if (s >= 0) return s;
    }
    return at >= 0 ? 0 : -1;
  }
  function stages(){
    return STAGES.map(([label], s) => [label, PHASES.filter(n => stageIndex(n) === s).map(id => [id, stepLabel(id)])])
      .filter(([, steps]) => steps.length);
  }
  function currentStep(phase){
    if (phase.side === 'SIGNOFF_OWNER' && PHASES.includes('SIGNOFF')) return 'SIGNOFF';
    if (phase.side === 'BLOCKED_APPROVAL') return 'APPROVAL';
    return phase.index >= 0 ? PHASES[phase.index] : null;
  }
  function pipeline(phase, item){
    // Extra steps for this item come from gates.jsonl lines with "after" (the step they follow) and "label".
    const gates = item._gates || {}, known = new Set(PHASES);
    const extras = Object.entries(gates).filter(([id, g]) => !known.has(id) && g.after);
    const groups0 = stages().map(([label, steps]) => [label, steps.flatMap(st => [st,
      ...extras.filter(([, g]) => g.after === st[0]).map(([id, g]) => [id, g.label || stepLabel(id)])])]);
    const flat = groups0.flatMap(([, steps]) => steps.map(([id]) => id));
    const extraNow = extras.map(([id]) => id).find(id => new RegExp('\\b' + id + '\\b').test(String(item.Phase || '').toUpperCase()));
    const cur = flat.indexOf(extraNow || currentStep(phase));
    const blocked = !!(phase.side && phase.side !== 'QUEUED' && phase.side !== 'PAUSED');
    let n = 0;
    const groups = groups0.map(([label, steps]) => {
      const nodes = steps.map(([id, sub]) => {
        const k = n++;
        let state = cur < 0 ? 'todo' : k < cur ? 'done' : k === cur ? (blocked ? 'blocked' : 'now') : 'todo';
        const g = gates[id];
        if (g && g.last === 'FAIL' && k !== cur) state = 'failed';
        if (g && g.last === 'SKIP' && k !== cur) state = 'skipped';
        // Owner steps are done only when gates.jsonl says so; passing them in phase order is not the owner's tick.
        const unseen = DRIVERS[id] === 'OWNER' && state === 'done' && !(g && (g.last === 'PASS' || g.last === 'SKIP'));
        if (unseen) state = 'missed';
        const mark = state === 'done' ? '✓' : state === 'blocked' ? '!' : state === 'failed' ? '✕' : '';
        const tip = !g ? '' : g.last === 'SKIP'
          ? ` title="${esc(`${sub}: skipped${g.reason ? ' — ' + g.reason : ''}`)}"`
          : ` title="${esc(`${sub}: ${g.fails} failed round${g.fails === 1 ? '' : 's'}; last ${g.last}${g.round ? ' (r' + g.round + ')' : ''}${g.time ? ' at ' + g.time : ''}`)}"`;
        const tip2 = unseen ? ` title="${esc(sub + ': never happened (no gate line)')}"` : tip;
        return `<div class="dn ${state}"${tip2}><div class="node">${mark}</div><div class="lab">${esc(sub)}</div></div>`;
      }).join('');
      const first = n - steps.length, last = n - 1;
      const gstate = cur < 0 ? 'todo' : last < cur ? 'done' : first <= cur ? 'now' : 'todo';
      return `<div class="dg ${gstate}"><div class="gh">${label}</div><div class="gn">${nodes}</div></div>`;
    }).join('');
    const detail = String(item.Phase || '').replace(/_/g, ' ').toLowerCase();
    const caption = phase.side === 'QUEUED' || detail === PHASES[phase.index]?.replace(/_/g, ' ').toLowerCase() ? '' : detail;
    return `<div class="dstep">${groups}</div>${caption ? `<div class="now-cap">${esc(caption.slice(0, 90))}</div>` : ''}`;
  }

  function phasePill(text, phase){
    if (phase.side === 'QUEUED') return '<span class="pill p-mute">queued</span>';
    if (phase.side === 'PAUSED') return '<span class="pill p-mute">paused</span>';
    if (phase.side) return `<span class="pill p-warn">${esc(phase.side.replace('_',' ').toLowerCase())}</span>`;
    if (phase.index >= 0) return `<span class="pill sp">${esc(PHASES[phase.index].replace('_',' ').toLowerCase())}</span>`;
    return `<span class="pill p-mute">${esc(String(text).slice(0,30) || '—')}</span>`;
  }

  function prPills(pr){
    const out = [];
    out.push(pr.state === 'MERGED' ? '<span class="pill p-ok">merged</span>' : pr.state === 'CLOSED' ? '<span class="pill p-bad">closed</span>' : '<span class="pill p-info">open</span>');
    if (pr.isInMergeQueue) out.push(`<span class="pill p-accent">merge queue · ${esc((pr.queue||'').toLowerCase())}</span>`);
    const rd = pr.reviewDecision;
    if (rd) out.push(`<span class="pill ${rd === 'APPROVED' ? 'p-ok' : rd === 'CHANGES_REQUESTED' ? 'p-warn' : 'p-mute'}">review: ${esc(rd.replace('_',' ').toLowerCase())}</span>`);
    const ck = pr.checks;
    if (ck) out.push(`<span class="pill ${ck === 'SUCCESS' ? 'p-ok' : ck === 'FAILURE' || ck === 'ERROR' ? 'p-bad' : 'p-info'}">checks: ${esc(ck.toLowerCase())}</span>`);
    return out.join('');
  }

  function issuePill(state){
    const cls = {IN_REVIEW: 'p-info', IN_PROGRESS: 'p-accent', DONE: 'p-ok'}[state] || 'p-mute';
    return `<span class="pill ${cls}">${esc(String(state).replace(/_/g, ' ').toLowerCase())}</span>`;
  }

  // Shared event handlers work in the browser and in an isolated Orca frame.
  document.addEventListener('input', e => {
    if (e.target.matches('.resolve input')) {
      const box = e.target.closest('.resolve');
      delete box.dataset.changed;
      replyErrors.delete(box.dataset.ids);
      replyState(box);
    }
  });
  document.addEventListener('toggle', e => {
    if (e.target.matches('details.shotbox')) shotToggle(e.target);
  }, true);
  document.addEventListener('click', e => {
    const shot = e.target.closest('.shots a[data-cap]');
    if (shot) { e.preventDefault(); openShot(shot); return; }
    const b = e.target.closest('button');
    if (!b || b.disabled) return;
    if (b.matches('.review-more')) {
      b.setAttribute('aria-expanded', String(b.getAttribute('aria-expanded') !== 'true'));
      fitReviewShots(b);
      return;
    }
    if (b.matches('[data-cleanup]')) return freePorts();
    if (b.matches('.relhead .jump')) document.getElementById('rollback-title').scrollIntoView();
    if (b.matches('.resolve .respond')) answerNeed(b.closest('.resolve'), 'respond');
    if (b.matches('.resolve .close')) answerNeed(b.closest('.resolve'), 'resolve');
    if (b.matches('.approve button')) approvePr(b.closest('.approve').querySelector('textarea').dataset.n, b);
    const app = b.closest('.rel[data-app]')?.dataset.app;
    if (!app) return;
    if (b.hasAttribute('data-latest')) releaseLatest(app);
    if (b.hasAttribute('data-upto')) releaseUpTo(app, Number(b.dataset.upto));
    if (b.hasAttribute('data-rollback')) rollBack(app, Number(b.dataset.rollback));
  });

  const SHOTS_CLOSED = new Set(JSON.parse(localStorage.getItem('shotsClosed') || '[]'));
  function shotToggle(d){ d.open ? SHOTS_CLOSED.delete(d.dataset.sk) : SHOTS_CLOSED.add(d.dataset.sk); localStorage.setItem('shotsClosed', JSON.stringify([...SHOTS_CLOSED])); }
  let shotList = [], shotAt = 0;
  function showShot(){
    const a = shotList[shotAt], box = document.getElementById('lightbox');
    box.innerHTML = `<button class="lbnav prev" aria-label="Previous">‹</button><div class="lbimage"><img alt="${esc(a.dataset.cap)}"></div><button class="lbnav next" aria-label="Next">›</button>
      <div class="lbtools"><button class="lbzoom">Zoom in</button><span>${esc(a.dataset.cap)} · ${shotAt + 1} / ${shotList.length}</span><button>Close</button></div>`;
    const source = a.querySelector('img'), target = box.querySelector('img');
    if (source.dataset.shot && !source.src) source.addEventListener('load', () => { target.src = source.src; }, {once:true});
    else target.src = source.src || a.href;
    const zoom = box.querySelector('.lbzoom');
    zoom.onclick = e => {
      e.stopPropagation();
      zoom.textContent = box.querySelector('.lbimage').classList.toggle('zoom') ? 'Fit' : 'Zoom in';
    };
    box.querySelector('img').onclick = e => { e.stopPropagation(); zoom.click(); };
    box.querySelector('.prev').onclick = e => { e.stopPropagation(); stepShot(-1); };
    box.querySelector('.next').onclick = e => { e.stopPropagation(); stepShot(1); };
  }
  function stepShot(n){ shotAt = (shotAt + n + shotList.length) % shotList.length; showShot(); }
  function openShot(a){
    let box = document.getElementById('lightbox');
    if (!box) {
      box = document.createElement('div'); box.id = 'lightbox';
      box.onclick = () => box.classList.remove('on');
      document.addEventListener('keydown', e => {
        if (!box.classList.contains('on')) return;
        if (e.key === 'Escape') box.classList.remove('on');
        else if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); stepShot(1); }
        else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); stepShot(-1); }
      });
      document.body.appendChild(box);
    }
    shotList = [...a.closest('.shots').querySelectorAll('a')];
    shotAt = shotList.indexOf(a);
    showShot();
    box.classList.add('on');
    return false;
  }

  function humanTestLinks(p, it){
    const h = it._human;
    if (!h) return '';
    const down = h.url && h.up === false ? `<span class="pill p-warn">${esc(h.url.replace(/^https?:\/\//, ''))} is not running — the brain is restarting it</span>` : '';
    const test = h.url && h.up !== false ? `<a class="testbtn" href="/testtab?p=${encodeURIComponent(p.id)}&item=${encodeURIComponent(it.Item)}" target="_blank">▶ Test here: ${esc(h.url.replace(/^https?:\/\//, ''))} ↗</a>` : '';
    const steps = /^review-\d+$/.test(it.Item) ? '' : `<a class="pill sp s-check" href="/plan?f=${encodeURIComponent(p.id + '/plans/' + h.file)}" target="_blank">${/^review-/.test(it.Item) ? 'Review guide and my take' : 'Test steps'} ↗</a>`;
    const sims = (h.simulators || []).map(dev => `<a class="pill sp s-build" href="/sim?p=${encodeURIComponent(p.id)}&item=${encodeURIComponent(it.Item)}&device=${encodeURIComponent(dev)}" target="_blank">📱 ${esc(dev)} ↗</a>`).join('');
    return `<div class="testrow">${test}${down}${sims}${steps}</div>`;
  }

  function agentsFor(d, project, item, text){
    const t = String(text || '').toLowerCase();
    const pool = project ? [project] : d.projects;
    let found = [];
    for (const p of pool) {
      for (const it of p.items) {
        const ids = String(it.Issues || '').match(/[A-Z]+-\d+/g) || [];
        const named = item ? it === item : (t.includes(String(it.Item).toLowerCase()) || ids.some(i => t.includes(i.toLowerCase())));
        if (!named) continue;
        const base = String(it._path || '').split('/').pop();
        found.push(...p.workers.filter(w => w.live === 'live' && w.tab &&
          ((base && String(w.path || '').endsWith('/' + base)) || String(w.title).toLowerCase().startsWith(String(it.Item).toLowerCase()))));
      }
    }
    return [...new Map(found.map(w => [w.tab, w])).values()].sort((a, b) => a.idle - b.idle).slice(0, 3);
  }
  function talkLinks(d, project, item, text){
    const found = agentsFor(d, project, item, text);
    if (!found.length && d.dispatcher) return `<a class="pill talk" href="/agent?terminal=${encodeURIComponent(d.dispatcher)}" target="_blank">Talk to dispatcher ↗</a>`;
    return found.map(w => `<a class="pill talk" href="/agent?terminal=${encodeURIComponent(w.tab)}" target="_blank">Talk to ${esc(String(w.title).replace(/^[\w-]+:\s*/, ''))}${w.idle ? ' (idle)' : ''} ↗</a>`).join(' ');
  }

  // Bridge the gap until the next snapshot, including refreshes already in flight.
  const answered = new Set();
  function resolveBox(d, e){
    const p = d.projects.find(x => x.id === e.project), it = p && p.items.find(x => x.Item === e.item);
    const agent = agentsFor(d, p || null, it || null, e.text)[0];
    const tip = 'reply-tip-' + encodeURIComponent(JSON.stringify(e.ids));
    return `<div class="resolve" data-ids="${esc(JSON.stringify(e.ids))}" data-revision="${esc(window.lastData?._revisions?.['need:' + JSON.stringify(e.ids)])}" data-project="${esc(e.project || '')}" data-line="${esc((e.item ? e.item + ': ' : '') + e.text)}" data-agent="${esc(agent ? agent.tab : '')}">
      <input type="text" maxlength="1500" aria-label="Reply" aria-describedby="${tip}" enterkeyhint="send" placeholder="Reply to ${agent ? 'agent and dispatcher' : 'dispatcher'}">
      <span class="reply-action">
        <button class="respond" aria-describedby="${tip}" disabled>Respond</button>
        <span class="reply-tip" id="${tip}" role="tooltip">Respond or press Enter to send your reply and clear ${e.ids.length > 1 ? 'all '+e.ids.length+' requests' : 'this request'}. The agent will ask again if needed.</span>
      </span>
      <button class="close">Mark resolved</button>
      <span class="rstate" role="status"></span></div>`;
  }
  const SPIN = '<span class="spin" aria-hidden="true"></span>';
  const waiting = (el, text) => { el.innerHTML = SPIN + esc(text); };
  const sending = new Set(), replyErrors = new Map();
  function replyState(box){
    const field = box.querySelector('input'), busy = sending.has(box.dataset.ids);
    field.disabled = busy || !!(window.lastData.dry || window.lastData.syncing);
    const changed = !!box.dataset.changed;
    box.querySelector('.respond').disabled = field.disabled || changed || !field.value.trim();
    const status = box.querySelector('.rstate'), error = replyErrors.get(box.dataset.ids);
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
    const {ids:key, project, line, agent, changed} = box.dataset;
    const field = box.querySelector('input'), note = field.value;
    if (changed || field.disabled || sending.has(key) || (action === 'respond' && !note.trim())) return;
    const ids = JSON.parse(key);
    sending.add(key);
    replyErrors.delete(key);
    replyState(box);
    const findBox = () => [...document.querySelectorAll('.resolve')].find(el => el.dataset.ids === key);
    try {
      const r = await fetch('/'+action, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Mission-Control': action},
        body: JSON.stringify({ids, project, line, agent, note})});
      if (!r.ok) {
        replyErrors.set(key, 'Could not confirm delivery. Check before retrying.');
        return;
      }
      drafts.delete(fieldKey(field));
      const current = findBox();
      if (current) current.querySelector('input').value = '';
      answered.add(key);
      keepTyping(() => renderView(window.lastData));
    } catch {
      replyErrors.set(key, 'Delivery unconfirmed. Check before retrying.');
    } finally {
      sending.delete(key);
      const current = findBox();
      if (current) replyState(current);
    }
  }
  function renderServices(d){
    const el = document.getElementById('services');
    const servers = d.services || [], docker = d.docker || [];
    const stale = servers.filter(x => x.state === 'STALE').length;
    const portLinks = ports => ports.map(n => `<a class="port" href="http://localhost:${n}" target="_blank">:${n}</a>`).join(' ');
    const rows = servers.map(x => `<tr class="${x.state === 'STALE' ? 'stale' : ''}">
        <td><span class="pill ${x.state === 'STALE' ? 'p-warn' : 'p-ok'}" title="${esc(x.why)}">${x.state === 'STALE' ? 'stale' : 'in use'}</span></td>
        <td>${portLinks(x.ports)}</td><td>${esc(x.kind || '')}</td>
        <td>${x.item ? `<b>${esc(x.item)}</b> <span class="muted">${esc(x.project)}</span>` : `<span class="muted mono">${esc(x.folder.slice(-60))}</span>`}</td>
        <td class="muted">${x.age_h} h</td><td class="muted">pid ${x.pid}</td></tr>`).join('');
    const drows = docker.map(x => `<tr><td><span class="pill p-mute">docker</span></td><td>${portLinks(x.ports)}</td>
        <td>${esc(x.name)}${x.count > 1 ? ` <span class="muted">×${x.count}</span>` : ''}</td>
        <td class="muted mono">${esc((x.folder || '').slice(-60))}</td>
        <td class="muted">${esc(x.age || '')}</td><td></td></tr>`).join('');
    el.innerHTML = `<div class="card svc">
      <div class="svchead"><span>${servers.length} dev server${servers.length === 1 ? '' : 's'} · ${docker.reduce((a, x) => a + x.count, 0)} Docker containers</span>
      ${stale ? `<button class="relbtn" data-cleanup><span class="dot"></span>Free ${stale} stale port${stale === 1 ? '' : 's'}</button>` : '<span class="pill p-ok">no stale dev servers</span>'}</div>
      <table>${rows || '<tr><td colspan=6 class="muted">No local dev server is running.</td></tr>'}${drows}</table></div>`;
  }

  function currentView(d){
    const v = localStorage.getItem('view');
    const shown = ['history', ...(d.areas && d.areas.team_reviews === 'on' ? ['reviews'] : []), ...(d.areas && d.areas.releases === 'on' ? ['releases'] : [])];
    return shown.includes(v) ? v : 'projects';
  }
  function renderMode(d){
    REPOS = d.repos || {}; DEFAULT_REPO = Object.keys(REPOS)[0] || null;
    document.getElementById('nav-reviews').style.display = d.areas && d.areas.team_reviews === 'on' ? '' : 'none';
    document.getElementById('nav-releases').style.display = d.areas && d.areas.releases === 'on' ? '' : 'none';
    document.getElementById('dry').style.display = d.dry ? 'block' : 'none';
    const mode = document.getElementById('mode'), on = Object.entries(d.writes || {}).filter(([, v]) => v === 'on').map(([k]) => k);
    mode.style.display = '';
    mode.textContent = d.dry ? 'Preview' : d.read_only ? 'READ-ONLY' : 'Autonomous · ' + on.join(', ');
    mode.className = 'pill ' + (d.dry || d.read_only ? 'p-warn' : 'p-info');
    mode.title = 'Write kinds in config.toml [writes]: ' + Object.entries(d.writes || {}).map(([k, v]) => `${k} ${v}`).join(', ');
  }
  function renderActions(rows){
    const el = document.getElementById('actions');
    el.innerHTML = rows.length ? `<div class="card"><table>${rows.map(r => `<tr>
        <td class="muted mono">${esc(String(r.at || '').replace('T', ' ').slice(0, 16))}</td>
        <td><span class="pill p-mute">${esc(r.kind)}</span></td>
        <td class="mono">${esc((r.argv || []).join(' ').slice(0, 120))}</td>
        <td>${esc(r.item || '')}</td>
        <td class="muted">${r.exit_code ? `<span class="pill p-bad">exit ${esc(r.exit_code)}</span> ` : ''}${esc(r.undo || '')}</td></tr>`).join('')}</table></div>`
      : '<div class="card muted">No outside write yet.</div>';
  }
  function costPill(c){
    if (!c) return '';
    const k = c.tokens >= 1e6 ? (c.tokens / 1e6).toFixed(1) + 'M' : Math.round(c.tokens / 1e3) + 'k';
    return `<span class="pill p-mute" title="tokens and agent minutes used by this item so far${c.over ? ' — over the step budget' : ''}">${c.over ? '⚠ ' : ''}${k} tokens · ${Math.round(c.minutes)} min</span>`;
  }
  function renderView(d){
    renderMode(d);
    renderActions(d.actions || []);
    const view = currentView(d);
    document.querySelectorAll('.views a').forEach(a => {
      a.classList.toggle('on', a.dataset.view === view);
      if (a.dataset.view === view) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    const rev = d.projects.find(p => p.id === 'REVIEWS');
    const isRev = e => e.project === 'REVIEWS' || (!e.project && /\breview-\d+|\bREVIEWS\b|Review ready/i.test(e.text));
    const ready = rev ? rev.items.filter(it => /READY/.test(it.Phase || '')).length : 0;
    document.getElementById('revcount').textContent = ready || '';
    const needs = (d.needs || []).filter(e => !answered.has(JSON.stringify(e.ids)));
    const part = view === 'reviews'
      ? {...d, projects: rev ? [rev] : [], needs: needs.filter(isRev)}
      : view === 'releases' ? {...d, projects: [], needs: needs.filter(e => /^deploy/.test(e.kind) || /\brelease/i.test(e.text || '')), elsewhere: needs.length}
      : view === 'history' ? {...d, projects: [], needs: []}
      : {...d, projects: d.projects.filter(p => p.id !== 'REVIEWS' && p.show_tab !== false), needs: needs.filter(e => !isRev(e))};
    render(part, d);
    document.getElementById('tabs').style.display = view === 'projects' ? '' : 'none';
    document.getElementById('projects').style.display = view === 'projects' ? '' : 'none';
    document.getElementById('reviews').style.display = view === 'reviews' ? '' : 'none';
    document.getElementById('releases').style.display = view === 'releases' ? '' : 'none';
    document.getElementById('history').style.display = view === 'history' ? '' : 'none';
    document.getElementById('stats').style.display = ['releases', 'history'].includes(view) ? 'none' : '';
    document.getElementById('actions-sec').style.display = view === 'projects' ? '' : 'none';
    if (view === 'reviews') {
      renderReviewCheck(d);
      renderReviews(rev);
    }
    if (view === 'releases') renderReleases(d.releases || []);
    if (view === 'history') renderHistory(d.history || []);
    if (d.dry || d.syncing) {
      document.querySelectorAll('.approve textarea,.approve button,[data-cleanup],'
        + '[data-latest],[data-upto],[data-rollback]').forEach(control => { control.disabled = true; });
    }
  }
  function renderHistory(list){
    document.getElementById('histlist').innerHTML = list.map(p => `<div class="card rel">
        <div class="relhead"><h3>${esc(p.name)}</h3><span class="pill ${p.active ? 'p-info' : 'p-mute'}">${p.active ? 'active' : 'closed'}</span>
          ${p.tracker_url ? `<a class="pill p-mute" href="${linkTarget(p.tracker_url)}" target="_blank">Tracker ↗</a>` : ''}</div>
        ${p.items.map(r => `<div class="relpr"><div><div class="t">${esc(readableTitle(r.item.replace(/[-_]+/g, " ")))} ${r.prs.map(n => prNum(n, p.repo)).join(' ')}</div>
          <div class="m">${r.issues.map(id => issueLink(id, '', p.repo)).join(', ')}${r.pending ? ' <span class="pill p-warn">Released · verification pending</span>' : r.done ? ' · finished ' + esc(r.done) : ''}</div></div></div>`).join('')}
      </div>`).join('') || '<div class="card muted">Nothing finished yet.</div>';
  }
  // --- Releases ---------------------------------------------------------------------------------------------------
  function ago(iso){
    const s = (Date.now() - new Date(iso)) / 1000;
    const rel = s < 3600 ? `${Math.max(1, Math.round(s / 60))} min ago` : s < 86400 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} d ago`;
    return `<span title="${esc(new Date(iso).toLocaleString())}">${rel}</span>`;
  }
  const shaLink = (sha, repo) => `<a class="sha" href="${ghBase(repo)}/commit/${esc(sha)}" target="_blank">${esc(sha.slice(0, 10))}</a>`;
  const prNum = (n, repo) => n ? `<a class="lnk pr-l" href="${prUrl(n, repo)}" target="_blank">#${n}</a>` : '';
  const aid = a => `${a.repo}/${a.key}`;
  // What shipping these PRs (newest first) means; warn, never block.
  function shipWarnings(app, prs){
    const out = [];
    const migrations = prs.flatMap(p => p.migrations || []);
    if (migrations.length) out.push(`DB migration added: ${migrations.map(m => m.split('/').slice(-3).join('/')).join(', ')}`);
    const schema = prs.filter(p => p.schema);
    if (schema.length) out.push(`API schema changes in ${schema.map(p => '#' + (p.number || p.sha.slice(0, 10))).join(', ')}: release the other apps after this`);
    const first = [...new Set(prs.flatMap(p => p.deploy_first || []))];
    const firstApp = (window.lastData.releases || []).find(x => x.repo === app.repo && x.deploy_first);
    if (first.length) out.push(`Release ${firstApp ? firstApp.name : 'the deploy-first app'} first: this build needs the API schema change of ${first.map(n => '#' + n).join(', ')}, which is not live yet`);
    return out;
  }
  function renderReleases(apps){
    const el = document.getElementById('rellist');
    el.innerHTML = apps.map(a => {
      if (a.error) return `<div class="card rel"><div class="relhead"><h3>${esc(a.name)}</h3><span class="pid">${esc(a.environment)}</span></div><div class="warn">Cannot read: ${esc(a.error)}</div></div>`;
      const prs = a.prs || [];
      const latestShips = prs.filter(p => (a.latest_ships || []).includes(p.sha));
      const seenRuns = new Set();
      const latestRow = a.latest ? prs.findIndex(p => p.run?.run_id === a.latest.run_id) : -1;
      const latestButton = `<button class="go" data-latest="1">Release latest</button>`;
      function releaseControl(p, i) {
        if (i === latestRow) return latestButton;
        const run = p.run?.run_id;
        if (!run || run === a.latest?.run_id || seenRuns.has(run))
          return `<span class="why">${esc(p.no_run || '')}</span>`;
        seenRuns.add(run);
        return `<button class="go small" data-upto="${i}">Release up to here</button>`;
      }
      const rows = prs.map((p, i) => `<div class="relpr" data-i="${i}">
          <div><div class="t">${esc(readableTitle(p.title))} ${prNum(p.number, a.repo)}</div>
            <div class="m">${esc(p.author)} · merged ${ago(p.merged)} · ${shaLink(p.sha, a.repo)}</div>
            ${(w => w.length ? `<div class="warns">${w.map(x => `<div class="warn">⚠ ${esc(x)}</div>`).join('')}</div>` : '')(shipWarnings(a, [p]))}</div>
          <div class="acts">${releaseControl(p,i)}</div></div>`).join('');
      return `<div class="card rel" data-app="${esc(aid(a))}">
        <div class="relhead"><h3>${esc(a.name)}</h3><span class="pid">${esc(a.environment)}</span>
          <span class="pill ${prs.length ? 'p-warn' : 'p-ok'}">${prs.length ? prs.length + ' unreleased PR' + (prs.length === 1 ? '' : 's') : 'up to date'}</span></div>
        <div class="live"><b>Live now</b> ${shaLink(a.live.sha, a.repo)} · ${ago(a.live.at)} · ${prNum(a.live.number, a.repo)} ${esc(readableTitle(a.live.title))}
          ${a.live.url ? `<a class="pill p-mute" href="${linkTarget(a.live.url)}" target="_blank">run ↗</a>` : ''}</div>
        ${(a.deploying || []).map(x => `<div class="live"><span class="pill p-info">deploying now</span> ${shaLink(x.sha, a.repo)} <a class="pill p-mute" href="${linkTarget(x.url)}" target="_blank">run ↗</a></div>`).join('')}
        <div class="latest">${a.latest
          ? `${latestRow < 0 ? latestButton : ''}
             <span class="m">ships ${latestShips.length} PR${latestShips.length === 1 ? '' : 's'} · ${shaLink(a.latest.sha, a.repo)}</span>
             <a class="pill p-mute" href="${linkTarget(a.latest.url)}" target="_blank">waiting run ↗</a>`
          : `<span class="m">${prs.length ? 'No deploy run waits for approval yet.' : 'Nothing to release.'}</span>`}${relState('release', aid(a))}</div>
        ${rows}</div>`;
    }).join('') || '<div class="card muted"><span class="spin" aria-hidden="true"></span>Loading the deploys from GitHub…</div>';
    document.getElementById('rollback').innerHTML = apps.filter(a => !a.error).map(a => `<div class="card rel" data-app="${esc(aid(a))}">
        <div class="relhead"><h3>${esc(a.name)}</h3><span class="m">"Rollback" removes that deploy and every newer one: it re-runs the production deploy just before it, which then waits for your approval like any production deploy. Other environments are not touched.</span></div>
        ${(a.history || []).map(h => `<div class="relpr">
          <div><div class="t">${shaLink(h.sha, a.repo)} ${prNum(h.number, a.repo)} ${esc(h.title)}</div>
            <div class="m">went live ${ago(h.at)}${h.url ? ` · <a href="${linkTarget(h.url)}" target="_blank">run ↗</a>` : ''}</div>
            ${h.removes.length ? `<div class="m">removes ${h.removes.length} PR${h.removes.length === 1 ? '' : 's'}:<br>${h.removes.map(u => `${prNum(u.number, a.repo)} ${esc(u.title)}`).join('<br>')}</div>` : ''}
            ${h.warnings.length ? `<div class="warns">${h.warnings.map(w => `<div class="warn">⚠ ${esc(w)}</div>`).join('')}</div>` : ''}</div>
          <div class="acts">${h.can_rerun
            ? `<button class="go small back" data-rollback="${esc(h.run_id)}">Rollback</button>`
            : '<span class="why">older than 30 days: GitHub cannot re-run it</span>'}</div></div>`).join('') || '<div class="m">No earlier successful production deploy found.</div>'}
        <div class="latest">${relState('rollback', aid(a))}</div></div>`).join('');
  }
  const relApp = id => (window.lastData.releases || []).find(a => aid(a) === id);
  function shipList(prs){ return prs.map(p => `  #${p.number || p.sha.slice(0, 10)} ${p.title} (${p.author})`).join('\n') || '  (no PR under the app paths; the run ships other changes)'; }
  // The last answer per card survives the 15 s refresh.
  const relResults = {};
  const relState = (action, key) => { const r = relResults[action + ':' + key]; return `<span class="rstate ${r ? r.tone : ''}">${r && r.tone === 'wait' ? SPIN : ''}${esc(r ? r.text : '')}</span>`; };
  async function postRelease(action, key, runId, card, question){
    if (!(await confirm(question))) return;
    if (!card.isConnected) return alert('The list changed. Check the release and try again.');
    const show = (text, tone) => { relResults[action + ':' + key] = {text, tone}; const st = card.querySelector('.rstate'); st.className = 'rstate ' + tone; tone === 'wait' ? waiting(st, text) : st.textContent = text; };
    card.querySelectorAll('button').forEach(b => b.disabled = true);
    show(action === 'release' ? 'approving…' : 'starting the re-run…', 'wait');
    try {
      const r = await fetch('/' + action, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Mission-Control': action},
        body: JSON.stringify({app: relApp(key).key, repo: relApp(key).repo, run_id: runId})});
      show(await r.text(), r.ok ? 'ok' : 'bad');
    } catch (e) { show('Failed: ' + e, 'bad'); }
    keepTyping(() => renderView(window.lastData));
  }
  function releaseQuestion(a, prs){
    const warns = shipWarnings(a, prs);
    return `Release ${a.name} to production (${a.environment})?\n\nThese PRs ship:\n${shipList(prs)}` + (warns.length ? `\n\nWarnings:\n${warns.map(w => '  ⚠ ' + w).join('\n')}` : '');
  }
  function releaseLatest(key){
    const a = relApp(key), card = document.querySelector(`#rellist .rel[data-app="${key}"]`);
    postRelease('release', key, a.latest.run_id, card, releaseQuestion(a, a.prs.filter(p => a.latest_ships.includes(p.sha))));
  }
  function releaseUpTo(key, i){
    const a = relApp(key), card = document.querySelector(`#rellist .rel[data-app="${key}"]`);
    postRelease('release', key, a.prs[i].run.run_id, card, releaseQuestion(a, a.prs.slice(i)));
  }
  function rollBack(key, runId){
    const a = relApp(key), h = a.history.find(x => x.run_id === runId), card = document.querySelector(`#rollback .rel[data-app="${key}"]`);
    const q = `Roll back ${h.title} on ${a.name}?\n\nThis removes:\n${h.removes.map(u => `  #${u.number} ${u.title}`).join('\n') || '  (no PR under the app paths)'}\n\nIt re-runs the production deploy of ${h.target_sha.slice(0, 10)}, which then waits for your approval in GitHub like any production deploy.`
      + (h.warnings.length ? `\n\nWarnings:\n${h.warnings.map(w => '  ⚠ ' + w).join('\n')}` : '');
    postRelease('rollback', key, runId, card, q);
  }
  // Hovering a release button marks the PRs that ship together: that PR and every older one.
  document.addEventListener('mouseover', e => {
    const b = e.target.closest('#rellist button'); if (!b) return;
    const card = b.closest('.rel'), a = relApp(card.dataset.app);
    card.querySelectorAll('.relpr').forEach(r => r.classList.toggle('ships',
      b.dataset.latest ? a.latest_ships.includes(a.prs[+r.dataset.i].sha) : +r.dataset.i >= +b.dataset.upto));
  });
  document.addEventListener('mouseout', e => {
    const b = e.target.closest('#rellist button'); if (b) b.closest('.rel').querySelectorAll('.relpr.ships').forEach(r => r.classList.remove('ships'));
  });
  async function freePorts(){
    const r = await fetch('/freeports', {method: 'POST', headers: {'X-Mission-Control': 'freeports'}});
    const w = window.open('', '_blank');
    if (w) w.document.body.innerHTML = '<pre style="font:13px ui-monospace,Menlo,monospace;white-space:pre-wrap">' + esc(await r.text()) + '</pre>';
  }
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
  const renderReviewCheck = reviewCheck(fetch);

  const reviewGridObserver = new ResizeObserver(entries => {
    for (const {target, contentRect} of entries)
      if (contentRect.width && target.isConnected) fitReviewShots(target.nextElementSibling);
  });
  function reviewShots(rev, it){
    return (it._shots || []).map(f => { const u = '/shot?f=' + encodeURIComponent(rev.id + '/screenshots/' + it.Item + '/' + f); const cap = f.split('/').pop().replace(/\.\w+$/, '').replace(/^\d+[-_]/, '').replace(/[-_]/g, ' '); return `<a href="${u}" data-cap="${esc(cap)}"><img loading="lazy" ${shotAttribute}="${u}" alt="${esc(cap)}"><span>${esc(cap)}</span></a>`; }).join('');
  }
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
    return t.toLowerCase().replace(/_/g, ' ');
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
      const url = prUrl(n, rev.repo);
      const shots = reviewShots(rev, it);
      const files = (r.files || []).map(f => `<div><a href="${url}/files" target="_blank">${esc(f.path)}</a> <span class="add">+${f.add}</span> <span class="del">-${f.del}</span></div>`).join('');
      const det = (k, title, body) => `<details data-k="${n}-${k}" ${open.has(n + '-' + k) || (k === 'shots' && !closed.has(n + '-' + k)) ? 'open' : ''}><summary>${title}</summary>${body}</details>`;
      const expanded = open.has(n + '-all') || ((!r.approved || r.since) && !closed.has(n + '-all'));
      return `<details class="card rev ${r.approved ? 'done' : ''}" data-k="${n}-all" ${expanded ? 'open' : ''}><summary class="revsum">
        <div class="revhead"><div><div class="t">${r.approved ? '<span class="pill p-ok appr">✓ Approved</span> ' : ''}${r.since ? `<span class="pill p-warn appr">changed since your approval</span> ` : ''}${esc(r.title || it['Last event'] || it.Item)}</div>
          <div class="m">${esc(r.author || '')} · ${esc(it.Issues || '')} · ${esc(r.branch || '')} · +${r.additions ?? '?'} −${r.deletions ?? '?'} in ${(r.files || []).length} files · ${esc(it.Ports || '')}</div></div>
          ${reviewStatus(it.Phase) ? `<span class="pill ${/READY/.test(ph) ? 'p-ok' : 'p-warn'}">${esc(reviewStatus(it.Phase))}</span>` : ''}</div></summary>
        <div class="acts">${it._human && (it._human.url || (it._human.simulators || []).length) ? humanTestLinks(rev, it).replace(/<a class="pill sp s-check"[\s\S]*?<\/a>|<a class="testbtn rev"[\s\S]*?<\/a>/g, '') : ''}
          <a class="pill p-info" href="${url}" target="_blank">PR #${esc(n)} ↗</a><a class="pill p-info" href="${url}/files" target="_blank">Files changed ↗</a>${orcaLink(it._path)}${talkLinks(window.lastData, rev, it)}</div>
        ${shots ? det('shots', `Screenshots · ${(it._shots || []).length}${it._shot_run ? ` · ${esc(it._shot_run.replace('run-', 'run '))}` : ''}${it._shot_pending ? ' · a new run is being taken' : ''}`, `<div class="shots">${shots}</div><button type="button" class="review-more" hidden aria-expanded="${full.has(n + '-shots')}"></button>`) : (it._shot_pending ? '<p class="muted">Screenshots are being taken…</p>' : '')}
        ${r.since ? `<div class="since"><b>Changed since your approval</b> · <a href="${linkTarget(r.since.url)}" target="_blank">diff since approval ↗</a>${sinceVerdict(r.guide)}
          <div class="files">${r.since.commits.map(c => `<div>${esc(c.sha)} ${c.merge ? '<span class="m">merged the base branch into the branch (no own change)</span>' : esc(c.title)} <span class="m">${esc(c.author || '')}</span></div>`).join('')}</div>
          <div class="files m">${r.since.files.map(f => `${esc(f.path)} <span class="add">+${f.add}</span> <span class="del">-${f.del}</span>`).join('<br>')}</div></div>` : ''}
        ${det('guide', 'Review guide', `<div class="guide">${reviewGuide(r)}</div>`)}
        ${files ? det('files', `Changed files · ${(r.files || []).length}`, `<div class="files">${files}</div>`) : ''}
        <div class="approve">${r.approved ? '<span class="pill p-ok">✓ You approved this PR</span>' : `<textarea data-n="${n}" placeholder="Optional comment with the approval">${esc(notes[n] || '')}</textarea><button>✓ Approve on GitHub</button><span class="astate"></span>`}</div>
      </details>`;
    }).join('') : '<div class="card muted">No review requests right now. When a teammate asks you to review a PR, it shows here.</div>';
    el.querySelectorAll('.review-more').forEach(b => reviewGridObserver.observe(b.previousElementSibling));
  }
  async function approvePr(n, btn){
    if (!(await confirm(`Approve PR #${n} on GitHub as you?`))) return;
    if (!btn.isConnected) return alert('The review changed. Check it and try again.');
    const box = btn.closest('.approve'), st = box.querySelector('.astate');
    btn.disabled = true; waiting(st, 'approving…');
    const r = await fetch(`/approve?item=review-${n}`, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Mission-Control': 'approve'}, body: JSON.stringify({note: box.querySelector('textarea').value})});
    const text = await r.text();
    if (r.ok) { box.innerHTML = '<span class="pill p-ok">✓ You approved this PR</span>'; const card = box.closest('details.rev'); setTimeout(() => { card.open = false; card.classList.add('done'); }, 1200); } else { st.textContent = text; btn.disabled = false; }
  }
  document.addEventListener('click', e => {
    const a = e.target.closest('.views a'); if (!a) return;
    e.preventDefault(); localStorage.setItem('view', a.dataset.view); if (window.lastData) keepTyping(() => renderView(window.lastData));
  });

  const NEED_LABEL = {phase: '', deploy: 'deploy approval', deploy_failed: 'deploy failed', ask: 'Decision', legacy: 'old list', watchdog: 'watchdog'};
  function needLink(link){
    if (!allowedUrl(link)) return '';
    // Requests can store a path relative to the Mission Control home or an absolute path.
    const file = link.match(/^(?:\.\/|\/(?!\/)(?:.*\/)?)?projects\/([^/]+)\/(board\.md|plans\/[^/]+\.md)$/);
    if (file) {
      const [, project, path] = file;
      if (path === 'board.md') return `<a class="lnk" href="#${encodeURIComponent(project)}">View project</a>`;
      return `<a class="lnk" href="/plan?f=${encodeURIComponent(project + '/' + path)}" target="_blank">View plan ↗</a>`;
    }
    const label = link.startsWith('/') ? link.split('/').pop() + ' ↗' : urlLabel(link);
    return `<a class="lnk" href="${esc(link)}" title="${esc(link)}" target="_blank">${esc(label)}</a>`;
  }
  function readableTitle(text){
    return String(text || '').replace(/^(?:feat|fix|perf|style|test|refactor|docs|build|chore|ci|revert)(?:\([^)]*\))?!?:\s*/i, '')
      .replace(/^\[[A-Z]+-\d+\]\s*|\s*\[[A-Z]+-\d+\]$/g, '').replace(/^./, c => c.toUpperCase());
  }
  function boardKeys(p, it){
    const keyRe = new RegExp(((REPOS[p.repo] || {}).tracker || {}).key_pattern || '[A-Z][A-Z0-9]*-\\d+', 'g');
    return [...new Set(String(it.Issues || '').match(keyRe) || [])];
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
    const keys = String(item.Issues || '').match(/[A-Z]+-\d+/g) || [];
    const issue = project.issues?.find(i => keys.includes(i.identifier || i.key));
    const number = String(item.PR || '').match(/#(\d+)/)?.[1];
    const pr = project.prs.find(p => String(p.number) === number);
    return readableTitle(issue?.title || item._review?.title || pr?.title || item.Item.replace(/[-_]+/g, ' '));
  }
  function needHtml(d, e){
    const p = d.projects.find(x => x.id === e.project), it = p && p.items.find(x => x.Item === e.item);
    const state = e.phase ? e.phase.replace(/_/g, ' ').toLowerCase() : NEED_LABEL[e.kind];
    const head = `${e.project_name ? `<span class="pill p-mute">${esc(e.project_name)}</span> ` : ''}${e.item ? `<b>${esc(it ? taskTitle(p, it) : readableTitle(e.item.replace(/[-_]+/g, " ")))}</b> ` : ''}`
      + (state ? `<span class="pill ${e.kind === 'deploy_failed' ? 'p-bad' : 'p-warn'}">${esc(state)}</span> ` : '')
      + (it ? prLinks(it.PR, p.repo) : '') + orcaLink(e.path);
    const line = (text, link) => `<div class="nw">${linkify(esc(text))} ${needLink(link)}</div>`;
    const lines = line(e.text, e.link) + e.extra.map(x => line(x.text, x.link)).join('');
    const test = e.test && p && it ? humanTestLinks(p, it) : '';
    return `${head}<div class="talkrow">${talkLinks(d, p || null, it || null, e.text)}</div>${lines}${test}${resolveBox(d, e)}`;
  }
  const statIcons = [
    'M3 13l3-9h12l3 9v6H3z M3 13h5l2 3h4l2-3h5',
    'M3 12h4l3-8 4 16 3-8h4',
    'M4 5h16v14H4z M4 10h16 M4 15h16 M9 5v14',
    'M6 8a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M6 8v8 M6 21a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M18 21a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M18 16V9q0-3-3-3h-4m3-3-3 3 3 3'
  ];
  const projectNav = document.getElementById('tabs');
  const tabList = projectNav.querySelector('.tablist');
  const picker = projectNav.querySelector('select');
  function fitTabs(){ tabList.parentElement.classList.toggle('compact', tabList.childElementCount > 1 && tabList.scrollWidth > tabList.clientWidth); }
  new ResizeObserver(fitTabs).observe(tabList);
  picker.onchange = () => { location.hash = picker.value; };

  let lastTabs;
  function renderProjectTabs(projects, needs, current){
    const active = projects.find(p => p.id === current);
    projectNav.hidden = !active;
    if (!active) return;
    const tracker = active.tracker_url;
    const id = active.id === active.name ? '' : esc(active.id);
    const ref = tracker ? `<a href="${linkTarget(tracker)}" target="_blank" title="Open in tracker">${id || 'Tracker'} ↗</a>` : id;
    const html = projects.length === 1 ? `<h2>${esc(active.name)}</h2>` : projects.map(p => {
      const attention = new Set(needs.filter(e => e.project === p.id).map(e => e.item || e.id)).size;
      const count = p.workers.filter(w => !w.idle).length;
      const agents = count ? count + (count === 1 ? ' agent' : ' agents') : '';
      const label = esc([p.name, agents, attention ? attention + ' pending' : ''].filter(Boolean).join(' · '));
      const selected = p.id === current;
      return `<a class="tab ${selected ? 'on' : ''}" href="#${encodeURIComponent(p.id)}" aria-label="${label}" title="${label}" ${selected ? 'aria-current="page"' : ''}>
        ${esc(p.name)}${attention ? `<span class="tc warn">${attention}</span>` : ''}</a>`;
    }).join('');
    if (html === lastTabs?.html && ref === lastTabs?.ref) return;
    lastTabs = {html, ref};
    projectNav.querySelector('.project-ref').innerHTML = ref;
    tabList.innerHTML = html;
    picker.replaceChildren(...Array.from(tabList.querySelectorAll('a'), a => {
      const option = document.createElement('option');
      option.textContent = a.title;
      option.value = a.getAttribute('href');
      option.selected = a.classList.contains('on');
      return option;
    }));
    fitTabs();
  }

  // A view can hide projects, but requests still need their original item and agent.
  function render(d, portfolio){
    const needs = d.needs || [];
    const cap = document.getElementById('cap');
    cap.style.display = d.usage && d.usage.cap ? 'block' : 'none';
    if (d.usage && d.usage.cap) cap.textContent = `Usage cap: 5-hour window at ${d.usage.five_hour}% (cap at ${d.usage.cap_at}%). No new work starts until it drops below 80%.`;
    let agents = 0, prs = 0, items = 0;
    for (const p of d.projects) {
      agents += p.workers.filter(w => !w.idle).length; prs += p.prs.filter(x => x.state === 'OPEN').length; items += p.active_count ?? p.items.length;
    }
    document.getElementById('stats').innerHTML = [
      [needs.length, 'Needs you', needs.length ? 'alert' : ''], [agents, 'Agents running', ''],
      [items, 'Items', ''], [prs, 'Open PRs', '']
    ].map(([n, l, c], i) => `<div class="stat ${c}"><div class="n">${n}</div><div class="l"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${statIcons[i]}"/></svg>${l}</div></div>`).join('');
    renderServices(d);
    document.getElementById('needs').innerHTML = needs.length
      ? needs.map(e => `<div class="need"><div class="nb">${needHtml(portfolio, e)}</div></div>`).join('')
      : d.elsewhere ? `<div class="allclear">✓ Nothing about releases needs you. ${d.elsewhere} other item${d.elsewhere === 1 ? '' : 's'} in Projects.</div>`
      : '<div class="allclear">✓ Nothing needs you right now.</div>';

    // Reviews use their own cards. Avoid a second hidden gallery and duplicate attachment requests.
    if (d.projects.length === 1 && d.projects[0].id === 'REVIEWS') {
      document.getElementById('projects').replaceChildren();
      return;
    }
    const ids = d.projects.map(p => p.id);
    let current = decodeURIComponent(location.hash.slice(1)) || localStorage.getItem('project') || ids[0];
    if (!ids.includes(current)) current = ids[0];
    renderProjectTabs(d.projects, needs, current);
    if (!ids.length) {
      document.getElementById('projects').innerHTML = '<div class="empty card">No active work. Released items are in History.</div>';
      return;
    }
    document.getElementById('projects').innerHTML = d.projects.filter(p => p.id === current).map(p => {
      const used = new Set();
      const prByNum = Object.fromEntries(p.prs.map(pr => [String(pr.number), pr]));
      const cards = p.items.filter(it => !it._in_history && !/^\s*DONE\b/.test(String(it.Phase || ''))).map(it => {
        const ph = phaseOf(it.Phase);
        const agents = p.workers.filter(w => (w.title || '').toLowerCase().startsWith(String(it.Item).toLowerCase() + ':')
                                          || (w.title || '').toLowerCase().startsWith(String(it.Item).toLowerCase() + ' '));
        agents.forEach(w => used.add(w.id));
        const prs = [...String(it.PR || '').matchAll(/#(\d+)\b/g)].map(m => m[1]);
        const prHtml = prs.map(n => {
          const pr = prByNum[n];
          const rel = pr?.release;
          const relPill = rel ? `<a class="relbtn ${rel.state === 'failed' ? 'bad' : rel.state === 'approval' ? 'ask' : ''}" href="${linkTarget(rel.url)}" target="_blank">${rel.state === 'releasing' ? SPIN : '<span class="dot"></span>'}${rel.state === 'failed' ? 'Release failed — open the deploy run' : rel.state === 'approval' ? 'Prod deploy waits for your approval — approve it' : 'Releasing — watch the deploy'} ↗</a>` : '';
          return `<div class="pr"><a class="pill p-info" href="${prUrl(n, p.repo)}" target="_blank">PR #${n} ↗</a>${pr ? prPills(pr) : ''}</div>${pr && pr.title ? `<a class="prtitle" href="${prUrl(n, p.repo)}" target="_blank">${esc(pr.title)}</a>` : ''}${relPill}`;
        }).join('') || '<div class="empty">No PR yet.</div>';
        const issues = boardKeys(p, it);
        const issueHtml = issues.map(k => issueLink(k, undefined, p.repo)).join(' ');
        const agentHtml = agents.map(w => `<div class="agent"><span class="ad ${w.live === 'live' ? 'live' : 'other'}"></span>
          <div style="flex:1"><div class="t">${esc(w.title.split(':').slice(1).join(':').trim() || w.title)}</div><div class="w">${w.idle ? 'idle (kept)' : esc(w.live)}</div></div>${agentLink(w)}</div>`).join('')
          || '<div class="empty">No agent running.</div>';
        const ws = String(it.Worktree || it['Orca workspace (branch)'] || '').split('/').pop();
        const st = ph.index >= 0 ? stageIndex(PHASES[ph.index]) : -1;
        const finished = st === STAGES.length - 1 || /DONE|MERGED|RELEASED|VERIFIED/.test(String(it.Phase || ''));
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
          ${/OWNER_TRY|HUMAN_TEST/.test(String(it.Phase || '')) ? humanTestLinks(p, it) : ''}
          ${show.wait ? `<div class="wait">${linkify(esc(it['Waiting for'] || ''))}</div>` : ''}
          ${show.wait && it._latest ? `<div class="latest"><time>${esc(it._latest.at.startsWith(new Date().toLocaleDateString('sv')) ? it._latest.at.slice(11) : it._latest.at.slice(5, 10).replace('-', '.') + ' ' + it._latest.at.slice(11))}</time> ${linkify(esc(it._latest.text.slice(0, 280)))}</div>` : ''}
          ${show.wait ? sessionActivity(it) : ''}
          ${(it.ship_blockers || []).length ? `<div class="blockers" title="${esc((it.label_blockers || []).length ? 'Not labelled: ' + it.label_blockers.join('; ') : '')}"><b>Not queued yet:</b> ${it.ship_blockers.map(esc).join(' · ')}</div>` : ''}
          ${show.pr ? `<div class="sub"><h4>Pull request</h4>${prHtml}</div>` : ''}
          ${show.agents ? `<div class="sub"><h4>Agents</h4>${agentHtml}</div>` : ''}
          ${show.shots ? `<details class="sub shotbox" data-sk="${esc(p.id + '/' + it.Item)}" ${SHOTS_CLOSED.has(p.id + '/' + it.Item) ? '' : 'open'}><summary><h4>Screenshots · ${it._shots.length}${it._shot_run ? ` · ${esc(it._shot_run.replace('run-', 'run '))}` : ''}${it._shot_pending ? ' · a new run is being taken' : ''}</h4></summary><div class="shots">${it._shots.map(f => { const u = '/shot?f=' + encodeURIComponent(p.id + '/screenshots/' + it.Item + '/' + f); const cap = f.replace(/\.\w+$/, '').replace(/^\d+[-_]/, '').replace(/[-_]/g, ' '); return `<a href="${u}" data-cap="${esc(cap)}"><img loading="lazy" ${shotAttribute}="${u}" alt="${esc(cap)}"><span>${esc(cap)}</span></a>`; }).join('')}</div></details>` : ''}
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
        return `<li>${m && m[2] ? `<time>${m[2]}</time>` : ''}${linkify(esc(m ? m[3] : l))}</li>`;
      }).join('');
      return `<div class="project">
        <div class="boxes">${cards}</div>
        ${othersHtml}
        <div class="grid" style="margin-top:16px">
          <div><h2>Recent activity</h2><ul class="log">${logHtml}</ul></div>
          <div><h2>${linked ? 'Issues on this board' : 'All tracker issues'}</h2><div class="card issues">${trackerIssues(p, linked)}</div></div>
        </div></div>`;
    }).join('');
  }

  window.addEventListener('hashchange', () => {
    localStorage.setItem('project', decodeURIComponent(location.hash.slice(1)));
    if (window.lastData) keepTyping(() => renderView(window.lastData));
  });
  // A refresh rebuilds the page: keep what the owner is typing (text, focus, cursor) in every note box.
  function fieldKey(f){
    const box = f.closest('[data-ids]');
    return box ? 'resolve:' + box.dataset.ids : f.dataset.n ? 'note:' + f.dataset.n : null;
  }
  const drafts = new Map();
  function recipientKey(f){
    const box = f.closest('.resolve');
    return box && JSON.stringify([box.dataset.project, box.dataset.agent, box.dataset.line, box.dataset.revision]);
  }
  function keepTyping(render){
    let focus = null;
    document.querySelectorAll('input[type=text], textarea').forEach(f => {
      const k = fieldKey(f); if (!k) return;
      if (f.value) {
        if (!f.closest('[data-changed]')) drafts.set(k, {value:f.value, recipient:recipientKey(f)});
      } else drafts.delete(k);
      if (f === document.activeElement) focus = {k, start: f.selectionStart, end: f.selectionEnd};
    });
    render();
    document.querySelectorAll('input[type=text], textarea').forEach(f => {
      const k = fieldKey(f); if (!k) return;
      const draft = drafts.get(k), box = f.closest('.resolve');
      if (draft && !f.value) f.value = draft.value;
      if (box && draft && draft.recipient !== recipientKey(f)) box.dataset.changed = 'true';
      if (box) replyState(box);
      if (focus && focus.k === k) { f.focus(); f.setSelectionRange(focus.start, focus.end); }
    });
  }
  // Links that only make Orca open something (agent terminal, workspace, simulator, test tab) run in the
  // background: no new tab is left behind.
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href^="/agent?"], a[href^="/open?"], a[href^="/sim?"], a[href^="/testtab?"]');
    if (!a || e.metaKey || e.ctrlKey) return;
    e.preventDefault();
    if (a.querySelector('.spin')) return;
    a.insertAdjacentHTML('afterbegin', '<span class="spin" aria-hidden="true"></span>');
    fetch(a.getAttribute('href'), {cache: 'no-store'}).then(r => r.ok ? null : r.text().then(t => alert(t || 'Orca could not open it')))
      .catch(err => alert('Could not refresh Mission Control: ' + err))
      .finally(() => a.querySelector('.spin')?.remove());
  });
  async function refresh(){
    try {
      const r = await fetch('/api', {cache: 'no-store'});
      if (r.status === 503) {
        document.getElementById('updated').textContent = 'Loading projects and pull requests…';
        document.getElementById('dot').classList.add('stale');
        return;
      }
      if (!r.ok) throw Error('HTTP ' + r.status);
      const d = await r.json();
      if (window.pageVersion && d.version && d.version !== window.pageVersion && location.reload) { location.reload(); return; }
      window.pageVersion = window.pageVersion || d.version;
      if (d.phase_table) { PHASES = d.phase_table.order; ALIAS = d.phase_table.aliases; SIDES = d.phase_table.side; SIDE_ALIAS = d.phase_table.side_aliases || {};
        DRIVERS = Object.fromEntries(d.phase_table.steps.map(st => [st.name, st.driver])); }
      for (const key of answered) {
        if (!(d.needs || []).some(e => JSON.stringify(e.ids) === key)) answered.delete(key);
      }
      window.lastData = d;
      keepTyping(() => renderView(d));
      document.getElementById('err').style.display = 'none';
      const now = Date.now() / 1000;
      const stale = !(d.at > 0) || now - d.at > 90;
      const late = !d.dry && d.watchdogAt && now - d.watchdogAt > 600;
      const missing = !d.dry && d.watchdogAt === null;
      const errors = Object.keys(d.errors || {}).filter(key => key !== 'usage');
      const status = d.syncing ? 'Refreshing…' : stale ? 'Stale' : late ? 'Watchdog overdue' : missing ? 'Watchdog unverified' :
          errors.length ? 'Partial' : 'Live';
      document.getElementById('dot').classList.toggle('stale', status !== 'Live');
      const updated = document.getElementById('updated');
      updated.textContent = status + (d.at ? ' · ' + new Date(d.at * 1000).toLocaleTimeString() : '');
      updated.title = [d.syncing && 'Showing the last saved board. Actions resume after refresh.',
        stale && 'No fresh dashboard data in 90 seconds.',
        late && 'Last watchdog check ' + new Date(d.watchdogAt * 1000).toLocaleTimeString(),
        missing && 'No watchdog check recorded for this home.',
        errors.length && 'Unavailable sources: ' + errors.join(', ')].filter(Boolean).join(' ');
    } catch (e) {
      const el = document.getElementById('err'); el.textContent = 'Could not refresh Mission Control: ' + e; el.style.display = 'block';
      document.getElementById('dot').classList.add('stale'); document.getElementById('updated').textContent = 'Offline';
    }
  }
  refresh(); interval(refresh, 15000);
  return {refresh, redraw: () => keepTyping(() => renderView(window.lastData)), renderMarkdown}
}
