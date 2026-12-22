import { esc } from './markdown.js'
import { words } from './text.js'

export function createPipeline() {
  // The workflow steps of config.toml in order, and who drives each. Both come from /api.
  let PHASES = [], DRIVERS = {};
  // The five stages of the pipeline. A step of config.toml that is not listed joins the stage of the step before it.
  const STAGES = [['Design', ['DESIGN','PLAN_REVIEW','SIGNOFF']], ['Build', ['BUILDING','OWNER_TRY']],
    ['Check', ['AUDIT','REVIEW','MANUAL_TEST']], ['Ship', ['PUSHED','SHEPHERD','APPROVAL','QUEUE']],
    ['Live', ['SHIP_CHECK','DONE']]];
  const STEP_LABEL = {DESIGN:'design', PLAN_REVIEW:'plan review', SIGNOFF:'your sign-off', BUILDING:'build', OWNER_TRY:'you try it',
    AUDIT:'audit', REVIEW:'review', MANUAL_TEST:'manual test', PUSHED:'push', SHEPHERD:'CI', APPROVAL:'approval', QUEUE:'queue',
    SHIP_CHECK:'release', DONE:'done'};
  const stepLabel = id => STEP_LABEL[id] || words(id);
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
    return phase.phase;
  }
  function pipeline(phase, item){
    // Extra steps for this item come from gates.jsonl lines with "after" (the step they follow) and "label".
    const gates = item._gates || {}, known = new Set(PHASES);
    const extras = Object.entries(gates).filter(([id, g]) => !known.has(id) && g.after);
    const groups0 = stages().map(([label, steps]) => [label, steps.flatMap(st => [st,
      ...extras.filter(([, g]) => g.after === st[0]).map(([id, g]) => [id, g.label || stepLabel(id)])])]);
    const flat = groups0.flatMap(([, steps]) => steps.map(([id]) => id));
    const extraNow = extras.map(([id]) => id).find(id => id === phase.unknown);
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
    const detail = words(item.Phase);
    const caption = phase.side === 'QUEUED' || detail === words(phase.phase) ? '' : detail;
    return `<div class="dstep">${groups}</div>${caption ? `<div class="now-cap">${esc(caption.slice(0, 90))}</div>` : ''}`;
  }

  function phasePill(text, phase){
    if (phase.side === 'QUEUED') return '<span class="pill p-mute">queued</span>';
    if (phase.side === 'PAUSED') return '<span class="pill p-mute">paused</span>';
    if (phase.side) return `<span class="pill p-warn">${esc(words(phase.side))}</span>`;
    if (phase.phase) return `<span class="pill sp">${esc(words(phase.phase))}</span>`;
    return `<span class="pill p-mute">${esc(String(text).slice(0,30) || '—')}</span>`;
  }
  function setTable(table){
    PHASES = table.order;
    DRIVERS = Object.fromEntries(table.steps.map(st => [st.name, st.driver]));
  }
  return {setTable, STAGES, stageIndex, pipeline, phasePill};
}
