import { onClick } from './clicks.js'
import { esc } from './markdown.js'
import { DOT, link, pill, plural } from './text.js'

const portLinks = ports => ports.map(port => link(`http://localhost:${port}`, ':' + port, 'port')).join(' ');
const folderEnd = folder => esc((folder || '').slice(-60));
const isStale = server => server.state === 'STALE';

function serverRow(server){
  const {ports, kind, item, project, folder, why, age_h: hours, pid} = server;
  const [color, label] = isStale(server) ? ['p-warn', 'stale'] : ['p-ok', 'in use'];
  const owner = item ? `<b>${esc(item)}</b> <span class="muted">${esc(project)}</span>`
    : `<span class="muted mono">${folderEnd(folder)}</span>`;
  return `<tr class="${isStale(server) ? 'stale' : ''}">
    <td><span class="pill ${color}" title="${esc(why)}">${label}</span></td>
    <td>${portLinks(ports)}</td><td>${esc(kind)}</td><td>${owner}</td>
    <td class="muted">${hours} h</td><td class="muted">pid ${pid}</td></tr>`;
}
function containerRow({ports, name, count, folder, age}){
  return `<tr><td>${pill('p-mute', 'docker')}</td><td>${portLinks(ports)}</td>
    <td>${esc(name)}${count > 1 ? ` <span class="muted">×${count}</span>` : ''}</td>
    <td class="muted mono">${folderEnd(folder)}</td><td class="muted">${esc(age)}</td><td></td></tr>`;
}

export function createServices({confirm, alert, clicks}) {
  const {perform, busy} = clicks;
  function renderServices({services: servers = [], docker = []}){
    const stale = servers.filter(isStale).length;
    const containers = docker.reduce((sum, group) => sum + group.count, 0);
    const cleanup = stale
      ? `<button class="relbtn" data-cleanup ${busy('freeports') ? 'disabled' : ''}>`
        + `${DOT}Free ${plural(stale, 'stale port')}</button>`
      : pill('p-ok', 'no stale dev servers');
    const noServer = '<tr><td colspan=6 class="muted">No local dev server is running.</td></tr>';
    document.getElementById('services').innerHTML = `<div class="card svc">
      <div class="svchead">
        <span>${plural(servers.length, 'dev server')} · ${plural(containers, 'Docker container')}</span>
        ${cleanup}</div>
      <table>${servers.map(serverRow).join('') || noServer}${docker.map(containerRow).join('')}</table></div>`;
  }
  onClick('[data-cleanup]', async () => {
    if (!(await confirm('Stop the stale development servers listed here?', 'Free ports'))) return;
    const result = await perform('freeports', 'Stopping…', '/freeports');
    if (result) await alert(result.text);
  });
  return {renderServices};
}
