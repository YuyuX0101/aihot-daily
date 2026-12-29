(() => {
  const dayPattern = /^\d{4}-\d{2}-\d{2}$/;
  const today = new Intl.DateTimeFormat('sv-SE', {
    timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit'
  }).format(new Date());
  const pad = value => String(value).padStart(2, '0');
  const stamp = (year, month, day) => year + '-' + pad(month + 1) + '-' + pad(day);
  const parts = day => {
    const [year, month] = day.slice(0, 7).split('-').map(Number);
    return [year, month - 1];
  };

  function create(root, initialValue, onChange, onPrefetch = () => {}) {
    if (!root) return {setDates() {}, setValue() {}, close() {}};
    const trigger = root.querySelector('[data-calendar-trigger]');
    const valueLabel = root.querySelector('[data-calendar-value]');
    const panel = root.querySelector('.home-calendar-panel');
    const previous = root.querySelector('[data-calendar-prev]');
    const next = root.querySelector('[data-calendar-next]');
    const monthLabel = root.querySelector('[data-calendar-month]');
    const grid = root.querySelector('[data-calendar-grid]');
    const latest = root.querySelector('[data-calendar-latest]');
    let dates = [];
    let available = new Set();
    let value = initialValue;
    let cursor = null;

    function setValue(nextValue) {
      value = nextValue;
      valueLabel.textContent = value || '最新一期';
      latest.setAttribute('aria-pressed', String(!value));
      if (!panel.hidden) render();
    }

    function setDates(nextDates) {
      dates = [...new Set(nextDates.filter(day => dayPattern.test(day)))].sort();
      available = new Set(dates);
      trigger.disabled = !dates.length;
      if (cursor && dates.length && (stamp(cursor[0], cursor[1], 1) < dates[0] || stamp(cursor[0], cursor[1], 1) > dates.at(-1))) {
        cursor = null;
      }
      if (!panel.hidden) {
        if (!cursor) cursor = parts(value || dates.at(-1));
        render();
      }
    }

    function render() {
      if (!cursor || !dates.length) return;
      const [year, month] = cursor;
      const monthKey = stamp(year, month, 1).slice(0, 7);
      monthLabel.textContent = year + '年' + (month + 1) + '月';
      previous.disabled = monthKey <= dates[0].slice(0, 7);
      next.disabled = monthKey >= dates.at(-1).slice(0, 7);
      grid.replaceChildren();
      const offset = (new Date(Date.UTC(year, month, 1)).getUTCDay() + 6) % 7;
      const count = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
      for (let index = 0; index < offset; index++) {
        const blank = document.createElement('span');
        blank.className = 'home-calendar-blank';
        blank.setAttribute('aria-hidden', 'true');
        grid.append(blank);
      }
      for (let day = 1; day <= count; day++) {
        const date = stamp(year, month, day);
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'home-calendar-day';
        button.textContent = day;
        button.dataset.date = date;
        button.disabled = !available.has(date);
        button.setAttribute('aria-label', date + (button.disabled ? '，无发布内容' : ''));
        button.setAttribute('aria-pressed', String(value ? value === date : date === dates.at(-1)));
        if (date === today) button.classList.add('is-today');
        if (available.has(date)) onPrefetch(date);
        button.addEventListener('click', () => choose(date));
        grid.append(button);
      }
    }

    function position() {
      const rect = trigger.getBoundingClientRect();
      const rootRect = root.getBoundingClientRect();
      const width = Math.min(304, innerWidth - 24);
      const centered = rect.left + rect.width / 2 - width / 2;
      const left = Math.max(12, Math.min(centered, innerWidth - width - 12));
      panel.style.width = width + 'px';
      panel.style.left = (left - rootRect.left) + 'px';
      panel.style.right = 'auto';
      const below = innerHeight - rect.bottom;
      const above = below < 390 && rect.top > below;
      panel.classList.toggle('above', above);
      const space = (above ? rect.top : below) - 16;
      panel.style.maxHeight = Math.min(430, Math.max(180, space)) + 'px';
    }

    function open() {
      if (trigger.disabled) return;
      cursor = parts(value || dates.at(-1));
      render();
      panel.hidden = false;
      trigger.setAttribute('aria-expanded', 'true');
      position();
      (grid.querySelector('[aria-pressed="true"]') || latest).focus({preventScroll:true});
    }

    function close(returnFocus = false) {
      panel.hidden = true;
      trigger.setAttribute('aria-expanded', 'false');
      if (returnFocus) trigger.focus({preventScroll:true});
    }

    function choose(date) {
      setValue(date);
      close(true);
      onChange(date);
    }

    function shiftFocus(delta) {
      const current = document.activeElement.dataset.date;
      if (!current) return;
      const step = delta > 0 ? 1 : -1;
      let time = Date.parse(current + 'T00:00:00Z') + delta * 86400000;
      while (time >= Date.parse(dates[0] + 'T00:00:00Z') && time <= Date.parse(dates.at(-1) + 'T00:00:00Z')) {
        const date = new Date(time).toISOString().slice(0, 10);
        if (available.has(date)) {
          cursor = parts(date);
          render();
          grid.querySelector('[data-date="' + date + '"]')?.focus({preventScroll:true});
          return;
        }
        time += step * 86400000;
      }
    }

    trigger.addEventListener('click', () => panel.hidden ? open() : close());
    trigger.addEventListener('keydown', event => {
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        open();
      }
    });
    previous.addEventListener('click', () => {
      cursor[1]--;
      if (cursor[1] < 0) { cursor[0]--; cursor[1] = 11; }
      render();
    });
    next.addEventListener('click', () => {
      cursor[1]++;
      if (cursor[1] > 11) { cursor[0]++; cursor[1] = 0; }
      render();
    });
    latest.addEventListener('click', () => choose(''));
    grid.addEventListener('keydown', event => {
      const delta = {ArrowLeft:-1, ArrowRight:1, ArrowUp:-7, ArrowDown:7}[event.key];
      if (delta) {
        event.preventDefault();
        shiftFocus(delta);
      }
    });
    document.addEventListener('click', event => {
      if (!panel.hidden && !root.contains(event.target)) close();
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !panel.hidden) {
        event.preventDefault();
        close(true);
      }
    });
    window.addEventListener('resize', () => { if (!panel.hidden) position(); });
    window.addEventListener('scroll', () => { if (!panel.hidden) position(); }, {passive:true});
    setValue(value);
    return {setDates, setValue, close};
  }

  window.HomeCalendar = {create};
})();
