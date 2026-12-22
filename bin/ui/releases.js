import { esc } from './markdown.js'
import { ago, linkTarget, readableTitle } from './text.js'

export function createReleases({confirm, snapshot, links, clicks}) {
  const {prNum, shaLink} = links, {perform, results, resultState} = clicks;
  const aid = a => `${a.repo}/${a.key}`;
  // What shipping these PRs (newest first) means; warn, never block.
  function shipWarnings(app, prs){
    const out = [];
    const migrations = prs.flatMap(p => p.migrations || []);
    if (migrations.length) out.push(`DB migration added: ${migrations.map(m => m.split('/').slice(-3).join('/')).join(', ')}`);
    const schema = prs.filter(p => p.schema);
    if (schema.length) out.push(`API schema changes in ${schema.map(p => '#' + (p.number || p.sha.slice(0, 10))).join(', ')}: release the other apps after this`);
    const first = [...new Set(prs.flatMap(p => p.deploy_first || []))];
    const firstApp = (snapshot().releases || []).find(x => x.repo === app.repo && x.deploy_first);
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
      const off = results.get('release:' + aid(a))?.busy ? 'disabled' : '';
      const latestButton = `<button class="go" data-latest="1" ${off}>Release latest</button>`;
      function releaseControl(p, i) {
        if (i === latestRow) return latestButton;
        const run = p.run?.run_id;
        if (!run || run === a.latest?.run_id || seenRuns.has(run))
          return `<span class="why">${esc(p.no_run || '')}</span>`;
        seenRuns.add(run);
        return `<button class="go small" data-upto="${i}" ${off}>Release up to here</button>`;
      }
      const rows = prs.map((p, i) => `<div class="relpr" data-i="${i}">
          <div><div class="t">${esc(readableTitle(p.title))} ${prNum(p.number, a.repo)}</div>
            <div class="m">${esc(p.author)} · merged ${ago(p.merged)} · ${shaLink(p.sha, a.repo)}</div>
            ${(w => w.length ? `<div>${w.map(x => `<div class="warn">⚠ ${esc(x)}</div>`).join('')}</div>` : '')(shipWarnings(a, [p]))}</div>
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
          : `<span class="m">${prs.length ? 'No deploy run waits for approval yet.' : 'Nothing to release.'}</span>`}${resultState('release:' + aid(a))}</div>
        ${rows}</div>`;
    }).join('') || '<div class="card muted"><span class="spin" aria-hidden="true"></span>Loading the deploys from GitHub…</div>';
    document.getElementById('rollback').innerHTML = apps.filter(a => !a.error).map(a => `<div class="card rel" data-app="${esc(aid(a))}">
        <div class="relhead"><h3>${esc(a.name)}</h3><span class="m">"Rollback" removes that deploy and every newer one: it re-runs the production deploy just before it, which then waits for your approval like any production deploy. Other environments are not touched.</span></div>
        ${(a.history || []).map(h => `<div class="relpr">
          <div><div class="t">${shaLink(h.sha, a.repo)} ${prNum(h.number, a.repo)} ${esc(h.title)}</div>
            <div class="m">went live ${ago(h.at)}${h.url ? ` · <a href="${linkTarget(h.url)}" target="_blank">run ↗</a>` : ''}</div>
            ${h.removes.length ? `<div class="m">removes ${h.removes.length} PR${h.removes.length === 1 ? '' : 's'}:<br>${h.removes.map(u => `${prNum(u.number, a.repo)} ${esc(u.title)}`).join('<br>')}</div>` : ''}
            ${h.warnings.length ? `<div>${h.warnings.map(w => `<div class="warn">⚠ ${esc(w)}</div>`).join('')}</div>` : ''}</div>
          <div class="acts">${h.can_rerun
            ? `<button class="go small back" data-rollback="${esc(h.run_id)}" ${results.get('rollback:' + aid(a))?.busy ? 'disabled' : ''}>Rollback</button>`
            : '<span class="why">older than 30 days: GitHub cannot re-run it</span>'}</div></div>`).join('') || '<div class="m">No earlier successful production deploy found.</div>'}
        <div class="latest">${resultState('rollback:' + aid(a))}</div></div>`).join('');
  }
  const relApp = id => (snapshot().releases || []).find(a => aid(a) === id);
  function shipList(prs){ return prs.map(p => `  #${p.number || p.sha.slice(0, 10)} ${p.title} (${p.author})`).join('\n') || '  (no PR under the app paths; the run ships other changes)'; }
  async function postRelease(action, app, runId, question, label){
    const {key, repo, revision} = app;
    if (await confirm(question, label))
      await perform(`${action}:${aid(app)}`, action === 'release' ? 'approving…' : 'starting the re-run…', '/' + action,
        {app: key, repo, run_id: runId, revision});
  }
  function releaseQuestion(a, prs){
    const warns = shipWarnings(a, prs);
    return `Release ${a.name} to production (${a.environment})?\n\nThese PRs ship:\n${shipList(prs)}` + (warns.length ? `\n\nWarnings:\n${warns.map(w => '  ⚠ ' + w).join('\n')}` : '');
  }
  function releaseLatest(key){
    const a = relApp(key);
    postRelease('release', a, a.latest.run_id, releaseQuestion(a, a.prs.filter(p => a.latest_ships.includes(p.sha))), 'Release to production');
  }
  function releaseUpTo(key, i){
    const a = relApp(key);
    postRelease('release', a, a.prs[i].run.run_id, releaseQuestion(a, a.prs.slice(i)), 'Release to production');
  }
  function rollBack(key, runId){
    const a = relApp(key), h = a.history.find(x => x.run_id === runId);
    const q = `Roll back ${h.title} on ${a.name}?\n\nThis removes:\n${h.removes.map(u => `  #${u.number} ${u.title}`).join('\n') || '  (no PR under the app paths)'}\n\nIt re-runs the production deploy of ${h.target_sha.slice(0, 10)}, which then waits for your approval in GitHub like any production deploy.`
      + (h.warnings.length ? `\n\nWarnings:\n${h.warnings.map(w => '  ⚠ ' + w).join('\n')}` : '');
    postRelease('rollback', a, runId, q, 'Start rollback');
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
  return {renderReleases, releaseLatest, releaseUpTo, rollBack};
}
