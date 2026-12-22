import { createClicks, onClick } from './clicks.js'
import { createLinks } from './links.js'
import { esc, renderMarkdown } from './markdown.js'
import { createPipeline } from './pipeline.js'
import { createProjects } from './projects.js'
import { createReleases } from './releases.js'
import { createReplies } from './replies.js'
import { reviewCheck } from './review-check.js'
import { createReviews, isReady } from './reviews.js'
import { createServices } from './services.js'
import { createShots } from './shots.js'
import { createTabs } from './tabs.js'
import { itemTitle, link, pill, plural, SPIN, words } from './text.js'

const byId = id => document.getElementById(id);
const show = (id, visible) => { byId(id).style.display = visible ? '' : 'none'; };

const STAT_ICONS = {
  needs: 'M3 13l3-9h12l3 9v6H3z M3 13h5l2 3h4l2-3h5',
  agents: 'M3 12h4l3-8 4 16 3-8h4',
  items: 'M4 5h16v14H4z M4 10h16 M4 15h16 M9 5v14',
  prs: 'M6 8a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M6 8v8 M6 21a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 '
    + 'M18 21a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M18 16V9q0-3-3-3h-4m3-3-3 3 3 3',
};
const NEED_LABEL = {deploy: 'deploy approval', deploy_failed: 'deploy failed', ask: 'Decision', watchdog: 'watchdog'};
const isReviewNeed = need => need.project === 'REVIEWS'
  || (!need.project && /\breview-\d+|\bREVIEWS\b|Review ready/i.test(need.text));
const isReleaseNeed = need => /^deploy/.test(need.kind) || /\brelease/i.test(need.text || '');

// The page and the Orca panel both start here. They differ in how they fetch, confirm and store.
export function start({fetch, confirm, alert, localStorage, location, interval, shotAttribute}) {
  let lastData, pageVersion;
  const snapshot = () => lastData;
  const redraw = () => { if (lastData) keepTyping(() => renderBoard(lastData)); };

  const clicks = createClicks({fetch, redraw});
  const links = createLinks();
  const steps = createPipeline();
  const shots = createShots({localStorage, shotAttribute});
  const {isOpen, forgetAnswered, resolveBox, keepTyping} = createReplies({post: clicks.post, redraw, snapshot});
  const {projectHtml, taskTitle} = createProjects({links, steps, shots});
  const {renderReviews} = createReviews({confirm, snapshot, links, clicks, shots});
  const {renderReleases} = createReleases({confirm, snapshot, links, clicks});
  const {renderServices} = createServices({confirm, alert, clicks});
  const {renderTabs} = createTabs({location});
  const renderReviewCheck = reviewCheck(fetch);

  // --- navigation ---

  function currentView({areas}){
    const views = ['history', areas?.team_reviews === 'on' && 'reviews', areas?.releases === 'on' && 'releases'];
    const saved = localStorage.getItem('view');
    return views.includes(saved) ? saved : 'projects';
  }
  onClick('.views a', (a, e) => {
    e.preventDefault();
    localStorage.setItem('view', a.dataset.view);
    redraw();
  });
  function currentProject(projects){
    const wanted = decodeURIComponent(location.hash.slice(1)) || localStorage.getItem('project');
    return projects.find(project => project.id === wanted) || projects[0];
  }
  window.addEventListener('hashchange', () => {
    localStorage.setItem('project', decodeURIComponent(location.hash.slice(1)));
    redraw();
  });
  // Links that make Orca open something run in the background, so that no empty browser tab is left behind.
  onClick('a[href^="/agent?"], a[href^="/open?"], a[href^="/sim?"], a[href^="/testtab?"]', async (a, e) => {
    e.preventDefault();
    if (a.querySelector('.spin')) return;
    a.insertAdjacentHTML('afterbegin', SPIN);
    try {
      const response = await clicks.post(a.getAttribute('href'));
      if (!response.ok) await alert(await response.text() || 'Orca could not open it');
    } catch (error) {
      await alert('Mission Control did not answer: ' + error);
    } finally {
      a.querySelector('.spin')?.remove();
    }
  });

  // --- the board ---

  function renderBoard(data){
    links.setRepos(data.repos);
    renderMode(data);
    byId('startup').hidden = !data.local_only;
    if (data.local_only) return renderStartup(data.projects);

    const view = currentView(data), reviews = data.projects.find(project => project.id === 'REVIEWS');
    renderNavigation(view, reviews);
    const open = (data.needs || []).filter(isOpen);
    const projects = view === 'reviews' ? [reviews].filter(Boolean)
      : view === 'projects' ? data.projects.filter(p => p.id !== 'REVIEWS' && p.show_tab !== false) : [];
    const needs = {
      projects: open.filter(need => !isReviewNeed(need)),
      reviews: open.filter(isReviewNeed),
      releases: open.filter(isReleaseNeed),
      history: [],
    }[view];
    renderCap(data.usage);
    renderStats(projects, needs);
    // A view can hide projects, but its requests still need their original item and agent.
    byId('needs').innerHTML = needs.map(need => needCard(data, need)).join('')
      || `<div class="allclear">✓ ${view === 'releases' && open.length
        ? `Nothing about releases needs you. ${plural(open.length, 'other item')} in Projects.`
        : 'Nothing needs you right now.'}</div>`;
    renderServices(data);
    renderActions(data.actions || []);
    if (view === 'projects') renderProject(projects, needs);
    // Hidden screenshots would still load.
    else byId('projects').replaceChildren();
    if (view === 'reviews') {
      renderReviewCheck(data);
      renderReviews(reviews);
    }
    if (view === 'releases') renderReleases();
    if (view === 'history') renderHistory(data.history || []);
    disableControls(data);
  }
  function renderNavigation(view, reviews){
    for (const a of document.querySelectorAll('.views a')) {
      const current = a.dataset.view === view;
      a.classList.toggle('on', current);
      if (current) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    }
    byId('revcount').textContent = reviews?.items.filter(item => isReady(item.Phase)).length || '';
    for (const id of ['reviews', 'releases', 'history']) show(id, view === id);
    for (const id of ['tabs', 'projects', 'actions-sec']) show(id, view === 'projects');
    show('stats', ['projects', 'reviews'].includes(view));
  }
  function renderMode({areas, writes = {}, dry, read_only: readOnly}){
    show('nav-reviews', areas?.team_reviews === 'on');
    show('nav-releases', areas?.releases === 'on');
    byId('dry').style.display = dry ? 'block' : 'none';
    const mode = byId('mode'), kinds = Object.entries(writes);
    const allowed = kinds.filter(([, value]) => value === 'on').map(([kind]) => kind);
    mode.style.display = '';
    mode.textContent = dry ? 'Preview' : readOnly ? 'READ-ONLY' : 'Autonomous · ' + allowed.join(', ');
    mode.className = 'pill ' + (dry || readOnly ? 'p-warn' : 'p-info');
    mode.title = 'Write kinds in config.toml [writes]: ' + kinds.map(pair => pair.join(' ')).join(', ');
  }
  // The first paint, from local files only.
  function renderStartup(projects){
    const cards = projects.map(({name, items}) => `<div class="card"><h3>${esc(name)}</h3>
      ${items.map(item => `<div>${esc(item.Item)} ${pill('p-mute', item.Phase)}</div>`).join('')}</div>`);
    byId('startup').innerHTML = '<h2>Local projects</h2>'
      + '<p class="muted">Checking agents, pull requests and releases…</p>' + cards.join('');
  }
  function renderCap(usage){
    byId('cap').style.display = usage?.cap ? 'block' : 'none';
    if (usage?.cap) byId('cap').textContent = `Usage cap: 5-hour window at ${usage.five_hour}% `
      + `(cap at ${usage.cap_at}%). No new work starts until it drops.`;
  }
  function renderStats(projects, needs){
    const total = count => projects.reduce((sum, project) => sum + count(project), 0);
    const stat = (icon, label, count, kind = '') => `<div class="stat ${kind}"><div class="n">${count}</div>
      <div class="l"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="${STAT_ICONS[icon]}"/></svg>${label}</div></div>`;
    byId('stats').innerHTML = stat('needs', 'Needs you', needs.length, needs.length ? 'alert' : '')
      + stat('agents', 'Agents running', total(p => p.workers.filter(w => !w.idle).length))
      + stat('items', 'Items', total(p => p.active_count ?? p.items.length))
      + stat('prs', 'Open PRs', total(p => p.prs.filter(pr => pr.state === 'OPEN').length));
  }
  function needCard(data, need){
    const project = data.projects.find(p => p.id === need.project);
    const item = project?.items.find(i => i.Item === need.item);
    const state = need.phase ? words(need.phase) : NEED_LABEL[need.kind];
    const title = need.item && (item ? taskTitle(project, item) : itemTitle(need.item));
    const prs = item ? links.prNumbers(item.PR).map(number => links.prPill(number, project.repo)).join('') : '';
    const lines = [need, ...need.extra].map(({text, link: url}) =>
      `<div class="nw">${links.linkify(text)} ${links.needLink(url)}</div>`);
    return `<div class="need"><div class="nb">
      ${need.project_name ? pill('p-mute', need.project_name) : ''} ${title ? `<b>${esc(title)}</b>` : ''}
      ${state ? pill(need.kind === 'deploy_failed' ? 'p-bad' : 'p-warn', state) : ''}
      ${prs}${links.orcaLink(need.path)}
      <div class="talkrow">${links.talkLinks(data, project, item)}</div>
      ${lines.join('')}
      ${need.test && item ? links.humanTestLinks(project, item) : ''}
      ${resolveBox(need)}</div></div>`;
  }
  function renderProject(projects, needs){
    const current = currentProject(projects);
    renderTabs(projects, needs, current?.id);
    byId('projects').innerHTML = current ? projectHtml(current)
      : '<div class="empty card">No active work. Released items are in History.</div>';
  }
  function renderActions(actions){
    const rows = actions.map(({at, kind, argv = [], item, exit_code: code, undo}) => `<tr>
      <td class="muted mono">${esc(String(at || '').replace('T', ' ').slice(0, 16))}</td>
      <td>${pill('p-mute', kind)}</td><td class="mono">${esc(argv.join(' ').slice(0, 120))}</td><td>${esc(item)}</td>
      <td class="muted">${code ? pill('p-bad', 'exit ' + code) : ''} ${esc(undo)}</td></tr>`);
    byId('actions').innerHTML = rows.length ? `<div class="card"><table>${rows.join('')}</table></div>`
      : '<div class="card muted">No outside write yet.</div>';
  }
  function historyRow({item, prs, issues, pending, done}, repo){
    const state = pending ? pill('p-warn', 'Released · verification pending') : done ? '· finished ' + esc(done) : '';
    return `<div class="relpr"><div>
      <div class="t">${esc(itemTitle(item))} ${prs.map(number => links.prNum(number, repo)).join(' ')}</div>
      <div class="m">${issues.map(key => links.issueLink(key, repo, '')).join(', ')} ${state}</div></div></div>`;
  }
  function renderHistory(projects){
    byId('histlist').innerHTML = projects.map(({name, active, tracker_url: tracker, items, repo}) =>
      `<div class="card rel"><div class="relhead"><h3>${esc(name)}</h3>
        ${active ? pill('p-info', 'active') : pill('p-mute', 'closed')}
        ${tracker ? link(tracker, 'Tracker ↗', 'pill p-mute') : ''}</div>
      ${items.map(row => historyRow(row, repo)).join('')}</div>`).join('')
      || '<div class="card muted">Nothing finished yet.</div>';
  }
  function disableControls({writes, dry, syncing}){
    if (writes?.approval === 'off') for (const button of document.querySelectorAll('.approve button')) {
      button.disabled = true;
      button.textContent = 'PR approvals disabled';
      button.title = 'The approval switch is off in [writes].';
    }
    const controls = '.approve textarea, .approve button, [data-cleanup], [data-latest], [data-upto], [data-rollback]';
    if (dry || syncing) for (const control of document.querySelectorAll(controls)) control.disabled = true;
  }

  // --- refresh ---

  function renderStatus({at, dry, syncing, watchdogAt, errors, local_only: localOnly}){
    const now = Date.now() / 1000, stamp = new Date(at * 1000);
    const stale = !(at > 0) || now - at > 90;
    const late = !dry && watchdogAt && now - watchdogAt > 600;
    const missing = !dry && watchdogAt === null;
    const failed = Object.keys(errors || {}).filter(source => source !== 'usage');
    const status = syncing ? 'Refreshing…' : stale ? 'Stale' : late ? 'Watchdog overdue'
      : missing ? 'Watchdog unverified' : failed.length ? 'Partial' : 'Live';
    const when = syncing ? 'Saved ' + stamp.toLocaleString() : stamp.toLocaleTimeString();
    byId('dot').classList.toggle('stale', status !== 'Live');
    byId('updated').textContent = status + (at && !localOnly ? ' · ' + when : '');
    byId('updated').title = [
      syncing && 'Showing a read-only preview. Actions resume after refresh.',
      stale && 'No fresh dashboard data in 90 seconds.',
      late && 'Last watchdog check ' + new Date(watchdogAt * 1000).toLocaleTimeString(),
      missing && 'No watchdog check recorded for this home.',
      failed.length && 'Unavailable sources: ' + failed.join(', '),
    ].filter(Boolean).join(' ');
    byId('err').style.display = 'none';
  }
  function renderOffline(error){
    byId('dot').classList.add('stale');
    byId('updated').textContent = 'Offline';
    byId('err').textContent = 'Could not refresh Mission Control: ' + error;
    byId('err').style.display = 'block';
  }
  async function refresh(){
    try {
      const response = await fetch('/api', {cache: 'no-store'});
      if (response.status === 503) {
        byId('updated').textContent = 'Loading projects and pull requests…';
        byId('dot').classList.add('stale');
        return;
      }
      if (!response.ok) throw Error('HTTP ' + response.status);
      const data = await response.json();
      // The panel cannot reload itself this way. Orca replaces it on an update.
      if (pageVersion && data.version && data.version !== pageVersion && location.reload) return location.reload();
      pageVersion ||= data.version;
      if (data.phase_table) steps.setTable(data.phase_table);
      forgetAnswered(data.needs || []);
      lastData = data;
      redraw();
      renderStatus(data);
    } catch (error) {
      renderOffline(error);
    }
  }
  refresh();
  interval(refresh, 15000);
  return {refresh, redraw, renderMarkdown};
}
