'use strict';

const get = id => document.getElementById(id);
const choices = document.querySelectorAll('[data-scene]');
for (const button of choices) {
  button.addEventListener('click', () => {
    const scene = JSON.parse(button.dataset.scene);
    for (const option of choices) option.setAttribute('aria-pressed', String(option === button));
    for (const name of ['file', 'before', 'after', 'signal', 'test']) get(name).textContent = scene[name];
    get('test').className = scene.failed ? 'fail' : 'pass';
  });
}

for (const button of document.querySelectorAll('button[data-clip]')) {
  const initial = button.textContent;
  let timer;
  button.addEventListener('click', async () => {
    const source = get(button.dataset.clip);
    try {
      await navigator.clipboard.writeText(source.textContent);
      button.textContent = button.dataset.done;
    } catch {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(source);
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = button.dataset.error;
    }
    clearTimeout(timer);
    timer = setTimeout(() => { button.textContent = initial; }, 2500);
  });
}

const outcomes = document.querySelectorAll('[data-outcome]');
for (const button of outcomes) {
  button.addEventListener('click', () => {
    for (const option of outcomes) {
      get(option.dataset.outcome).hidden = option !== button;
      option.setAttribute('aria-pressed', String(option === button));
    }
  });
}

const film = get('film');
if (film) {
  const video = film.querySelector('video');
  get('play').addEventListener('click', event => {
    if (!film.showModal || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    film.showModal();
    video.currentTime = 0;
    video.play().catch(() => { film.querySelector('details').open = true; });
  });
  film.addEventListener('close', () => video.pause());
  film.addEventListener('click', event => { if (event.target === film) film.close(); });
}
const menu = get('languages');
document.addEventListener('click', event => { if (!menu.contains(event.target)) menu.open = false; });
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.open) {
    menu.open = false;
    menu.querySelector('summary').focus();
  }
});
