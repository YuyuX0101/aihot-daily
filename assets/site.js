/* Shared controls on generated pages. */
const Daily = (() => {
  const root = document.body.dataset.root;
  const paths = {
    calendar:'M6 5H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2M7 2v6m10-6v6M7 5h10M2 11h20',
    search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6',
    bookmark:'M5 5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16l-7-4-7 4Z',
    arrow:'M5 19 19 5M6 5h13v13',right:'m9 6 6 6-6 6',close:'m6 6 12 12M6 18 18 6',
    list:'M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5',
    cards:'M3 3h18v7H3ZM3 14h18v7H3Z',
    refresh:'M21 4v6h-6M3 20v-6h6M3 9a9 9 0 0 1 17-1l1 2M3 14l1 2a9 9 0 0 0 17-1',
    x:'M2 2h6.1L22 22h-6.1ZM5 3.6l11.7 16.8H19L7.3 3.6ZM2 22l8.3-9.6 1 1.4L4.2 22ZM12.6 10 19.6 2h2.2l-8.2 9.4Z'
  };
  function icon(name) {
    if (['flame','box','gift'].includes(name)) {
      const glyph = el('span','icon glyph glyph-' + name);
      glyph.setAttribute('aria-hidden','true');
      return glyph;
    }
    const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 24 24');
    svg.setAttribute('aria-hidden','true');
    svg.classList.add('icon', 'icon-' + name);
    const path = document.createElementNS(svg.namespaceURI,'path');
    path.setAttribute('d',paths[name]);
    svg.append(path);
    return svg;
  }
  function el(tag, cls, text='') {
    const node = document.createElement(tag);
    node.className = cls;
    node.textContent = text;
    return node;
  }
  function link(url, cls, title) {
    const node = el('a',cls,title);
    if (/^https:\/\//i.test(url)) {
      node.target = '_blank';
      node.rel = 'noopener noreferrer';
      node.href = url;
    } else if (/^(?:\.\.\/)?(daily|builder|deals|voices)\/index\.html|^\d{4}-\d\d-\d\d\.html$/.test(url)) {
      node.href = url;
    }
    return node;
  }
  document.querySelectorAll('[data-icon]').forEach(n => n.prepend(icon(n.dataset.icon)));
  const dialog = document.querySelector('#library');
  const results = dialog.querySelector('.matches');
  const field = dialog.querySelector('input');
  const key = 'ai-daily-saved';
  let saved = [];
  try { saved = JSON.parse(localStorage.getItem(key)) || []; } catch {}
  if (!Array.isArray(saved)) saved = [];
  const savedIndex = url => saved.findIndex(item => item.url === url);
  function syncButtons() {
    document.querySelectorAll('[data-save]').forEach(button => {
      const active = savedIndex(button.dataset.save) !== -1;
      button.setAttribute('aria-pressed', String(active));
      button.title = active ? '取消收藏' : '收藏';
      button.setAttribute('aria-label', button.title);
    });
  }
  function bookmark(item) {
    const button = el('button','bookmark');
    button.append(icon('bookmark'));
    button.dataset.save = item.url;
    button.onclick = () => {
      const i = savedIndex(item.url);
      if (i < 0) saved.unshift(item);
      else saved.splice(i, 1);
      try { localStorage.setItem(key,JSON.stringify(saved)); } catch { button.title = '仅本次浏览有效'; }
      if (dialog.open) render();
      syncButtons();
    };
    return button;
  }
  const beijing = new Intl.DateTimeFormat('sv-SE', {timeZone:'Asia/Shanghai'});
  let index;
  async function collect() {
    const rows = [];
    await Promise.all(['daily','builder','deals','voices'].map(async channel => {
      const response = await fetch(root + (channel === 'voices' ? 'data/voices.json' : channel + '/index.html'));
      if (!response.ok) throw Error();
      if (channel === 'voices') {
        const data = await response.json();
        for (const p of data.posts) rows.push({
          title: p.summary || p.text, meta: data.people[p.handle] + ' @' + p.handle,
          url:'https://x.com/'+p.handle+'/status/'+p.id, day:beijing.format(new Date(p.published_at)), body:p.text
        });
        return;
      }
      const doc = new DOMParser().parseFromString(await response.text(),'text/html');
      for (const article of doc.querySelectorAll('[data-date-panel] article')) {
        const day = article.closest('[data-date-panel]').dataset.datePanel;
        const url = article.querySelector('a')?.getAttribute('href');
        const title = article.querySelector('h3')?.textContent;
        if (url && title) rows.push({url,title,day,meta: {daily:'热点日报',builder:'AI Builder',deals:'羊毛雷达'}[channel],body:article.textContent});
      }
    }));
    return rows.sort((a,b) => b.day.localeCompare(a.day));
  }
  function render() {
    const q = field.value.trim().toLowerCase();
    const rows = field.hidden ? saved : (index || []).filter(r => [r.title,r.meta,r.day,r.body].join(' ').toLowerCase().includes(q));
    results.replaceChildren();
    if (!rows.length) results.append(el('p','empty',field.hidden ? '还没有收藏，点文章上的书签即可保存。' : '没有匹配的内容，试试其他关键词。'));
    const seen = new Set();
    for (const {title,url,day,meta} of rows) {
      if (seen.has(url)) continue;
      seen.add(url);
      const row = el('div','result');
      const a = link(url,'',title);
      a.prepend(el('small','',day + ' · ' + meta));
      row.append(a,bookmark({title,url,day,meta}));
      results.append(row);
    }
    syncButtons();
  }
  async function openLibrary(onlySaved) {
    dialog.querySelector('h2').textContent = onlySaved ? '我的收藏' : '站内搜索';
    field.hidden = onlySaved;
    field.value = '';
    dialog.showModal();
    if (!onlySaved) field.focus();
    if (!onlySaved && !index) {
      results.textContent = '正在载入归档…';
      try { index = await collect(); }
      catch { results.textContent = '归档读取失败，请稍后重试。'; return; }
    }
    render();
  }
  document.querySelector('.saved-launch').onclick = () => openLibrary(true);
  document.querySelector('.search-launch').onclick = () => openLibrary(false);
  document.addEventListener('keydown',event => {
    if (document.querySelector('#reader[open]')) return;
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      openLibrary(false);
    }
  });
  dialog.querySelector('header button').onclick = () => dialog.close();
  dialog.onclick = event => {
    if (event.target !== dialog) return;
    const {left,right,top,bottom} = dialog.getBoundingClientRect();
    if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) dialog.close();
  };
  field.oninput = render;
  dialog.onkeydown = event => {
    if (event.key === 'Enter' && event.target === field) results.querySelector('a')?.click();
    if (!['ArrowDown','ArrowUp'].includes(event.key)) return;
    const targets = [...dialog.querySelectorAll('input:not([hidden]), .matches a')];
    const next = targets.indexOf(event.target) + (event.key === 'ArrowDown' ? 1 : -1);
    if (targets[next]) { event.preventDefault(); targets[next].focus(); }
  };
  return {root,el,icon,link,bookmark,syncButtons,beijing};
})();

// Use one delegated pointer handler for the home feed and all archive panels.
(() => {
  const enabled = matchMedia('(hover:hover) and (pointer:fine) and (prefers-reduced-motion:no-preference)');
  const layer = document.createElement('div');
  layer.className = 'atmosphere';
  layer.setAttribute('aria-hidden','true');
  document.body.prepend(layer);
  let current, request = 0, x, y;
  function reset() {
    current?.classList.remove('lit');
    current = null;
  }
  function update() {
    request = 0;
    if (!enabled.matches) return;
    layer.style.transform = 'translate3d('+((.5-x/innerWidth)*24)+'px,'+((.5-y/innerHeight)*16)+'px,0)';
    if (!current) return;
    const bounds = current.getBoundingClientRect();
    const px = (x-bounds.left)/bounds.width;
    const py = (y-bounds.top)/bounds.height;
    current.style.setProperty('--lx', (px*100)+'%');
    current.style.setProperty('--ly', (py*100)+'%');
    current.style.setProperty('--tilt-x', ((.5-py)*3.6)+'deg');
    current.style.setProperty('--tilt-y', ((px-.5)*2.4)+'deg');
    current.classList.add('lit');
  }
  document.addEventListener('pointermove', event => {
    if (!enabled.matches || event.pointerType==='touch') return;
    const card = event.target.closest('.story,.project,.page .item,.desk-entry,.rail,.timeline .post');
    if (card !== current) reset();
    current = card;
    x = event.clientX;
    y = event.clientY;
    if (!request) request = requestAnimationFrame(update);
  },{passive:true});
  document.documentElement.addEventListener('pointerleave',reset);
  document.addEventListener('scroll',reset,{passive:true});
  enabled.addEventListener('change',reset);
})();
