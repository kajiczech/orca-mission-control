import { allowedUrl, esc } from './markdown.js'

export function createLinks() {
  // Repos and trackers come from /api (config.toml and each tracker's `describe`).
  let REPOS = {}, DEFAULT_REPO = null;
  const ghBase = repo => `https://github.com/${(REPOS[repo || DEFAULT_REPO] || {}).github || ''}`;
  const prUrl = (n, repo) => `${ghBase(repo)}/pull/${n}`;
  // A handler can give a pattern that JavaScript cannot read. Its keys stay plain text.
  function readable(pattern){
    try { return !!new RegExp(pattern); } catch { return false; }
  }
  function trackers(){
    return Object.values(REPOS).map(r => r.tracker || {})
      .filter(t => t.key_pattern && t.issue_url && !t.key_pattern.startsWith('#'));
  }
  function issueUrl(key, repo){
    const options = repo && REPOS[repo]?.tracker?.key_pattern ? [REPOS[repo].tracker] : trackers();
    const t = options.find(t => new RegExp('^(?:' + t.key_pattern + ')$').test(key));
    return t?.issue_url ? t.issue_url.replace('{key}', encodeURIComponent(key.replace(/^#/, ''))) : null;
  }
  function issueLink(key, cls = 'lnk', repo){
    const url = issueUrl(key, repo);
    return allowedUrl(url) ? `<a class="${cls}" href="${esc(url)}" target="_blank">${esc(key)}</a>` : esc(key);
  }
  function urlLabel(url){
    const m = url.match(/github\.com\/([\w.-]+\/[\w.-]+)\/pull\/(\d+)/);
    if (m) return `${m[1] === (REPOS[DEFAULT_REPO] || {}).github ? '' : m[1].split('/')[1] + ' '}PR #${m[2]} ↗`;
    return url.replace(/^https?:\/\//, '').slice(0, 40) + ' ↗';
  }
  function webLink(url){
    // Agents write the dashboard's own link with its address. The address differs per window, the route does not.
    const open = url.match(/^http:\/\/(?:127\.0\.0\.1|localhost)(?::\d+)?(\/open\?path=.+)$/);
    if (open) return `<a class="lnk" href="${esc(open[1])}">Open in Orca ↗</a>`;
    return `<a class="lnk" href="${esc(url)}" title="${esc(url)}" target="_blank">${esc(urlLabel(url))}</a>`;
  }
  // One pass over the plain text, so that no rule can match inside the link of another.
  function linkify(value){
    const text = String(value ?? '');
    const keys = trackers().map(t => t.key_pattern).join('|');
    const rule = new RegExp('(?<url>https?://[^\\s<>"]*[^\\s<>"\'.,;:)])|(?<=^|[\\s(,])#(?<pr>\\d{1,6})\\b'
      + (keys ? `|(?<![\\w/-])(?<key>${keys})(?![\\w-])` : ''), 'g');
    let html = '', end = 0;
    for (const m of text.matchAll(rule)) {
      const {url, pr, key} = m.groups;
      html += esc(text.slice(end, m.index)) + (url ? webLink(url) : pr ? prNum(pr) : issueLink(key));
      end = m.index + m[0].length;
    }
    return html + esc(text.slice(end));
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
  const shaLink = (sha, repo) => `<a class="sha" href="${ghBase(repo)}/commit/${esc(sha)}" target="_blank">${esc(sha.slice(0, 10))}</a>`;
  const prNum = (n, repo) => n ? `<a class="lnk" href="${prUrl(n, repo)}" target="_blank">#${n}</a>` : '';
  function needLink(link){
    if (!allowedUrl(link)) return '';
    // Requests can store a path relative to the Mission Control home or an absolute path.
    const file = link.match(/^(?:\.\/|\/(?!\/)(?:.*\/)?)?projects\/([^/]+)\/(board\.md|plans\/[^/]+\.md)$/);
    if (file) {
      const [, project, path] = file;
      if (path === 'board.md') return `<a class="lnk" href="#${encodeURIComponent(project)}">View project</a>`;
      return `<a class="lnk" href="/plan?f=${encodeURIComponent(project + '/' + path)}" target="_blank">View plan ↗</a>`;
    }
    if (!link.startsWith('/')) return webLink(link);
    return `<a class="lnk" href="${esc(link)}" title="${esc(link)}" target="_blank">${esc(link.split('/').pop())} ↗</a>`;
  }
  function boardKeys(p, it){
    const keyRe = new RegExp(((REPOS[p.repo] || {}).tracker || {}).key_pattern || '[A-Z][A-Z0-9]*-\\d+', 'g');
    return [...new Set(String(it.Issues || '').match(keyRe) || [])];
  }
  function humanTestLinks(p, it){
    const h = it._human;
    if (!h) return '';
    const down = h.url && h.up === false ? `<span class="pill p-warn">${esc(h.url.replace(/^https?:\/\//, ''))} is not running — the dispatcher is restarting it</span>` : '';
    const test = h.url && h.up !== false ? `<a class="testbtn" href="/testtab?p=${encodeURIComponent(p.id)}&item=${encodeURIComponent(it.Item)}" target="_blank">▶ Test here: ${esc(h.url.replace(/^https?:\/\//, ''))} ↗</a>` : '';
    // A review card shows its guide itself.
    const steps = /^review-\d+$/.test(it.Item) ? '' : `<a class="pill sp" href="/plan?f=${encodeURIComponent(p.id + '/plans/' + h.file)}" target="_blank">Test steps ↗</a>`;
    const sims = (h.simulators || []).map(dev => `<a class="pill sp" href="/sim?p=${encodeURIComponent(p.id)}&item=${encodeURIComponent(it.Item)}&device=${encodeURIComponent(dev)}" target="_blank">📱 ${esc(dev)} ↗</a>`).join('');
    return `<div class="testrow">${test}${down}${sims}${steps}</div>`;
  }

  function talkLinks(d, project, item){
    const found = (project?.workers || []).filter(w => item && w.item === item.Item && w.tab && w.live === 'live').slice(0, 3);
    if (!found.length && d.dispatcher) return `<a class="pill talk" href="/agent?terminal=${encodeURIComponent(d.dispatcher)}" target="_blank">Talk to dispatcher ↗</a>`;
    return found.map(w => `<a class="pill talk" href="/agent?terminal=${encodeURIComponent(w.tab)}" target="_blank">Talk to ${esc(String(w.title).replace(/^[\w-]+:\s*/, ''))}${w.idle ? ' (idle)' : ''} ↗</a>`).join(' ');
  }
  function setRepos(repos){
    REPOS = repos || {};
    for (const r of Object.values(REPOS)) if (!readable(r.tracker?.key_pattern)) r.tracker = {};
    DEFAULT_REPO = Object.keys(REPOS)[0] || null;
  }
  return {setRepos, ghBase, prUrl, issueLink, linkify, orcaLink, agentLink, prLinks, shaLink, prNum, needLink, boardKeys,
    humanTestLinks, talkLinks};
}
