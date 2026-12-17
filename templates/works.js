(() => {
  const cards = [...document.querySelectorAll('.work-card')];
  const tools = document.querySelector('.work-tools');
  const group = tools.querySelector('div');
  const expand = document.querySelector('#expand');
  const names = {ALL:'すべて', WEB:'ホームページ', DTP:'印刷物', LP:'LP', SNS:'SNS', OTHER:'その他'};
  const categories = new Set(['ALL', ...cards.map(card => card.dataset.category)]);
  const initial = 3;
  const saved = new URLSearchParams(location.hash.slice(1));
  let category = categories.has(saved.get('type')) ? saved.get('type') : 'ALL';
  let expanded = saved.get('more') === '1';
  function remember() {
    try {
      history.replaceState(null, '', '#type=' + category + '&more=' + Number(expanded));
    } catch { /* Local readers can disable the history API. */ }
  }

  function render() {
    const matches = cards.filter(card => category === 'ALL' || card.dataset.category === category);
    for (const button of group.children) {
      button.setAttribute('aria-pressed', String(button.dataset.filter === category));
    }
    tools.querySelector('output').textContent = '全' + matches.length + '件';
    const visible = new Set(expanded ? matches : matches.slice(0, initial));
    cards.forEach(card => { card.hidden = !visible.has(card); });
    expand.hidden = matches.length <= initial;
    expand.setAttribute('aria-expanded', String(expanded));
    expand.textContent = expanded ? '表示を戻す －' : '残り' + (matches.length - visible.size) + '件を表示 ＋';
    return matches;
  }
  for (const key of categories) {
    const button = document.createElement('button');
    button.dataset.filter = key;
    button.textContent = names[key] || key;
    button.setAttribute('aria-controls', 'projects');
    button.addEventListener('click', () => {
      if (key === category) return;
      category = key;
      expanded = false;
      remember();
      render();
    });
    group.append(button);
  }
  expand.addEventListener('click', () => {
    expanded = !expanded;
    remember();
    const matches = render();
    const target = expanded ? matches[initial] : group.querySelector('[aria-pressed=true]');
    (target.querySelector('.work-primary') || target).focus({preventScroll:true});
    target.scrollIntoView({block:'start'});
  });
  render();
  tools.hidden = false;
})();
