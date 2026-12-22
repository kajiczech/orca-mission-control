import { esc } from './markdown.js'
import { pill, plural, words } from './text.js'

// The five stages of the pipeline. A step of config.toml that is not listed joins the stage of the step before it.
const STAGES = [
  ['Design', ['DESIGN', 'PLAN_REVIEW', 'SIGNOFF']],
  ['Build', ['BUILDING', 'OWNER_TRY']],
  ['Check', ['AUDIT', 'REVIEW', 'MANUAL_TEST']],
  ['Ship', ['PUSHED', 'SHEPHERD', 'APPROVAL', 'QUEUE']],
  ['Live', ['SHIP_CHECK', 'DONE']],
];
const STEP_LABEL = {SIGNOFF: 'your sign-off', BUILDING: 'build', OWNER_TRY: 'you try it', PUSHED: 'push',
  SHEPHERD: 'CI', SHIP_CHECK: 'release'};
const stepLabel = id => STEP_LABEL[id] || words(id);
const MARKS = {done: '✓', blocked: '!', failed: '✕'};

export function createPipeline() {
  // The workflow steps of config.toml in order, and who drives each. Both come from /api.
  let order = [], drivers = {};
  function setTable(table){
    order = table.order;
    drivers = Object.fromEntries(table.steps.map(step => [step.name, step.driver]));
  }

  // The index in STAGES, or -1 for an unknown step.
  function stageIndex(id){
    const at = order.indexOf(id);
    for (let i = at; i >= 0; i--) {
      const stage = STAGES.findIndex(([, ids]) => ids.includes(order[i]));
      if (stage >= 0) return stage;
    }
    return at >= 0 ? 0 : -1;
  }
  const isEarly = id => [0, 1].includes(stageIndex(id));
  const isLive = id => stageIndex(id) === STAGES.length - 1;

  // Extra steps for one item come from gates.jsonl lines with "after" (the step they follow) and "label".
  function stagesOf(gates){
    const extras = Object.entries(gates).filter(([id, gate]) => !order.includes(id) && gate.after)
      .map(([id, gate]) => ({id, label: gate.label || stepLabel(id), after: gate.after}));
    return STAGES.map(([label], stage) => ({
      label,
      steps: order.filter(id => stageIndex(id) === stage)
        .flatMap(id => [{id, label: stepLabel(id)}, ...extras.filter(extra => extra.after === id)]),
    })).filter(({steps}) => steps.length);
  }
  function currentStep(phase){
    if (phase.side === 'SIGNOFF_OWNER' && order.includes('SIGNOFF')) return 'SIGNOFF';
    if (phase.side === 'BLOCKED_APPROVAL') return 'APPROVAL';
    return phase.phase;
  }
  // `offset` is the distance from the current step: negative for a step that has passed.
  function stepState(id, gate, offset, blocked){
    if (offset === 0) return blocked ? 'blocked' : 'now';
    if (gate?.last === 'FAIL') return 'failed';
    if (gate?.last === 'SKIP') return 'skipped';
    if (!(offset < 0)) return 'todo';
    // Owner steps are done only when gates.jsonl says so. Passing them in phase order is not the owner's tick.
    return drivers[id] === 'OWNER' && gate?.last !== 'PASS' ? 'missed' : 'done';
  }
  function stepTitle(label, gate, state){
    if (state === 'missed') return `${label}: never happened (no gate line)`;
    if (!gate) return '';
    if (gate.last === 'SKIP') return `${label}: skipped${gate.reason ? ' — ' + gate.reason : ''}`;
    return `${label}: ${plural(gate.fails, 'failed round')}; last ${gate.last}`
      + (gate.round ? ` (r${gate.round})` : '') + (gate.time ? ` at ${gate.time}` : '');
  }
  function stepNode({id, label}, gate, offset, blocked){
    const state = stepState(id, gate, offset, blocked), title = stepTitle(label, gate, state);
    return `<div class="dn ${state}"${title && ` title="${esc(title)}"`}>`
      + `<div class="node">${MARKS[state] || ''}</div><div class="lab">${esc(label)}</div></div>`;
  }
  function pipeline(phase, item){
    const gates = item._gates || {}, stages = stagesOf(gates);
    const ids = stages.flatMap(({steps}) => steps.map(step => step.id));
    const current = ids.indexOf(ids.includes(phase.unknown) ? phase.unknown : currentStep(phase));
    // Without a known current step, every step is still to do.
    const offset = id => current < 0 ? Infinity : ids.indexOf(id) - current;
    const blocked = !!phase.side && !['QUEUED', 'PAUSED'].includes(phase.side);
    const groups = stages.map(({label, steps}) => {
      const state = offset(steps.at(-1).id) < 0 ? 'done' : offset(steps[0].id) <= 0 ? 'now' : 'todo';
      const nodes = steps.map(step => stepNode(step, gates[step.id], offset(step.id), blocked)).join('');
      return `<div class="dg ${state}"><div class="gh">${label}</div><div class="gn">${nodes}</div></div>`;
    }).join('');
    const detail = words(item.Phase);
    const caption = phase.side === 'QUEUED' || detail === words(phase.phase) ? '' : detail;
    return `<div class="dstep">${groups}</div>`
      + (caption && `<div class="now-cap">${esc(caption.slice(0, 90))}</div>`);
  }

  function phasePill(text, phase){
    if (['QUEUED', 'PAUSED'].includes(phase.side)) return pill('p-mute', words(phase.side));
    if (phase.side) return pill('p-warn', words(phase.side));
    if (phase.phase) return pill('sp', words(phase.phase));
    return pill('p-mute', String(text).slice(0, 30) || '—');
  }
  return {setTable, isEarly, isLive, pipeline, phasePill};
}
