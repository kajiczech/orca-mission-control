import { planUrl } from './links.js'
import { esc } from './markdown.js'
import { DOT, itemTitle, link, pill, readableTitle, SPIN, words } from './text.js'

const section = (title, body) => `<div class="sub"><h4>${title}</h4>${body}</div>`;
const emptyNote = text => `<div class="empty">${text}</div>`;

function prPills(pr){
  const {state, isInMergeQueue, queue, reviewDecision: review, checks} = pr;
  const stateKind = {MERGED: 'p-ok', CLOSED: 'p-bad'}[state] || 'p-info';
  const reviewKind = {APPROVED: 'p-ok', CHANGES_REQUESTED: 'p-warn'}[review] || 'p-mute';
  const checksKind = {SUCCESS: 'p-ok', FAILURE: 'p-bad', ERROR: 'p-bad'}[checks] || 'p-info';
  return pill(stateKind, words(state))
    + (isInMergeQueue ? pill('p-accent', 'merge queue · ' + words(queue)) : '')
    + (review ? pill(reviewKind, 'review: ' + words(review)) : '')
    + (checks ? pill(checksKind, 'checks: ' + words(checks)) : '');
}
function releaseLink({state, url}){
  const label = {
    failed: 'Release failed — open the deploy run',
    approval: 'Prod deploy waits for your approval — approve it',
  }[state] || 'Releasing — watch the deploy';
  return link(url, `${state === 'releasing' ? SPIN : DOT}${label} ↗`, state === 'failed' ? 'relbtn bad' : 'relbtn');
}
function issuePill(state){
  return pill({IN_REVIEW: 'p-info', IN_PROGRESS: 'p-accent', DONE: 'p-ok'}[state] || 'p-mute', words(state));
}
function costPill({tokens, minutes, over}){
  const amount = tokens >= 1e6 ? (tokens / 1e6).toFixed(1) + 'M' : Math.round(tokens / 1e3) + 'k';
  const title = 'tokens and agent minutes used by this item so far' + (over ? ' — over the step budget' : '');
  return `<span class="pill p-mute" title="${title}">`
    + `${over ? '⚠ ' : ''}${amount} tokens · ${Math.round(minutes)} min</span>`;
}
function sessionActivity({at, state, newer}){
  const time = new Date(at).toLocaleString([], {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'});
  const label = state === 'running' ? 'Agent working' : 'Last agent activity';
  return `<div class="latest">${label} · ${esc(time)}${newer ? ' · Newer than board update' : ''}</div>`;
}
// "2026-12-01 10:20" -> "10:20" today, "12.01 10:20" on another day
function shortTime(at){
  const [day, time] = [at.slice(0, 10), at.slice(11)];
  return day === new Date().toLocaleDateString('sv') ? time : day.slice(5).replace('-', '.') + ' ' + time;
}
function shipBlockers(item){
  const labels = item.label_blockers || [];
  const title = labels.length ? 'Not labelled: ' + labels.join('; ') : '';
  return `<div class="blockers" title="${esc(title)}"><b>Not queued yet:</b> `
    + `${item.ship_blockers.map(esc).join(' · ')}</div>`;
}
function planLinks(project, item){
  const links = item._plans.map(file => {
    const name = file.replace(item.Item + '-', '').replace(/\.md$/, '');
    return link(planUrl(`${project.id}/plans/${file}`), esc(name) + ' ↗', 'pill sp');
  });
  return `<div class="plans">${links.join('')}</div>`;
}

export function createProjects({links, steps, shots}) {
  const {prUrl, prPill, prNumbers, issueLink, linkify, orcaLink, agentLink, boardKeys, humanTestLinks} = links;

  function taskTitle(project, item){
    const keys = boardKeys(project, item), [number] = prNumbers(item.PR);
    const issue = project.issues?.find(i => keys.includes(i.key));
    const pr = project.prs.find(p => String(p.number) === number);
    const title = issue?.title || item._review?.title || pr?.title;
    return title ? readableTitle(title) : itemTitle(item.Item);
  }
  function prRow(project, number){
    const pr = project.prs.find(p => String(p.number) === number);
    return `<div class="pr">${prPill(number, project.repo)}${pr ? prPills(pr) : ''}</div>`
      + (pr?.title ? link(prUrl(number, project.repo), esc(pr.title), 'prtitle') : '')
      + (pr?.release ? releaseLink(pr.release) : '');
  }
  function agentRow(worker, title, detail){
    return `<div class="agent"><span class="ad ${worker.live === 'live' ? 'live' : 'other'}"></span>
      <div style="flex:1"><div class="t">${esc(title)}</div><div class="w">${esc(detail)}</div></div>
      ${agentLink(worker)}</div>`;
  }
  function itemAgent(worker){
    // The section already names the item: "cart: build" -> "build"
    const title = worker.title.split(':').slice(1).join(':').trim() || worker.title;
    return agentRow(worker, title, worker.idle ? 'idle (kept)' : worker.live);
  }

  function progress(item){
    const {_latest: latest, _session: session} = item;
    return `<div class="wait">${linkify(item['Waiting for'])}</div>`
      + (latest ? `<div class="latest"><time>${esc(shortTime(latest.at))}</time> `
        + `${linkify(latest.text.slice(0, 280))}</div>` : '')
      + (session ? sessionActivity(session) : '');
  }
  function issueRow(project, item){
    return `<div>${boardKeys(project, item).map(key => issueLink(key, project.repo)).join(' ')}</div>`;
  }
  function itemCard(project, item){
    const phase = item._phase, id = esc(item.Item), early = steps.isEarly(phase.phase);
    // A shipped item needs no next step, agent, issue or workspace on its card.
    const open = !steps.isLive(phase.phase);
    const agents = project.workers.filter(w => w.item === item.Item);
    const numbers = prNumbers(item.PR);
    const prs = numbers.map(number => prRow(project, number)).join('') || emptyNote('No PR yet.');
    const workspace = String(item.Worktree || item['Orca workspace (branch)'] || '').split('/').pop();
    const showIssues = open && (early || phase.side) && boardKeys(project, item).length;
    return `<div class="box">
      <div class="top">
        <span class="name" data-item="${id}" title="${id}">${esc(taskTitle(project, item))}</span>
        ${steps.phasePill(item.Phase, phase)}${item._cost ? costPill(item._cost) : ''}
        <span style="margin-left:auto">${orcaLink(item._path)}</span></div>
      ${steps.pipeline(phase, item)}
      ${phase.phase === 'OWNER_TRY' ? humanTestLinks(project, item) : ''}
      ${open ? progress(item) : ''}
      ${item.ship_blockers?.length ? shipBlockers(item) : ''}
      ${numbers.length || !early ? section('Pull request', prs) : ''}
      ${open && agents.length ? section('Agents', agents.map(itemAgent).join('')) : ''}
      ${item._shots?.length ? shots.shotBox(project, item) : ''}
      ${item._plans?.length ? section('Plans and reviews', planLinks(project, item)) : ''}
      ${showIssues ? section('Issues', issueRow(project, item)) : ''}
      ${open && workspace ? `<div class="ws">workspace · ${esc(workspace.slice(0, 60))}</div>` : ''}
    </div>`;
  }

  function activityLog(lines){
    return [...lines].reverse().map(line => {
      const [, time, text] = line.match(/^\d{4}-\d{2}-\d{2}\s+(\d{1,2}:\d{2})?\s*(.*)$/) || [];
      return `<li>${time ? `<time>${time}</time>` : ''}${linkify(text ?? line)}</li>`;
    }).join('');
  }
  function boardIssues(project){
    const titles = new Map();
    for (const item of project.items)
      for (const key of boardKeys(project, item))
        if (!titles.has(key)) titles.set(key, taskTitle(project, item));
    return [...titles].map(([key, title]) =>
      `<div class="issue">${issueLink(key, project.repo, 'k')}<span class="ti">${esc(title)}</span></div>`).join('')
      || emptyNote('No issues linked on this board.');
  }
  function trackerIssues({issues}){
    if (issues === null) return emptyNote('The tracker cannot be read now.');
    return (issues || []).map(({state, url, key, title}) =>
      `<div class="issue ${['DONE', 'CANCELED'].includes(state) ? 'done' : ''}">${link(url, esc(key), 'k')}
        <span class="ti">${esc(title)}</span>${issuePill(state)}</div>`).join('')
      || emptyNote('No issues in the tracker project.');
  }
  function projectHtml(project){
    const items = project.items.filter(item => !item._in_history && item._phase.phase !== 'DONE');
    const names = new Set(items.map(item => item.Item));
    const others = project.workers.filter(w => !names.has(w.item));
    const noTracker = project.issues === null && !project.tracker_project && !project.tracker_url;
    return `<div class="project">
      <div class="boxes">${items.map(item => itemCard(project, item)).join('') || emptyNote('No items.')}</div>
      ${others.length ? `<h2 style="margin-top:16px">Other agents</h2><div class="card">
        ${others.map(w => agentRow(w, w.title, `${w.workspace} · ${w.live}`)).join('')}</div>` : ''}
      <div class="grid" style="margin-top:16px">
        <div><h2>Recent activity</h2><ul class="log">${activityLog(project.log)}</ul></div>
        <div><h2>${noTracker ? 'Issues on this board' : 'All tracker issues'}</h2>
          <div class="card issues">${noTracker ? boardIssues(project) : trackerIssues(project)}</div></div>
      </div></div>`;
  }
  return {projectHtml, taskTitle};
}
