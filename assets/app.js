'use strict';

const cards = [...document.querySelectorAll('#grid .card')];
const tabs = [...document.querySelectorAll('.tabs button')];
const resources = [...document.querySelectorAll('[data-resource]')];
const query = $('#q');
const order = $('#sort');
const dialog = $('dialog');
let category = tabs[0];
let onlySaved = false;
let resource = '';
const knownIds = new Set(cards.map(card => card.dataset.time));
function readBookmarks() {
  const ids = read('saved');
  return new Set(Array.isArray(ids) ? ids.filter(id => knownIds.has(id)) : []);
}

let saved = readBookmarks();
const model = $('#model');
const comparisons = new Map(cards.map(card => [card, [...card.querySelector('template').content
  .querySelectorAll('[data-model]')].map(th => th.textContent)]));
const terms = new Map(cards.map(c => [c, c.dataset.text.toLowerCase()]));

function mark(card) {
  const selected = saved.has(card.dataset.time);
  const button = card.querySelector('.save');
  button.setAttribute('aria-pressed', selected);
  button.title = selected ? t('取消收藏', 'Remove bookmark') : t('收藏', 'Save');
}

function apply() {
  stopPreview();
  const comparing = category.dataset.slug === 'compare';
  $('#model-filter').hidden = !comparing;
  if (!comparing) model.value = '';
  if (pairing && resource !== 'video') setPairing(false);
  const search = query.value.trim().toLowerCase();
  const mode = order.value;
  const grid = $('#grid');
  const toolbar = $('.toolbar');
  const scrolled = grid.getBoundingClientRect().top < toolbar.offsetHeight;
  const visible = [];
  for (const card of cards) {
    const match = (category === tabs[0] || category.dataset.cat === card.dataset.cat)
      && (!resource || card.dataset.resources.split(' ').includes(resource))
      && (!model.value || comparisons.get(card).includes(model.value))
      && (!onlySaved || saved.has(card.dataset.time)) && terms.get(card).includes(search);
    card.hidden = !match;
    if (match) {
      const stamp = card.querySelector('time');
      const added = mode === 'added';
      const date = added ? card.dataset.added : stamp.dataset.posted;
      stamp.dateTime = date;
      stamp.textContent = (added ? t('收录 ', 'Added ') : '') + date.slice(0, 10);
      stamp.title = added ? stamp.textContent : stamp.dataset.title;
      visible.push(card);
    }
  }
  visible.sort((a, b) => {
    // Snowflake IDs exceed JavaScript's safe integer range. Compare fixed-width strings.
    const latest = b.dataset.time.localeCompare(a.dataset.time);
    if (mode === 'time') return latest;
    if (mode === 'added') return b.dataset.added.localeCompare(a.dataset.added) || latest;
    return Number(b.dataset[mode]) - Number(a.dataset[mode]);
  });
  for (const card of visible) grid.appendChild(card);
  if (firstPick?.hidden) setPairing(true);
  if (scrolled) window.scrollBy(0, toolbar.getBoundingClientRect().top === 0
    ? $('.results').getBoundingClientRect().top - toolbar.offsetHeight - 12 : 0);
  tabs.forEach(tab => tab.setAttribute('aria-pressed', tab === category));
  resources.forEach(button => button.setAttribute('aria-pressed', button.dataset.resource === resource));
  $('#saved').setAttribute('aria-pressed', onlySaved);
  $('#count').textContent = saved.size;
  $('#status').textContent = visible.length + t(' 件作品', visible.length === 1 ? ' project' : ' projects');
  $('#reset').hidden = !search && !resource && !onlySaved && category === tabs[0] && mode === 'likes';
  $('#empty').hidden = visible.length !== 0;
  $('#empty').textContent = onlySaved && !saved.size
    ? t('还没有收藏。点击封面上的书签即可保存。', 'Select the bookmark on a cover to save a project.')
    : t('没有符合条件的作品。', 'No matching projects.');

  const state = new URLSearchParams();
  if (category !== tabs[0]) state.set('cat', category.dataset.slug);
  if (model.value) state.set('model', model.value);
  if (resource) state.set('resource', resource);
  if (search) state.set('q', query.value);
  if (mode !== 'likes') state.set('sort', mode);
  if (onlySaved) state.set('saved', '1');
  const hash = state.size ? '#' + state : '';
  $('#language').hash = hash;
  if (location.hash !== hash) {
    try { history.replaceState(null, '', location.pathname + location.search + hash); }
    catch { /* Local files may restrict history updates. */ }
  }
}

function selectTab(tab) {
  category = tab;
  const rail = tab.parentNode;
  rail.scrollLeft += tab.getBoundingClientRect().left - rail.getBoundingClientRect().left
    - (rail.clientWidth - tab.offsetWidth) / 2;
  apply();
}

function reset() {
  model.value = '';
  resource = '';
  query.value = '';
  order.value = 'likes';
  onlySaved = false;
  selectTab(tabs[0]);
}

function showDetail(card) {
  stopPreview();
  if (pairing) {
    pick(card);
    return;
  }
  $('#detail').replaceChildren(card.querySelector('template').content.cloneNode(true));
  dialog.showModal();
  dialog.scrollTop = 0;
}

cards.forEach(card => {
  mark(card);
  const stamp = card.querySelector('time');
  stamp.dataset.posted = stamp.dateTime;
  stamp.dataset.title = stamp.title;
  card.querySelector('.save').onclick = () => {
    const id = card.dataset.time;
    if (saved.has(id)) saved.delete(id);
    else saved.add(id);
    mark(card);
    write('saved', [...saved]);
    $('#count').textContent = saved.size;
    if (onlySaved) {
      apply();
      $('#saved').focus({preventScroll: true});
    }
  };
  card.querySelectorAll('[aria-haspopup="dialog"]').forEach(b => {
    b.onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) return;
      event.preventDefault();
      showDetail(card);
    };
  });
});
// Other open gallery tabs share the same bookmarks, including the other language.
window.addEventListener('storage', event => {
  if (event.key !== 'astra.saved' && event.key !== null) return;
  saved = readBookmarks();
  cards.forEach(mark);
  $('#count').textContent = saved.size;
  if (onlySaved) apply();
});

$('.close').onclick = () => dialog.close();
dialog.onclick = event => { if (event.target === dialog) dialog.close(); };
dialog.onclose = () => {
  $('#detail').replaceChildren();
  dialog.classList.remove('paired');
};
tabs.forEach(tab => { tab.onclick = () => selectTab(tab); });
resources.forEach(button => {
  button.onclick = () => {
    resource = resource === button.dataset.resource ? '' : button.dataset.resource;
    apply();
  };
});
query.oninput = order.onchange = model.onchange = apply;
$('#saved').onclick = () => { onlySaved = !onlySaved; apply(); };
$('#reset').onclick = reset;

function restore(state) {
  query.value = state.get('q') || '';
  order.value = state.get('sort') || 'likes';
  if (!order.value) order.value = 'likes';
  resource = resources.some(b => b.dataset.resource === state.get('resource')) ? state.get('resource') : '';
  model.value = state.get('model') || '';
  if (!model.value) model.value = '';
  onlySaved = state.get('saved') === '1';
  selectTab(tabs.find(tab => tab.dataset.slug === state.get('cat')) || tabs[0]);
}
const previewToggle = $('#preview');
previewToggle.checked = read('hover') === true;
let hoverTimer;
let preview;
function stopPreview() {
  clearTimeout(hoverTimer);
  if (!preview) return;
  preview.pause();
  preview.removeAttribute('src');
  preview.load();
  preview.remove();
  preview = null;
}
previewToggle.onchange = () => {
  stopPreview();
  write('hover', previewToggle.checked);
};
for (const card of cards.filter(c => c.dataset.video)) {
  const zoom = card.querySelector('.zoom');
  zoom.onpointerenter = event => {
    if (!previewToggle.checked || event.pointerType !== 'mouse' || dialog.open ||
        matchMedia('(prefers-reduced-motion: reduce)').matches || navigator.connection?.saveData) return;
    stopPreview();
    hoverTimer = setTimeout(() => {
      const video = document.createElement('video');
      preview = video;
      video.muted = true;
      video.playsInline = true;
      video.setAttribute('aria-hidden', 'true');
      video.onplaying = () => video.classList.add('ready');
      video.onerror = () => { if (preview === video) stopPreview(); };
      zoom.append(video);
      video.src = card.dataset.video;
      video.play().catch(() => { if (preview === video) stopPreview(); });
      hoverTimer = setTimeout(stopPreview, 6000);
    }, 450);
  };
  zoom.onpointerleave = stopPreview;
}
document.addEventListener('visibilitychange', stopPreview);
window.addEventListener('scroll', stopPreview, {passive: true});

let pairing = false;
let firstPick = null;
function setPairing(active) {
  pairing = active;
  firstPick?.classList.remove('picked');
  firstPick = null;
  $('#pair').setAttribute('aria-pressed', active);
  $('#tray').hidden = !active;
  $('#tray span').textContent = t('依次选两件作品并排观看', 'Choose two videos to watch side by side');
}
$('#pair').onclick = () => {
  setPairing(!pairing);
  if (pairing) {
    resource = 'video';
    if (cards.filter(c => !c.hidden && c.dataset.video).length < 2) {
      query.value = '';
      onlySaved = false;
      model.value = '';
      category = tabs[0];
    }
  }
  apply();
};
$('#tray button').onclick = () => setPairing(false);
function pick(card) {
  if (!firstPick) {
    firstPick = card;
    card.classList.add('picked');
    $('#tray span').textContent = t('再选一件，与它对照 · ', 'Choose a second video · ') +
      card.querySelector('.summary').textContent;
    return;
  }
  if (card === firstPick) {
    setPairing(true);
    return;
  }
  const selection = [firstPick, card];
  setPairing(false);
  dialog.classList.add('paired');
  const title = document.createElement('h2');
  title.id = 'detail-title';
  title.textContent = t('视频对照', 'Side by side');
  const play = document.createElement('button');
  play.className = 'primary';
  play.textContent = t('同时播放 · 静音', 'Play both muted');
  const panels = document.createElement('div');
  panels.className = 'panels';
  for (const item of selection) {
    const section = document.createElement('section');
    section.append(item.querySelector('template').content.cloneNode(true));
    const heading = section.querySelector('h2');
    heading.removeAttribute('id');
    section.querySelector('.media').setAttribute('aria-label', heading.textContent);
    panels.append(section);
  }
  play.onclick = () => {
    for (const frame of panels.querySelectorAll('.media')) {
      const video = frame.querySelector('video');
      const button = frame.querySelector('button.play');
      if (video) {
        video.currentTime = 0;
        video.muted = true;
        video.play().catch(() => {});
      } else if (button) startPlayer(button, true);
    }
  };
  $('#detail').replaceChildren(title, play, panels);
  dialog.showModal();
  dialog.scrollTop = 0;
}


window.addEventListener('hashchange', () => restore(new URLSearchParams(location.hash.slice(1))));
restore(new URLSearchParams(location.hash.slice(1)));
