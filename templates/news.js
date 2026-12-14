(() => {
  const tools = document.querySelector('.news-tools');
  const filters = [...tools.querySelectorAll('[data-filter]')];
  const list = document.querySelector('#posts');
  const rows = [...list.children];
  const empty = document.querySelector('.empty');
  const pages = document.querySelector('.pages');
  const pageSize = 10;

  function render(category, number = 1) {
    const matches = rows.filter(row => category === 'all' || row.dataset.category === category);
    const total = Math.ceil(matches.length / pageSize);
    const current = Math.min(total, Math.max(1, Math.floor(number) || 1)) || 1;
    const visible = matches.slice((current - 1) * pageSize, current * pageSize);
    for (const row of rows) row.hidden = !visible.includes(row);
    for (const button of filters) button.setAttribute('aria-pressed', String(button.dataset.filter === category));
    tools.querySelector('output').textContent = '全' + matches.length + '件';
    empty.hidden = !!matches.length;
    pages.replaceChildren();
    pages.hidden = total <= 1;
    if (total <= 1) return;
    function add(label, target, description) {
      const button = document.createElement('button');
      button.textContent = label;
      button.setAttribute('aria-label', description);
      if (target === current) button.setAttribute('aria-current', 'page');
      button.onclick = () => {
        select(category, target);
        list.focus({preventScroll:true});
        list.scrollIntoView({block:'start'});
      };
      pages.append(button);
    }
    if (current > 1) add('←', current - 1, '前のページ');
    const first = Math.max(1, Math.min(current - 2, total - 4));
    for (let i = first; i <= Math.min(first + 4, total); i++) add(String(i), i, i + 'ページ目');
    if (current < total) add('→', current + 1, '次のページ');
  }

  function select(category, page = 1) {
    render(category, page);
    // Keep the list state on this history entry when a reader opens a public article.
    try {
      history.replaceState({category, page}, '', location.pathname + location.search +
        '#category=' + category + '&page=' + page);
    } catch {
      location.hash = 'category=' + category + '&page=' + page;
    }
  }
  function restore() {
    const params = new URLSearchParams(location.hash.slice(1));
    const saved = history.state || {};
    const category = params.get('category') || saved.category;
    render(filters.some(b => b.dataset.filter === category) ? category : 'all',
      Number(params.get('page') || saved.page));
  }
  filters.forEach(button => button.onclick = () => select(button.dataset.filter));
  empty.querySelector('button').onclick = () => { select('all'); filters[0].focus(); };
  window.addEventListener('hashchange', restore);
  restore();
  tools.hidden = false;
})();
