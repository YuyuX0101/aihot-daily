(() => {
  const {root,el,icon,link,bookmark,syncButtons} = Daily;
  const rail = document.querySelector('#voices').classList.contains('rail');
  const people = document.querySelector('#people');
  const posts = document.querySelector('#posts');
  const status = document.querySelector('#sync-state');
  const refresh = document.querySelector('#refresh');
  const format = new Intl.DateTimeFormat('zh-CN', {
    timeZone:'Asia/Shanghai', month:'2-digit', day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'
  });
  let selected = rail ? '' : new URLSearchParams(location.search).get('user') || '';
  let data;
  let signature;
  function avatar(handle) {
    const image = el('img','avatar');
    image.src = root + 'assets/people/' + handle + '.webp';
    image.alt = '';
    image.width = image.height = rail ? 40 : 44;
    return image;
  }
  function filters() {
    people.replaceChildren();
    for (const [handle,name] of Object.entries({'':'全部',...data.people})) {
      const button = el('button','', name);
      button.dataset.handle = handle;
      if (handle) button.prepend(avatar(handle));
      button.onclick = () => {
        selected = handle;
        const url = new URL(location.href);
        if (handle) url.searchParams.set('user',handle);
        else url.searchParams.delete('user');
        history.replaceState(null,'',url);
        render();
      };
      people.append(button);
    }
  }
  function render() {
    for (const button of people.children) button.setAttribute('aria-pressed',String(button.dataset.handle === selected));
    posts.replaceChildren();
    const all = data.posts.filter(p => !selected || p.handle === selected);
    for (const post of rail ? all.slice(0,5) : all) {
      const {handle,id,published_at:stamp,summary,text} = post;
      const url = 'https://x.com/' + handle + '/status/' + id;
      const name = data.people[handle];
      const article = el('article','post');
      const profile = link('https://x.com/'+handle,'profile','');
      profile.setAttribute('aria-label',name + ' 的 X 主页');
      profile.append(avatar(handle));
      const body = el('div','post-body');
      const header = el('header','');
      const author = link(root+'voices/index.html?user='+handle,'person',name);
      const time = el('time','', format.format(new Date(stamp)));
      time.dateTime = stamp;
      time.title = '北京时间';
      header.append(author,el('small','handle','@'+handle),time);
      const content = summary || text;
      const brief = content.match(/^.{16,116}?[。！？]/u)?.[0] || (content.length > 116 ? [...content].slice(0,110).join('').replace(/[，；：][^，；：]{0,40}$/, '') + '…' : content);
      const message = link(url,'post-text',rail ? brief : content);
      message.title = '在 X 查看原帖';
      body.append(header,message);
      const footer = el('footer','');
      const original = link(url,'entry-source','原帖');
      original.append(icon('arrow'));
      footer.append(el('small','',summary ? '中文摘要' : '原文'),original);
      if (!rail) {
        if (summary && (text || post.archive_claim)) {
          const details = el('details','');
          details.append(el('summary','',text ? '展开原文' : '查看归档摘录'),el('p','',text || post.archive_claim));
          body.append(details);
        }
        footer.append(bookmark({title:content,day:Daily.beijing.format(new Date(stamp)),url,meta:name}));
      }
      body.append(footer);
      article.append(profile,body);
      posts.append(article);
    }
    if (!all.length) {
      posts.append(el('p','empty-message','暂未收录' + (data.people[selected] || '') + '的动态。'));
      if (selected) posts.append(link('https://x.com/'+selected,'entry-source','访问 @'+selected+' ↗'));
    }
    syncButtons();
  }
  async function load(manual = false) {
    if (refresh.disabled) return;
    refresh.disabled = true;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(),12000);
    try {
      const r = await fetch(root+'data/voices.json',{cache:'no-store',signal:controller.signal});
      if (!r.ok) throw Error();
      const next = await r.json();
      const sig = JSON.stringify([next.people,next.posts]);
      if (sig !== signature) {
        if (selected && !Object.hasOwn(next.people,selected)) selected = '';
        if (!rail && JSON.stringify(data?.people) !== JSON.stringify(next.people)) {
          data = next;
          filters();
        }
        data = next;
        render();
        signature = sig;
      }
      const checked = next.checked_at ? (next.source === 'api' ? 'X API' : 'Grok Bot') + ' · 上次同步 ' +
        format.format(new Date(next.checked_at)) : '来自日报归档';
      status.textContent = (manual ? '已检查更新 · ' : '') + checked + ' · 北京时间';
    } catch {
      if (!data) posts.textContent = '暂时无法读取动态。';
      status.textContent = '检查失败，稍后将自动重试。';
    } finally {
      refresh.disabled = false;
      clearTimeout(timer);
    }
  }
  refresh.onclick = () => load(true);
  load();
  setInterval(() => { if (!document.hidden) load(); },60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) load(); });
})();
