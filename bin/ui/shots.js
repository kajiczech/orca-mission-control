import { esc } from './markdown.js'

export function createShots({localStorage, shotAttribute}) {
  const SHOTS_CLOSED = new Set(JSON.parse(localStorage.getItem('shotsClosed') || '[]'));
  function shotToggle(d){ d.open ? SHOTS_CLOSED.delete(d.dataset.sk) : SHOTS_CLOSED.add(d.dataset.sk); localStorage.setItem('shotsClosed', JSON.stringify([...SHOTS_CLOSED])); }
  let shotList = [], shotAt = 0;
  function showShot(){
    const a = shotList[shotAt], box = document.getElementById('lightbox');
    box.innerHTML = `<button class="lbnav prev" aria-label="Previous">‹</button><div class="lbimage"><img alt="${esc(a.dataset.cap)}"></div><button class="lbnav next" aria-label="Next">›</button>
      <div class="lbtools"><button class="lbzoom">Zoom in</button><span>${esc(a.dataset.cap)} · ${shotAt + 1} / ${shotList.length}</span><button>Close</button></div>`;
    const source = a.querySelector('img'), target = box.querySelector('img');
    if (source.dataset.shot && !source.src) source.addEventListener('load', () => { target.src = source.src; }, {once:true});
    else target.src = source.src || a.href;
    const zoom = box.querySelector('.lbzoom');
    zoom.onclick = e => {
      e.stopPropagation();
      zoom.textContent = box.querySelector('.lbimage').classList.toggle('zoom') ? 'Fit' : 'Zoom in';
    };
    box.querySelector('img').onclick = e => { e.stopPropagation(); zoom.click(); };
    box.querySelector('.prev').onclick = e => { e.stopPropagation(); stepShot(-1); };
    box.querySelector('.next').onclick = e => { e.stopPropagation(); stepShot(1); };
  }
  function stepShot(n){ shotAt = (shotAt + n + shotList.length) % shotList.length; showShot(); }
  function openShot(a){
    let box = document.getElementById('lightbox');
    if (!box) {
      box = document.createElement('div'); box.id = 'lightbox';
      box.onclick = () => box.classList.remove('on');
      document.addEventListener('keydown', e => {
        if (!box.classList.contains('on')) return;
        if (e.key === 'Escape') box.classList.remove('on');
        else if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); stepShot(1); }
        else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); stepShot(-1); }
      });
      document.body.appendChild(box);
    }
    shotList = [...a.closest('.shots').querySelectorAll('a')];
    shotAt = shotList.indexOf(a);
    showShot();
    box.classList.add('on');
    return false;
  }
  function shotTiles(project, item){
    return (item._shots || []).map(file => {
      const url = '/shot?f=' + encodeURIComponent(`${project.id}/screenshots/${item.Item}/${file}`);
      const caption = esc(file.split('/').pop().replace(/\.\w+$/, '').replace(/^\d+[-_]/, '').replace(/[-_]/g, ' '));
      return `<a href="${url}" data-cap="${caption}"><img loading="lazy" ${shotAttribute}="${url}" alt="${caption}">`
        + `<span>${caption}</span></a>`;
    }).join('');
  }
  function shotHeading(item){
    return ['Screenshots', item._shots.length, item._shot_run && esc(item._shot_run.replace('run-', 'run ')),
      item._shot_pending && 'a new run is being taken'].filter(Boolean).join(' · ');
  }
  return {SHOTS_CLOSED, shotToggle, openShot, shotTiles, shotHeading};
}
