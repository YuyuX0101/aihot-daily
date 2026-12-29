/* The homepage follows Shanghai time. A dated preview is available by explicit URL. */
(() => {
  const calendar = new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit'
  });
  const dateLabel = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai', year: 'numeric', month: 'long', day: 'numeric', weekday: 'long'
  });
  const requested = new URLSearchParams(location.search).get('preview');
  const requestedDate = /^\d{4}-\d{2}-\d{2}$/.test(requested || '') ? new Date(requested + 'T12:00:00+08:00') : null;
  let preview = requestedDate && !Number.isNaN(requestedDate.getTime()) && calendar.format(requestedDate) === requested ? requested : '';
  const pending = {
    daily: '本期暂无 AI 动态。',
    builder: '本期暂无作品记录。',
    deals: '本期暂无优惠记录。'
  };
  let activeDay = '';
  let generation = 0;
  let legacyDates = [];
  let editionDates = [];
  const rendered = new Map();
  const requestCache = new Map();
  const prefetchQueue = new Map();
  let prefetchTimer = 0;
  const {el,link,icon,bookmark,syncButtons} = Daily;
  const calendarPicker = HomeCalendar.create(document.querySelector('[data-home-calendar]'), preview, day => {
    if (day === preview) return;
    preview = day;
    const url = new URL(location.href);
    if (preview) url.searchParams.set('preview', preview);
    else url.searchParams.delete('preview');
    history.replaceState(null, '', url);
    const today = calendar.format(new Date());
    if (preview || editionDates[0]) updateCover(preview || editionDates[0], today);
    load();
  }, queuePrefetch);
  const tabs = [...document.querySelectorAll('[data-channel]')];
  const dock = document.querySelector('.home .section-dock');
  function slide() {
    const active = tabs.find(tab => tab.getAttribute('aria-pressed') === 'true');
    dock.style.setProperty('--slide-x',active.offsetLeft+'px');
    dock.style.setProperty('--slide-w',active.offsetWidth+'px');
    document.body.dataset.channel = active.dataset.channel;
  }
  const tabSize = new ResizeObserver(slide);
  tabs.forEach(tab => tabSize.observe(tab));
  tabSize.observe(dock);
  function select(name) {
    for (const tab of tabs) {
      const active = tab.dataset.channel === name;
      tab.setAttribute('aria-pressed',String(active));
      document.getElementById(tab.dataset.channel).hidden = !active;
    }
    slide();
  }
  for (const tab of tabs) tab.onclick = () => select(tab.dataset.channel);
  const density = document.querySelector('#density');
  density.onclick = () => {
    const compact = document.querySelector('#today').classList.toggle('compact');
    density.setAttribute('aria-pressed',String(compact));
    density.title = compact ? '切换为摘要视图' : '切换为紧凑视图';
    density.setAttribute('aria-label',density.title);
  density.replaceChildren(icon(compact ? 'cards' : 'list'));
  };

  function syncDatePicker(availableDates) {
    editionDates = [...availableDates];
    const dates = [...new Set([...availableDates, ...legacyDates, ...(preview ? [preview] : [])])]
      .filter(day => /^\d{4}-\d{2}-\d{2}$/.test(day)).sort().reverse();
    calendarPicker.setDates(dates);
    calendarPicker.setValue(preview);
    for (const day of availableDates.slice(0, 6)) queuePrefetch(day);
  }

  function sourceInfo(entry) {
    const name = (entry.meta || 'AI 日报').replace(/^X[：:]\s*/, '').replace(/[（(].*$/, '').split('：')[0].trim();
    const badge = el('span','publisher');
    if (name === 'TechCrunch') badge.append(el('b','tc','TC'));
    else if (name === 'Hacker News') badge.append(el('b','hn','Y'));
    else if (/^X[：:]|^@/.test(entry.meta)) badge.append(icon('x'));
    else badge.append(el('b','letter',name.charAt(0)));
    badge.append(name);
    return badge;
  }

  // Keep browsing in place. Source links and bookmarks on the cards stay independent.
  const reader = el('dialog','reader');
  reader.id = 'reader';
  reader.setAttribute('aria-labelledby','reader-title');
  const top = el('header','');
  const position = el('span','reader-position');
  const dismiss = el('button','');
  dismiss.setAttribute('aria-label','关闭阅读');
  dismiss.append(icon('close'));
  dismiss.onclick = () => reader.close();
  const body = el('div','reader-body');
  body.setAttribute('aria-live','polite');
  const nav = el('footer','reader-nav');
  const prev = el('button','','上一篇');
  const next = el('button','','下一篇');
  prev.prepend(icon('right'));
  next.append(icon('right'));
  const actions = el('div','story-foot');
  top.append(position,dismiss);
  nav.append(prev,next);
  reader.append(top,body,actions,nav);
  document.body.append(reader);
  let group, current, day;
  function showStory(index) {
    if (index < 0 || index >= group.length) return;
    const entry = group[index];
    const title = el('h2','',entry.title);
    title.id = 'reader-title';
    position.textContent = (entry.day || day)+'　·　'+(index+1)+' / '+group.length;
    const source = sourceInfo(entry);
    source.append(el('span','topic',entry.topic || '历史日报'));
    const copy = el('p','',entry.summary || '这条动态只有链接，可以前往原帖阅读。');
    const text = el('div','reader-text');
    text.append(source,title,copy);
    body.replaceChildren(text);
    body.scrollTop = 0;
    actions.replaceChildren(...sourceLinks(entry),bookmark({title:entry.title,url:entry.href,day:entry.day || day,meta:entry.meta}));
    syncButtons();
    prev.disabled = index === 0;
    next.disabled = index === group.length-1;
    if (reader.open && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      text.animate([{transform:'translateX('+(index > current ? 24 : -24)+'px)',opacity:0},{transform:'none',opacity:1}], {duration:260,easing:'ease-out'});
    }
    current = index;
  }
  prev.onclick = () => showStory(current-1);
  next.onclick = () => showStory(current+1);
  reader.onkeydown = event => {
    if (event.key === 'ArrowLeft') prev.click();
    if (event.key === 'ArrowRight') next.click();
  };
  reader.onclick = e => {
    if (e.target !== reader) return;
    const rect = reader.getBoundingClientRect();
    if (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom) reader.close();
  };
  let touch;
  body.addEventListener('touchstart', e => {touch = e.touches.length === 1 ? e.touches[0] : null;},{passive:true});
  body.addEventListener('touchend', e => {
    if (!touch || window.getSelection().toString()) return;
    const dx = e.changedTouches[0].clientX - touch.clientX;
    const dy = e.changedTouches[0].clientY - touch.clientY;
    if (Math.abs(dx)>60 && Math.abs(dx)>Math.abs(dy)*2) showStory(current+(dx<0?1:-1));
    touch = null;
  });
  reader.onclose = () => { group = null; };
  function sourceLinks(entry) {
    const links = [];
    if (entry.sourceLabel === '作者原帖' && entry.href !== entry.sourceHref) {
      links.push(link(entry.href,'entry-source','打开作品'));
    }
    links.push(link(entry.sourceHref || entry.href, 'entry-source',entry.sourceLabel || '查看日报'));
    for (const a of links) a.append(icon('arrow'));
    return links;
  }

  function present(channel, entries, message, context = '') {
    const signature = JSON.stringify([entries, message, context, activeDay]);
    if (rendered.get(channel) === signature) return;
    rendered.set(channel, signature);
    const panel = document.getElementById(channel);
    const output = panel.querySelector('.channel-content');
    document.querySelector('[data-channel="'+channel+'"] small').textContent = entries.length;
    output.replaceChildren();
    if (context) output.append(el('small','context',context));
    if (!entries.length) {
      output.append(el('p','empty-message',message));
      return;
    }
    // A link-only share has no headline. Keep it accessible after the written reports.
    entries.sort((a,b) => Number(a.share || false) - Number(b.share || false));
    let index = 0;
    for (const entry of entries) {
      const ordinal = index++;
      const article = el('article','story');
      const head = el('header','story-head');
      head.append(sourceInfo(entry),el('span','topic', entry.topic || '历史日报'));
      head.append(bookmark({title:entry.title,url:entry.href,meta:entry.meta,day:entry.day || activeDay}));
      const title = el('button','headline',entry.title);
      title.setAttribute('aria-haspopup','dialog');
      article.onclick = event => {
        if (event.target.closest('a,.bookmark') || window.getSelection().toString()) return;
        group = entries;
        day = activeDay;
        showStory(ordinal);
        title.focus({preventScroll:true});
        reader.showModal();
      };
      article.append(head, title);
      if (entry.summary && entry.summary !== entry.title) article.append(el('p','summary',entry.summary));
      const foot = el('footer','story-foot');
      const read = el('span','read-cue','专注阅读');
      read.append(icon('right'));
      foot.append(...sourceLinks(entry),read);
      article.append(foot);
      output.append(article);
    }
    syncButtons();
  }

  function arrange(results) {
    const stats = document.querySelector('.stats');
    const signature = results.map(result => result.entries.length).join(',');
    if (stats.dataset.counts === signature) return;
    stats.dataset.counts = signature;
    stats.replaceChildren();
    for (const [i, {key, entries}] of results.entries()) {
      const stat = el('button','');
      stat.append(el('strong','',entries.length), ['条热点','个作品','个优惠'][i]);
      stat.onclick = () => select(key);
      stats.append(stat);
    }
  }

  async function get(path, type = 'json', fresh = false) {
    const key = type + ':' + path;
    if (!fresh && requestCache.has(key)) return requestCache.get(key);
    const request = fetch(path, {cache: fresh ? 'no-store' : 'default'}).then(response => {
      if (!response.ok) throw new Error('Publication unavailable');
      return type === 'json' ? response.json() : response.text();
    });
    requestCache.set(key, request);
    try {
      return await request;
    } catch (error) {
      requestCache.delete(key);
      throw error;
    }
  }

  function queuePrefetch(day) {
    const edition = editionDates.includes(day);
    const legacy = legacyDates.includes(day);
    if (!edition && !legacy) return;
    const path = edition ? 'data/editions/' + day + '.json' : day + '.html';
    const type = edition ? 'json' : 'text';
    if (requestCache.has(type + ':' + path) || prefetchQueue.has(path)) return;
    prefetchQueue.set(path, {path, type});
    if (!prefetchTimer) prefetchTimer = setTimeout(prefetchNext, 120);
  }

  async function prefetchNext() {
    prefetchTimer = 0;
    const job = prefetchQueue.values().next().value;
    if (!job) return;
    prefetchQueue.delete(job.path);
    try { await get(job.path, job.type); } catch {}
    if (prefetchQueue.size) prefetchTimer = setTimeout(prefetchNext, 50);
  }

  function updateCover(day, today) {
    const label = document.getElementById('business-day');
    label.dateTime = day;
    const date = new Date(day + 'T12:00:00+08:00');
    label.replaceChildren(icon('calendar'), dateLabel.format(date).replace('日星','日　星'));
    tabs[0].querySelector('.tab-label').textContent = day === today ? '今日热点' : '本期热点';
    document.getElementById('today').setAttribute('aria-label', day + ' 统一期次');
    document.getElementById('cover-title').firstChild.data = day === today ? '今日 ' : (preview ? '当日 ' : '最新 ');
  }

  async function load(fresh = false) {
    const now = new Date();
    const today = calendar.format(now);
    let day = preview || today;
    let availableDates = [];
    const revision = ++generation;
    document.getElementById('today').setAttribute('aria-busy', 'true');
    const [unified, archive] = await Promise.allSettled([
      get('data/editions_index.json', 'json', fresh).then(dates => {
        availableDates = dates;
        if (dates.includes(day)) return get('data/editions/' + day + '.json', 'json', fresh && day === dates[0]);
        if (!preview) {
          if (!dates[0] || dates[0] > day) return null;
          return get('data/editions/' + dates[0] + '.json', 'json', fresh);
        }
        return get('data/previews/' + day + '-daily.json', 'json', fresh).then(feed => {
          if (feed.edition_date !== day || feed.channel !== 'daily') throw new Error('Preview date mismatch');
          return {edition_date: day, channels: {daily: feed}, previewFeed: true};
        });
      }),
      get('days.json', 'json', fresh).then(days => {
        legacyDates = days;
        return days.includes(day);
      })
    ]);
    if (generation !== revision) return;
    syncDatePicker(availableDates);
    const issue = unified.value;
    if (!preview && !archive.value && issue && issue.edition_date === availableDates[0]) day = issue.edition_date;
    if (activeDay !== day || activeDay !== today) {
      activeDay = day;
      updateCover(day, today);
    }
    const channels = issue && issue.edition_date === day ? issue.channels : {};
    let recentIssue = null;
    const recentDay = availableDates[0] || '';
    const needsRecent = !preview && ['builder', 'deals'].some(key => !(channels[key]?.items || []).length);
    if (needsRecent && recentDay && recentDay !== day) {
      try {
        recentIssue = await get('data/editions/' + recentDay + '.json', 'json', fresh);
      } catch {}
    }
    if (generation !== revision) return;
    const results = [];
    for (const key of Object.keys(pending)) {
      let group = channels[key];
      let entryDay = day;
      let context = '';
      if (key !== 'daily' && !(group?.items || []).length) {
        const recentGroup = recentIssue?.channels?.[key];
        if ((recentGroup?.items || []).length) {
          group = recentGroup;
          entryDay = recentDay;
          context = '最近 ' + recentGroup.items.length + ' 条 · ' + recentDay;
        }
      }
      const entries = (group?.items || []).map(item => {
        let href = item.playable_url || item.source_url;
        let sourceHref = key === 'daily' ? (item.playable_url || item.source_url) : item.source_url;
        let sourceLabel = key === 'builder' ? '作者原帖' : (item.playable_url ? '原始来源' : 'AIHOT 条目');
        if (key === 'deals') sourceLabel = '查看来源';
        if (entryDay === day && issue?.previewFeed) {
          const source = /^https:\/\/aihot\.news\/items\/[a-zA-Z0-9_-]+$/.test(item.source_url);
          href = source ? item.source_url : 'https://aihot.news/daily/' + day;
          sourceHref = href;
          sourceLabel = 'AIHOT 条目';
        }
        if (key === 'daily') {
          const share = /^https?:/.test(item.title);
          const author = item.title.match(/^https:\/\/(?:www[.])?x[.]com\/(\w+)\/status\//)?.[1];
          const shareTitle = author ? '分享了 ' + author + ' 的一条动态' : '查看来源分享的链接';
          return {
            share,
            title: share ? shareTitle : item.title,
            summary: share ? '' : (item.summary || '').replace(/^【[^】]+】\s*/, ''),
            topic: item.notes?.match(/上游栏目：([^；]+)/)?.[1] || '行业动态',
            meta: item.author || 'AIHOT',
            href,
            sourceHref,
            sourceLabel
          };
        }
        let title = item.title;
        let summary = (item.summary || item.author_claim || item.notes || '').replace(/^【速报转载 · 未独立核验 · 未实测】\s*/, '');
        if (key === 'builder' && item.title.includes('：')) {
          const [name, ...rest] = item.title.split('：');
          const tagline = rest.join('：').trim();
          if (name.trim() && tagline) {
            title = name.trim();
            if (!summary || summary === item.title) summary = tagline;
          }
        }
        return {
          title,
          summary,
          meta: item.author || 'AI 日报', day: entryDay, topic: key === 'builder' ? 'AI Builder' : '羊毛雷达',
          href,
          sourceHref,
          sourceLabel
        };
      });
      if (key === 'daily' && !entries.length && archive.value) {
        try {
          const html = await get(day + '.html', 'text', fresh && !preview);
          if (generation !== revision) return;
          const doc = new DOMParser().parseFromString(html, 'text/html');
          const articles = doc.querySelectorAll('article.item');
          for (const item of articles) {
            const title = item.querySelector('.item-title')?.textContent;
            if (title) entries.push({title, meta: 'AIHOT 转载', href: day + '.html'});
          }
          if (!entries.length) entries.push({title: 'AI 日报 · 历史日报', summary: day, href: day + '.html'});
        } catch {
          if (generation !== revision) return;
          entries.push({title: 'AI 日报 · 历史日报', summary: '预览暂时无法加载。', href: day + '.html'});
        }
      }
      const failed = (unified.status === 'rejected' && !archive.value) || (key === 'daily' && archive.status === 'rejected');
      results.push({key, entries, context, message: group?.meta?.empty_message ||
        (failed ? '暂时无法读取当日内容，请稍后刷新。' : pending[key])});
    }
    for (const result of results) present(result.key, result.entries, result.message, result.context);
    arrange(results);
    document.getElementById('today').setAttribute('aria-busy', 'false');
  }
  load();
  setInterval(() => { if (!document.hidden) load(true); }, 60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) load(true); });
})();
