import { onClick } from './clicks.js'
import { esc } from './markdown.js'
import { ago, link, pill, plural, readableTitle, SPIN } from './text.js'

const appId = app => `${app.repo}/${app.key}`;
const releaseKey = app => 'release:' + appId(app);
const rollbackKey = app => 'rollback:' + appId(app);
const shortSha = sha => sha.slice(0, 10);
const runLink = (url, label = 'run ↗') => link(url, label, 'pill p-mute');
const warningRows = warnings => warnings.length
  ? `<div>${warnings.map(text => `<div class="warn">⚠ ${esc(text)}</div>`).join('')}</div>` : '';

// The text of the confirmation dialogs.
const warningText = warnings => warnings.length
  ? '\n\nWarnings:\n' + warnings.map(text => '  ⚠ ' + text).join('\n') : '';
const prText = prs => prs.map(pr => `  #${pr.number || shortSha(pr.sha)} ${pr.title} (${pr.author})`).join('\n')
  || '  (no PR under the app paths; the run ships other changes)';

export function createReleases({confirm, snapshot, links, clicks}) {
  const {prNum, shaLink} = links, {perform, busy, resultState} = clicks;
  const releases = () => snapshot().releases || [];

  // What shipping these PRs (newest first) means; warn, never block.
  function shipWarnings(app, prs){
    const warnings = [];
    const migrations = prs.flatMap(pr => pr.migrations || []).map(file => file.split('/').slice(-3).join('/'));
    if (migrations.length) warnings.push(`DB migration added: ${migrations.join(', ')}`);
    const schema = prs.filter(pr => pr.schema).map(pr => '#' + (pr.number || shortSha(pr.sha)));
    if (schema.length)
      warnings.push(`API schema changes in ${schema.join(', ')}: release the other apps after this`);
    const needed = [...new Set(prs.flatMap(pr => pr.deploy_first || []))].map(number => '#' + number);
    if (needed.length) {
      const first = releases().find(other => other.repo === app.repo && other.deploy_first);
      warnings.push(`Release ${first ? first.name : 'the deploy-first app'} first: `
        + `this build needs the API schema change of ${needed.join(', ')}, which is not live yet`);
    }
    return warnings;
  }

  // --- unreleased PRs ---

  const latestButton = app =>
    `<button class="go" data-latest="1" ${busy(releaseKey(app)) ? 'disabled' : ''}>Release latest</button>`;
  // One button per waiting run: on the newest PR that the run ships.
  function releaseControl(app, index){
    const {run, no_run: reason} = app.prs[index], id = run?.run_id;
    const isNewest = id && app.prs.findIndex(pr => pr.run?.run_id === id) === index;
    if (!isNewest) return `<span class="why">${esc(reason)}</span>`;
    if (id === app.latest?.run_id) return latestButton(app);
    return `<button class="go small" data-upto="${index}" ${busy(releaseKey(app)) ? 'disabled' : ''}>`
      + 'Release up to here</button>';
  }
  function prRow(app, pr, index){
    return `<div class="relpr" data-i="${index}">
      <div><div class="t">${esc(readableTitle(pr.title))} ${prNum(pr.number, app.repo)}</div>
        <div class="m">${esc(pr.author)} · merged ${ago(pr.merged)} · ${shaLink(pr.sha, app.repo)}</div>
        ${warningRows(shipWarnings(app, [pr]))}</div>
      <div class="acts">${releaseControl(app, index)}</div></div>`;
  }
  function latestRun(app){
    const {latest, prs, repo} = app;
    if (!latest)
      return `<span class="m">${prs.length ? 'No deploy run waits for approval yet.' : 'Nothing to release.'}</span>`;
    const inList = prs.some(pr => pr.run?.run_id === latest.run_id);
    const ships = prs.filter(pr => app.latest_ships.includes(pr.sha)).length;
    return `${inList ? '' : latestButton(app)}
      <span class="m">ships ${plural(ships, 'PR')} · ${shaLink(latest.sha, repo)}</span>
      ${runLink(latest.url, 'waiting run ↗')}`;
  }
  function appCard(app){
    const {name, environment, error, live, prs, repo} = app;
    const title = `<h3>${esc(name)}</h3><span class="pid">${esc(environment)}</span>`;
    if (error)
      return `<div class="card rel"><div class="relhead">${title}</div>
        <div class="warn">Cannot read: ${esc(error)}</div></div>`;
    const deploying = (app.deploying || []).map(run =>
      `<div class="live">${pill('p-info', 'deploying now')} ${shaLink(run.sha, repo)} ${runLink(run.url)}</div>`);
    return `<div class="card rel" data-app="${esc(appId(app))}">
      <div class="relhead">${title}
        ${prs.length ? pill('p-warn', plural(prs.length, 'unreleased PR')) : pill('p-ok', 'up to date')}</div>
      <div class="live"><b>Live now</b> ${shaLink(live.sha, repo)} · ${ago(live.at)} · ${prNum(live.number, repo)}
        ${esc(readableTitle(live.title))} ${live.url ? runLink(live.url) : ''}</div>
      ${deploying.join('')}
      <div class="latest">${latestRun(app)}${resultState(releaseKey(app))}</div>
      ${prs.map((pr, index) => prRow(app, pr, index)).join('')}</div>`;
  }

  // --- rollback ---

  function deployRow(app, deploy){
    const removed = deploy.removes.map(pr => `${prNum(pr.number, app.repo)} ${esc(pr.title)}`);
    const button = `<button class="go small back" data-rollback="${esc(deploy.run_id)}" `
      + `${busy(rollbackKey(app)) ? 'disabled' : ''}>Rollback</button>`;
    return `<div class="relpr">
      <div><div class="t">${shaLink(deploy.sha, app.repo)} ${prNum(deploy.number, app.repo)} ${esc(deploy.title)}</div>
        <div class="m">went live ${ago(deploy.at)}${deploy.url ? ' · ' + link(deploy.url, 'run ↗', '') : ''}</div>
        ${removed.length
          ? `<div class="m">removes ${plural(removed.length, 'PR')}:<br>${removed.join('<br>')}</div>` : ''}
        ${warningRows(deploy.warnings)}</div>
      <div class="acts">${deploy.can_rerun ? button
        : '<span class="why">older than 30 days: GitHub cannot re-run it</span>'}</div></div>`;
  }
  function rollbackCard(app){
    const rows = (app.history || []).map(deploy => deployRow(app, deploy)).join('');
    return `<div class="card rel" data-app="${esc(appId(app))}">
      <div class="relhead"><h3>${esc(app.name)}</h3><span class="m">"Rollback" removes that deploy and every newer one:
        it re-runs the production deploy just before it, which then waits for your approval like any production deploy.
        Other environments are not touched.</span></div>
      ${rows || '<div class="m">No earlier successful production deploy found.</div>'}
      <div class="latest">${resultState(rollbackKey(app))}</div></div>`;
  }
  function renderReleases(){
    document.getElementById('rellist').innerHTML = releases().map(appCard).join('')
      || `<div class="card muted">${SPIN}Loading the deploys from GitHub…</div>`;
    document.getElementById('rollback').innerHTML = releases().filter(app => !app.error).map(rollbackCard).join('');
  }

  // --- clicks ---

  const appOf = el => releases().find(app => appId(app) === el.closest('.rel').dataset.app);
  // The PRs that a release button ships. Its row and every older one, or what GitHub says the latest run holds.
  function shippedBy(button, app){
    return button.dataset.latest ? app.prs.filter(pr => app.latest_ships.includes(pr.sha))
      : app.prs.slice(Number(button.dataset.upto));
  }
  async function startRun(action, key, app, runId, question, label, pending){
    const {repo, revision} = app;
    if (await confirm(question, label))
      await perform(key, pending, '/' + action, {app: app.key, repo, run_id: runId, revision});
  }
  onClick('#rellist button', button => {
    const app = appOf(button), prs = shippedBy(button, app);
    const run = button.dataset.latest ? app.latest : prs[0].run;
    const question = `Release ${app.name} to production (${app.environment})?\n\nThese PRs ship:\n${prText(prs)}`
      + warningText(shipWarnings(app, prs));
    startRun('release', releaseKey(app), app, run.run_id, question, 'Release to production', 'approving…');
  });
  onClick('[data-rollback]', button => {
    const app = appOf(button), runId = Number(button.dataset.rollback);
    const deploy = app.history.find(entry => entry.run_id === runId);
    const removed = deploy.removes.map(pr => `  #${pr.number} ${pr.title}`).join('\n');
    const question = `Roll back ${deploy.title} on ${app.name}?\n\n`
      + `This removes:\n${removed || '  (no PR under the app paths)'}\n\n`
      + `It re-runs the production deploy of ${shortSha(deploy.target_sha)}, `
      + 'which then waits for your approval in GitHub like any production deploy.' + warningText(deploy.warnings);
    startRun('rollback', rollbackKey(app), app, runId, question, 'Start rollback', 'starting the re-run…');
  });
  onClick('.relhead .jump', () => document.getElementById('rollback-title').scrollIntoView());

  // Hovering a release button marks the PRs that ship together.
  function markShips(button, on){
    const app = appOf(button), ships = shippedBy(button, app);
    button.closest('.rel').querySelectorAll('.relpr').forEach(row =>
      row.classList.toggle('ships', on && ships.includes(app.prs[row.dataset.i])));
  }
  for (const [event, on] of [['mouseover', true], ['mouseout', false]])
    document.addEventListener(event, e => {
      const button = e.target.closest('#rellist button');
      if (button) markShips(button, on);
    });

  return {renderReleases};
}
