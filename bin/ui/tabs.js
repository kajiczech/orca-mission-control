import { esc } from './markdown.js'
import { link, plural } from './text.js'

export const activeItems = ({active_count: count, items}) => count ?? items.length;

// The project switcher: a row of tabs, or a select when the tabs do not fit.
export function createTabs({location}) {
  const nav = document.getElementById('tabs');
  const list = nav.querySelector('.tablist'), picker = nav.querySelector('select');
  picker.onchange = () => { location.hash = picker.value; };
  function fit(){
    const tooWide = list.childElementCount > 1 && list.scrollWidth > list.clientWidth;
    list.parentElement.classList.toggle('compact', tooWide);
  }
  new ResizeObserver(fit).observe(list);

  function trackerLink({id, name, tracker_url: url}){
    const label = id === name ? '' : esc(id);
    return url ? link(url, (label || 'Tracker') + ' ↗', '', 'Open in tracker') : label;
  }
  function tab(project, needs, selected){
    const {id, name, workers} = project, active = activeItems(project);
    const pending = new Set(needs.filter(need => need.project === id).map(need => need.item || need.id)).size;
    const running = workers.filter(w => !w.idle).length;
    const label = esc([name, active && plural(active, 'item'), running && plural(running, 'agent'), pending && pending + ' pending']
      .filter(Boolean).join(' · '));
    return `<a class="tab ${selected ? 'on' : ''}" href="#${encodeURIComponent(id)}" aria-label="${label}"
      title="${label}" ${selected ? 'aria-current="page"' : ''}>
      ${esc(name)}${active ? `<span class="count">${active}</span>` : ''}${pending ? `<span class="tc warn">${pending}</span>` : ''}</a>`;
  }
  let shown = '';
  function renderTabs(projects, needs, current){
    const active = projects.find(project => project.id === current);
    nav.hidden = !active;
    if (!active) return;
    const tracker = trackerLink(active);
    const tabs = projects.length === 1 ? `<h2>${esc(active.name)}</h2>`
      : projects.map(project => tab(project, needs, project === active)).join('');
    // A rebuild would close an open select and drop the keyboard focus.
    if (tracker + tabs === shown) return;
    shown = tracker + tabs;
    nav.querySelector('.project-ref').innerHTML = tracker;
    list.innerHTML = tabs;
    picker.replaceChildren(...[...list.querySelectorAll('a')].map(a => {
      const option = document.createElement('option');
      option.textContent = a.title;
      option.value = a.getAttribute('href');
      option.selected = a.classList.contains('on');
      return option;
    }));
    fit();
  }
  return {renderTabs};
}
