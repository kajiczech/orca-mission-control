import { createClicks } from './clicks.js'
import { createLinks } from './links.js'
import { esc, renderMarkdown } from './markdown.js'
import { createPipeline } from './pipeline.js'
import { createProjects } from './projects.js'
import { createReleases } from './releases.js'
import { createReplies } from './replies.js'
import { reviewCheck } from './review-check.js'
import { createReviews } from './reviews.js'
import { createShots } from './shots.js'
import { linkTarget, readableTitle, SPIN, words } from './text.js'

export function start({fetch, confirm, alert, localStorage, location, interval, shotAttribute}) {
  let lastData, pageVersion;
  const redraw = () => { if (lastData) keepTyping(() => renderView(lastData)); };
  const snapshot = () => lastData;
  const clicks = createClicks({fetch, redraw}), {post, perform, results} = clicks;
  const links = createLinks(), {setRepos, issueLink, linkify, prNum, prLinks, orcaLink, needLink, humanTestLinks, talkLinks} = links;
  const steps = createPipeline(), {setTable} = steps;
  const shots = createShots({localStorage, shotAttribute}), {shotToggle, openShot} = shots;
  const {needKey, answered, resolveBox, answerNeed, keepTyping} = createReplies({post, redraw, snapshot});
  const {renderReleases, releaseLatest, releaseUpTo, rollBack} = createReleases({confirm, snapshot, links, clicks});
  const {renderReviews, fitReviewShots, approvePr} = createReviews({confirm, snapshot, links, clicks, shots});
  const {projectHtml, taskTitle} = createProjects({links, pipeline: steps, shots});

  // Shared event handlers work in the browser and in an isolated Orca frame.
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
    if (b.matches('.approve button')) approvePr(b.closest('.approve'));
    const app = b.closest('.rel[data-app]')?.dataset.app;
    if (!app) return;
    if (b.hasAttribute('data-latest')) releaseLatest(app);
    if (b.hasAttribute('data-upto')) releaseUpTo(app, Number(b.dataset.upto));
    if (b.hasAttribute('data-rollback')) rollBack(app, Number(b.dataset.rollback));
  });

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
      ${stale ? `<button class="relbtn" data-cleanup ${results.get('freeports')?.busy ? 'disabled' : ''}><span class="dot"></span>Free ${stale} stale port${stale === 1 ? '' : 's'}</button>` : '<span class="pill p-ok">no stale dev servers</span>'}</div>
      <table>${rows || '<tr><td colspan=6 class="muted">No local dev server is running.</td></tr>'}${drows}</table></div>`;
  }

  function currentView(d){
    const v = localStorage.getItem('view');
    const shown = ['history', ...(d.areas && d.areas.team_reviews === 'on' ? ['reviews'] : []), ...(d.areas && d.areas.releases === 'on' ? ['releases'] : [])];
    return shown.includes(v) ? v : 'projects';
  }
  function renderMode(d){
    setRepos(d.repos);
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
  function renderView(d){
    renderMode(d);
    const startup = document.getElementById('startup');
    startup.hidden = !d.local_only;
    if (d.local_only) {
      startup.innerHTML = '<h2>Local projects</h2><p class="muted">Checking agents, pull requests and releases…</p>' +
        d.projects.map(p => `<div class="card"><h3>${esc(p.name)}</h3>${p.items.map(i =>
          `<div>${esc(i.Item)} <span class="pill p-mute">${esc(i.Phase)}</span></div>`).join('')}</div>`).join('');
      return;
    }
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
    const needs = (d.needs || []).filter(e => !answered.has(needKey(e)));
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
    if (d.writes?.approval === 'off') {
      document.querySelectorAll('.approve button').forEach(button => {
        button.disabled = true;
        button.textContent = 'PR approvals disabled';
        button.title = 'The approval switch is off in [writes].';
      });
    }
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
  async function freePorts(){
    if (!(await confirm('Stop the stale development servers listed here?', 'Free ports'))) return;
    const result = await perform('freeports', 'Stopping…', '/freeports');
    if (result) await alert(result.text);
  }
  const renderReviewCheck = reviewCheck(fetch);

  document.addEventListener('click', e => {
    const a = e.target.closest('.views a'); if (!a) return;
    e.preventDefault(); localStorage.setItem('view', a.dataset.view); redraw();
  });

  const NEED_LABEL = {phase: '', deploy: 'deploy approval', deploy_failed: 'deploy failed', ask: 'Decision', watchdog: 'watchdog'};
  function needHtml(d, e){
    const p = d.projects.find(x => x.id === e.project), it = p && p.items.find(x => x.Item === e.item);
    const state = e.phase ? words(e.phase) : NEED_LABEL[e.kind];
    const head = `${e.project_name ? `<span class="pill p-mute">${esc(e.project_name)}</span> ` : ''}${e.item ? `<b>${esc(it ? taskTitle(p, it) : readableTitle(e.item.replace(/[-_]+/g, " ")))}</b> ` : ''}`
      + (state ? `<span class="pill ${e.kind === 'deploy_failed' ? 'p-bad' : 'p-warn'}">${esc(state)}</span> ` : '')
      + (it ? prLinks(it.PR, p.repo) : '') + orcaLink(e.path);
    const line = (text, link) => `<div class="nw">${linkify(text)} ${needLink(link)}</div>`;
    const lines = line(e.text, e.link) + e.extra.map(x => line(x.text, x.link)).join('');
    const test = e.test && p && it ? humanTestLinks(p, it) : '';
    return `${head}<div class="talkrow">${talkLinks(d, p, it)}</div>${lines}${test}${resolveBox(d, e)}`;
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
    if (d.usage && d.usage.cap) cap.textContent = `Usage cap: 5-hour window at ${d.usage.five_hour}% (cap at ${d.usage.cap_at}%). No new work starts until it drops.`;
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
    document.getElementById('projects').innerHTML = projectHtml(d.projects.find(p => p.id === current));
  }

  window.addEventListener('hashchange', () => {
    localStorage.setItem('project', decodeURIComponent(location.hash.slice(1)));
    redraw();
  });
  // Links that only make Orca open something (agent terminal, workspace, simulator, test tab) run in the
  // background: no new tab is left behind.
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href^="/agent?"], a[href^="/open?"], a[href^="/sim?"], a[href^="/testtab?"]');
    if (!a) return;
    e.preventDefault();
    if (a.querySelector('.spin')) return;
    a.insertAdjacentHTML('afterbegin', '<span class="spin" aria-hidden="true"></span>');
    const path = a.getAttribute('href');
    post(path).then(r => r.ok ? null : r.text().then(t => alert(t || 'Orca could not open it')))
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
      if (pageVersion && d.version && d.version !== pageVersion && location.reload) { location.reload(); return; }
      pageVersion ||= d.version;
      if (d.phase_table) setTable(d.phase_table);
      for (const key of answered) {
        if (!(d.needs || []).some(e => needKey(e) === key)) answered.delete(key);
      }
      lastData = d;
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
      const stamp = new Date(d.at * 1000);
      const when = d.syncing ? 'Saved ' + stamp.toLocaleString() : stamp.toLocaleTimeString();
      updated.textContent = status + (d.at && !d.local_only ? ' · ' + when : '');
      updated.title = [d.syncing && 'Showing a read-only preview. Actions resume after refresh.',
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
  return {refresh, redraw, renderMarkdown}
}
