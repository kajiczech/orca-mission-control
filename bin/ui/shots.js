import { onClick } from './clicks.js'
import { esc } from './markdown.js'

export function createShots({localStorage, shotAttribute}) {
  // The owner's choice per item survives a refresh and a restart.
  const closed = new Set(JSON.parse(localStorage.getItem('shotsClosed') || '[]'));
  document.addEventListener('toggle', e => {
    if (!e.target.matches('details.shotbox')) return;
    const {open, dataset: {sk: key}} = e.target;
    if (open) closed.delete(key);
    else closed.add(key);
    localStorage.setItem('shotsClosed', JSON.stringify([...closed]));
  }, true);

  function shotTiles(project, item){
    return (item._shots || []).map(file => {
      const url = '/shot?f=' + encodeURIComponent(`${project.id}/screenshots/${item.Item}/${file}`);
      // run-1/01-home_page.png -> home page
      const name = file.split('/').pop().replace(/\.\w+$/, '').replace(/^\d+[-_]/, '').replace(/[-_]/g, ' ');
      const caption = esc(name);
      return `<a href="${url}" data-cap="${caption}"><img loading="lazy" ${shotAttribute}="${url}" alt="${caption}">`
        + `<span>${caption}</span></a>`;
    }).join('');
  }
  function shotHeading(item){
    return ['Screenshots', item._shots.length, item._shot_run && esc(item._shot_run.replace('run-', 'run ')),
      item._shot_pending && 'a new run is being taken'].filter(Boolean).join(' · ');
  }
  function shotBox(project, item){
    const key = project.id + '/' + item.Item;
    return `<details class="sub shotbox" data-sk="${esc(key)}" ${closed.has(key) ? '' : 'open'}>
      <summary><h4>${shotHeading(item)}</h4></summary>
      <div class="shots">${shotTiles(project, item)}</div></details>`;
  }

  // --- the full-size view: one row of screenshots, with keys and buttons to step through it ---

  let shown = [], at = 0;
  onClick('.shots a[data-cap]', (link, e) => {
    e.preventDefault();
    shown = [...link.closest('.shots').querySelectorAll('a')];
    at = shown.indexOf(link);
    showShot();
    lightbox().classList.add('on');
  });
  function lightbox(){
    const existing = document.getElementById('lightbox');
    if (existing) return existing;
    const box = document.createElement('div');
    box.id = 'lightbox';
    box.onclick = () => box.classList.remove('on');
    document.addEventListener('keydown', e => {
      if (!box.classList.contains('on')) return;
      if (e.key === 'Escape') box.classList.remove('on');
      const step = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[e.key];
      if (!step) return;
      e.preventDefault();
      stepShot(step);
    });
    document.body.appendChild(box);
    return box;
  }
  function stepShot(step){
    at = (at + step + shown.length) % shown.length;
    showShot();
  }
  function showShot(){
    const box = lightbox(), caption = esc(shown[at].dataset.cap);
    box.innerHTML = `<button class="lbnav prev" aria-label="Previous">‹</button>
      <div class="lbimage"><img alt="${caption}"></div>
      <button class="lbnav next" aria-label="Next">›</button>
      <div class="lbtools"><button class="lbzoom">Zoom in</button>
        <span>${caption} · ${at + 1} / ${shown.length}</span><button>Close</button></div>`;
    const source = shown[at].querySelector('img'), image = box.querySelector('img');
    // The panel loads a preview after it shows the card.
    if (source.dataset.shot && !source.src)
      source.addEventListener('load', () => { image.src = source.src; }, {once: true});
    else image.src = source.src || shown[at].href;
    const zoom = box.querySelector('.lbzoom');
    function toggleZoom(){
      zoom.textContent = box.querySelector('.lbimage').classList.toggle('zoom') ? 'Fit' : 'Zoom in';
    }
    // Any other click closes the box.
    const inside = (el, run) => { el.onclick = e => { e.stopPropagation(); run(); }; };
    inside(zoom, toggleZoom);
    inside(image, toggleZoom);
    inside(box.querySelector('.prev'), () => stepShot(-1));
    inside(box.querySelector('.next'), () => stepShot(1));
  }
  return {shotTiles, shotHeading, shotBox};
}
