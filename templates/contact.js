(() => {
  const button = document.getElementById('copy-address');
  const address = document.getElementById('address');
  const label = button.querySelector('span');
  const initial = label.textContent;
  let timer;
  button.hidden = false;
  button.addEventListener('click', async () => {
    clearTimeout(timer);
    try {
      await navigator.clipboard.writeText(address.textContent);
      label.textContent = 'コピーしました';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(address);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      label.textContent = '選択した文字をコピーしてください';
    }
    timer = setTimeout(() => { label.textContent = initial; }, 4000);
  });
})();
