import { allowedUrl, esc } from './markdown.js'
import { link, pill } from './text.js'

const withoutScheme = url => url.replace(/^https?:\/\//, '');
const agentUrl = terminal => `/agent?terminal=${encodeURIComponent(terminal)}`;
export const planUrl = file => `/plan?f=${encodeURIComponent(file)}`;

export function createLinks() {
  // Repos and trackers come from /api (config.toml and each tracker's `describe`).
  let repos = {}, defaultRepo = null;
  function setRepos(value){
    repos = value || {};
    defaultRepo = Object.keys(repos)[0] || null;
    for (const repo of Object.values(repos)) if (!readable(repo.tracker?.key_pattern)) repo.tracker = {};
  }
  // A handler can give a pattern that JavaScript cannot read. Its keys stay plain text.
  function readable(pattern){
    try { return !!new RegExp(pattern); } catch { return false; }
  }

  // --- GitHub ---

  const ghBase = repo => `https://github.com/${repos[repo || defaultRepo]?.github || ''}`;
  const prUrl = (number, repo) => `${ghBase(repo)}/pull/${number}`;
  const prNum = (number, repo) => number ? link(prUrl(number, repo), '#' + number) : '';
  const prPill = (number, repo) => link(prUrl(number, repo), `PR #${number} ↗`, 'pill p-info');
  const prNumbers = text => [...String(text || '').matchAll(/#(\d{1,6})\b/g)].map(m => m[1]);
  const shaLink = (sha, repo) => link(`${ghBase(repo)}/commit/${sha}`, esc(sha.slice(0, 10)), 'sha');

  // --- issues ---

  function trackers(){
    return Object.values(repos).map(repo => repo.tracker || {})
      .filter(t => t.key_pattern && t.issue_url && !t.key_pattern.startsWith('#'));
  }
  function issueUrl(key, repo){
    const own = repos[repo]?.tracker;
    const tracker = (own?.key_pattern ? [own] : trackers())
      .find(t => new RegExp('^(?:' + t.key_pattern + ')$').test(key));
    return tracker?.issue_url?.replace('{key}', encodeURIComponent(key.replace(/^#/, '')));
  }
  function issueLink(key, repo, kind){
    const url = issueUrl(key, repo);
    return allowedUrl(url) ? link(url, esc(key), kind) : esc(key);
  }
  function boardKeys(project, item){
    const pattern = repos[project.repo]?.tracker?.key_pattern || '[A-Z][A-Z0-9]*-\\d+';
    return [...new Set(String(item.Issues || '').match(new RegExp(pattern, 'g')))];
  }

  // --- links in text that an agent wrote ---

  function urlLabel(url){
    const pr = url.match(/github\.com\/([\w.-]+\/[\w.-]+)\/pull\/(\d+)/);
    if (!pr) return withoutScheme(url).slice(0, 40) + ' ↗';
    const [, name, number] = pr;
    return `${name === repos[defaultRepo]?.github ? '' : name.split('/')[1] + ' '}PR #${number} ↗`;
  }
  function webLink(url){
    // Agents write the dashboard's own link with its address. The address differs per window, the route does not.
    const open = url.match(/^http:\/\/(?:127\.0\.0\.1|localhost)(?::\d+)?(\/open\?path=.+)$/);
    return open ? link(open[1], 'Open in Orca ↗') : link(url, esc(urlLabel(url)), 'lnk', url);
  }
  // One pass over the plain text, so that no rule can match inside the link of another.
  function linkify(value){
    const text = String(value ?? '');
    const keys = trackers().map(t => t.key_pattern).join('|');
    const rule = new RegExp('(?<url>https?://[^\\s<>"]*[^\\s<>"\'.,;:)])|(?<=^|[\\s(,])#(?<pr>\\d{1,6})\\b'
      + (keys ? `|(?<![\\w/-])(?<key>${keys})(?![\\w-])` : ''), 'g');
    let html = '', end = 0;
    for (const match of text.matchAll(rule)) {
      const {url, pr, key} = match.groups;
      html += esc(text.slice(end, match.index)) + (url ? webLink(url) : pr ? prNum(pr) : issueLink(key));
      end = match.index + match[0].length;
    }
    return html + esc(text.slice(end));
  }
  function needLink(url){
    if (!allowedUrl(url)) return '';
    // Requests can store a path relative to the Mission Control home or an absolute path.
    const file = url.match(/^(?:\.\/|\/(?!\/)(?:.*\/)?)?projects\/([^/]+)\/(board\.md|plans\/[^/]+\.md)$/);
    if (file) {
      const [, project, path] = file;
      if (path === 'board.md') return `<a class="lnk" href="#${encodeURIComponent(project)}">View project</a>`;
      return link(planUrl(project + '/' + path), 'View plan ↗');
    }
    return url.startsWith('/') ? link(url, esc(url.split('/').pop()) + ' ↗', 'lnk', url) : webLink(url);
  }

  // --- links that make Orca open something ---

  function orcaLink(path){
    if (!path) return '';
    return link(`/open?path=${encodeURIComponent(path)}`, 'Open in Orca ↗', 'pill p-accent',
      'Switch Orca to this workspace');
  }
  function agentLink(worker){
    return worker.tab ? link(agentUrl(worker.tab), 'Watch ↗', 'pill p-ok', "Switch Orca to this agent's tab") : '';
  }
  function talkLinks(snapshot, project, item){
    const agents = (project?.workers || [])
      .filter(w => item && w.item === item.Item && w.tab && w.live === 'live').slice(0, 3);
    if (!agents.length && snapshot.dispatcher)
      return link(agentUrl(snapshot.dispatcher), 'Talk to dispatcher ↗', 'pill talk');
    return agents.map(w => {
      const name = String(w.title).replace(/^[\w-]+:\s*/, '');
      return link(agentUrl(w.tab), `Talk to ${esc(name)}${w.idle ? ' (idle)' : ''} ↗`, 'pill talk');
    }).join(' ');
  }
  function humanTestLinks(project, item){
    const {url, up, file, simulators = []} = item._human || {};
    if (!item._human) return '';
    const target = `p=${encodeURIComponent(project.id)}&item=${encodeURIComponent(item.Item)}`;
    const page = !url ? ''
      : up === false ? pill('p-warn', withoutScheme(url) + ' is not running — the dispatcher is restarting it')
      : link('/testtab?' + target, `▶ Test here: ${esc(withoutScheme(url))} ↗`, 'testbtn');
    const devices = simulators.map(device =>
      link(`/sim?${target}&device=${encodeURIComponent(device)}`, `📱 ${esc(device)} ↗`, 'pill sp')).join('');
    // A review card shows its guide itself.
    const steps = /^review-\d+$/.test(item.Item) ? ''
      : link(planUrl(`${project.id}/plans/${file}`), 'Test steps ↗', 'pill sp');
    return `<div class="testrow">${page}${devices}${steps}</div>`;
  }

  return {setRepos, ghBase, prUrl, prNum, prPill, prNumbers, shaLink, issueLink, boardKeys, linkify, needLink,
    orcaLink, agentLink, talkLinks, humanTestLinks};
}
