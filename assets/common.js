'use strict';

const $ = selector => document.querySelector(selector);
const english = document.documentElement.lang === 'en';
const t = (zh, en) => english ? en : zh;
let toastTimer;

function notify(text) {
  clearTimeout(toastTimer);
  $('#toast').textContent = text;
  $('#toast').hidden = false;
  toastTimer = setTimeout(() => { $('#toast').hidden = true; }, 2300);
}

function read(key) {
  try { return JSON.parse(localStorage.getItem('astra.' + key)); }
  catch { return null; }
}

function write(key, value) {
  try { localStorage.setItem('astra.' + key, JSON.stringify(value)); }
  catch { notify(t('浏览器限制存储，更改仅在本页有效', 'Storage unavailable. Changes last for this page only.')); }
}

const theme = read('theme');
const systemDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
document.documentElement.dataset.theme = ['light', 'dark'].includes(theme) ? theme : (systemDark ? 'dark' : 'light');
$('#theme').onclick = () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  write('theme', root.dataset.theme);
};

// Keep third-party media off the network until a visitor asks for it.
function startPlayer(button, muted = false) {
  const frame = button.closest('.media');
  const video = document.createElement('video');
  video.controls = true;
  video.playsInline = true;
  video.muted = muted;
  video.setAttribute('aria-label', button.textContent);
  const poster = frame.querySelector('img');
  if (poster) video.poster = poster.src;
  const fallback = () => {
    if (!video.isConnected) return;
    video.remove();
    frame.classList.remove('playing');
    const original = frame.parentElement.querySelector('a[href^="https://x.com/"]').cloneNode(false);
    original.textContent = t('播放受限，前往原帖 ↗', 'Video unavailable · Open post ↗');
    original.className = 'play';
    button.replaceWith(original);
  };
  video.onerror = fallback;
  frame.classList.add('playing');
  frame.append(video);
  video.src = button.dataset.src;
  video.play().catch(error => {
    if (error.name !== 'NotAllowedError' && error.name !== 'AbortError') fallback();
  });
  return video;
}

document.addEventListener('click', async event => {
  const play = event.target.closest('button.play');
  if (play) startPlayer(play);
  const button = event.target.closest('.copy, .share');
  if (!button) return;
  const prompt = button.closest('.prompt')?.querySelector('pre');
  const value = prompt ? prompt.textContent : button.dataset.url;
  try {
    await navigator.clipboard.writeText(value);
    button.textContent = t('已复制', 'Copied');
  } catch {
    if (!button.isConnected) return;
    if (!prompt) {
      window.prompt(t('复制作品链接', 'Copy project link'), value);
      return;
    }
    window.getSelection().selectAllChildren(prompt);
    button.textContent = t('已选中，请手动复制', 'Selected. Copy manually.');
  }
});
