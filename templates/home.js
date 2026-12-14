const toggle = document.querySelector('.menu-toggle');
const menu = document.getElementById('menu');
function setMenu(open) {
  toggle.setAttribute('aria-expanded', String(open));
  toggle.setAttribute('aria-label', open ? 'メニューを閉じる' : 'メニューを開く');
  menu.classList.toggle('show', open);
}
toggle.addEventListener('click', () => setMenu(!menu.classList.contains('show')));
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && menu.classList.contains('show')) {
    setMenu(false);
    toggle.focus();
  }
});
document.querySelectorAll('[data-show]').forEach(btn => {
  btn.setAttribute('aria-haspopup', 'dialog');
  btn.setAttribute('aria-controls', 'pop-' + btn.dataset.show);
});
document.addEventListener('click', e => {
  if (!toggle.contains(e.target)) setMenu(false);
  const opener = e.target.closest('[data-show]');
  const current = document.querySelector('dialog[open]');
  if (current && (opener || e.target === current || e.target.closest('a'))) current.close();
  if (opener) {
    const dialog = document.getElementById('pop-' + opener.dataset.show);
    dialog.showModal();
    dialog.scrollTop = 0;
  }
});
// Keep the disclosure from covering content after keyboard navigation.
document.addEventListener('focusin', ({target}) => {
  if (!menu.contains(target) && !toggle.contains(target)) setMenu(false);
});
matchMedia('(max-width:960px)').addEventListener('change', () => setMenu(false));
window.addEventListener('pageshow', () => setMenu(false));
