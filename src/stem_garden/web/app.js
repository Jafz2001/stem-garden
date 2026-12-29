// Page state and what is shown. The server is in charge; only what is being viewed and heard lives here.
import { read, send, upload } from './api.js';
import { flower, plant, playSign, svg, waveform } from './drawing.js';
import { bar, button, clock, h, percent } from './html.js';
import { Player } from './player.js';

const $ = (id) => document.getElementById(id);
const SILENCE = -60;  // dB: below this, the track is barely in the song
const OPTIONS = {
  vocals: ['Vocals and instrumental', 'For karaoke, or to lift the vocals.'],
  instruments: ['Every instrument', 'Vocals, drums, bass, guitar, piano and other.'],
  drums: ['The drum kit too', 'Also kick, snare, toms, hi-hat, ride and crash.'],
};
const FURTHER = { vocals: ['instruments', 'Split the instruments'], instruments: ['drums', 'Split the drum kit'] };

const { stages, tracks: CATALOG, sampleRate } = await read(['start']);
const idInAddress = () => decodeURIComponent(location.hash.slice(1)) || null;
let songs = [], toUpload = [], drawn, hideNotice, frame;
let current = idInAddress();
let solo = null;  // the track heard on its own; null = all of them
const opened = new Set(), uploads = new Map();
const player = new Player(sampleRate, { onChange: showTransport, onError: notify });

// Utilities

const isActive = (s) => s.state === 'waiting' || s.state === 'splitting';
const currentSong = () => songs.find((s) => s.id === current);

function notify({ message }) {
  $('notice').textContent = message;
  $('notice').hidden = false;
  clearTimeout(hideNotice);
  hideNotice = setTimeout(() => { $('notice').hidden = true; }, 7000);
}

const attempt = (action) => (...args) => action(...args).catch(notify);

// Which tracks are shown and which are heard

const stagesOf = (s) => stages.slice(0, stages.findIndex((stage) => stage.key === s.depth) + 1);
const isDone = (s, stage) => stage.tracks.every((key) => key in s.tracks);
const kitOpen = (s) => opened.has(s.id);

function fractionOf(s, stage) {
  if (isDone(s, stage)) return 1;
  return s.progress?.stage === stage.key && s.progress.phase === 'splitting' ? s.progress.fraction : 0;
}

/** The tracks a song has or is about to have; `row` tells whether they take one. */
function tracksOf(s) {
  const keys = new Set(isActive(s) ? stagesOf(s).flatMap((stage) => stage.tracks) : Object.keys(s.tracks));
  return Object.keys(CATALOG)
    .filter((key) => keys.has(key) && (CATALOG[key].parent !== 'drums' || kitOpen(s)))
    .map((key) => ({ key, ...CATALOG[key], row: key !== 'instrumental' || !keys.has('drums'), ...s.tracks[key] }));
}

/** The track and, for a drum piece, the drums: hearing the open kit means hearing all its pieces. */
const lineage = ({ key, parent }) => parent === 'drums' ? [key, parent] : [key];
const isHeard = (track) => !solo || lineage(track).includes(solo);

/** The ones that add up to the song without repeating sounds: with the kit open, its pieces instead of the drums. */
const sounding = (s) => tracksOf(s).filter(({ key, row }) => row && key in s.tracks && !(key === 'drums' && kitOpen(s)));

function showWhatIsHeard(s) {
  player.hear(sounding(s).filter(isHeard).map((track) => track.key));
  for (const track of tracksOf(s).filter((t) => t.row)) rowOf(track.key).classList.toggle('muted', !isHeard(track));
  drawPlant();
  showTransport();
}

/** Plays one track, or everything with `null`. If that was already playing, pauses; otherwise keeps the same second. */
function listen(s, key) {
  if (player.playing && solo === key) return player.pause();
  solo = key;
  showWhatIsHeard(s);
  player.play();
}

function toggleKit(s) {
  if (!opened.delete(s.id)) opened.add(s.id);
  if (CATALOG[solo]?.parent === 'drums') solo = 'drums';
  draw();
}

function choose(id) {
  current = id;
  solo = null;
  history.replaceState(null, '', id ? `#${encodeURIComponent(id)}` : ' ');
}

// The song

const rowOf = (key) => document.querySelector(`.track[data-track=${key}]`);

function row(s, { key, name, parent, level, shape }) {
  const ready = shape !== undefined, label = `Hear only ${name.toLowerCase()}`;
  const classes = ['track', parent === 'drums' && 'piece', !ready && 'growing'].filter(Boolean).join(' ');
  const jump = ({ offsetX, currentTarget }) => player.seek(s.duration * offsetX / currentTarget.clientWidth);
  return h('li', { class: classes, data: { track: key } },
    h('button', { type: 'button', class: 'listen', disabled: !ready, title: label, 'aria-label': label, onclick: () => listen(s, key) },
      flower(key, shape ?? s.shape, ready)),
    h('div', { class: 'name' }, h('strong', {}, name), level < SILENCE && h('small', {}, 'Barely in this song'),
      key === 'drums' && s.tracks.kick && button(kitOpen(s) ? 'Close the kit' : 'Open the kit', () => toggleKit(s), 'link')),
    ready ? h('div', { class: 'sound', onclick: jump }, waveform(shape))
      : h('div', { class: 'sound' }, waveform(s.shape, 'backdrop'), waveform(s.shape, 'filled')),
    !ready && h('output', { class: 'amount' }));
}

function status(s) {
  const request = (action, query) => attempt(async () => {
    await send('POST', ['songs', s.id, action], query);
    await refresh();
  });
  if (isActive(s)) {
    return h('section', { class: 'status', 'aria-label': 'Progress' },
      h('p', { id: 'activity', role: 'status' }), button('Cancel', request('cancel')),
      h('div', { class: 'stages' }, stagesOf(s).map((stage) =>
        h('div', { class: 'stage', data: { stage: stage.key } }, h('span', {}, stage.name), h('output'), bar(0, stage.name)))));
  }
  if (s.state !== 'done') {
    return h('section', { class: 'status problem' },
      h('p', {}, s.state === 'error' ? `It did not finish: ${s.error}.` : 'You cancelled it before it finished.'),
      button('Keep splitting', request('resume', { depth: s.depth }), 'primary'));
  }
  const [depth, text] = FURTHER[s.depth] ?? [];
  return depth && h('section', { class: 'status' }, button(text, request('resume', { depth })));
}

const remove = (s) => attempt(async () => {
  if (!confirm(`Delete “${s.name}” and all its tracks from the disk?`)) return;
  player.pause();
  await send('DELETE', ['songs', s.id]);
  choose(null);
  await refresh();
});

const showFolder = (s) => attempt(() => send('POST', ['songs', s.id, 'folder']));

const empty = () => h('section', { class: 'empty' }, h('h2', {}, 'Drop a song here'),
  h('p', {}, 'It grows like a plant: the vocals and instruments branch out of the song, and each one opens its flower when it is ready.'),
  button('Choose a file', () => $('files').click(), 'primary'));

function garden(s) {
  const root = h('button', { type: 'button', id: 'root', disabled: isActive(s), title: 'Hear everything', 'aria-label': 'Hear everything',
    onclick: () => listen(s, null) }, playSign());
  return h('div', { class: 'garden' }, svg('svg', { id: 'plant' }), root,
    h('ol', {}, tracksOf(s).filter((t) => t.row).map((t) => row(s, t))), h('i', { id: 'playhead', hidden: true }));
}

function draw() {
  const s = currentSong();
  drawn = s ? signature(s) : '';
  if (!s) {
    $('song').replaceChildren(empty());
    return showTransport();
  }
  if (isActive(s) && s.depth === 'drums') opened.add(s.id);
  const hasTracks = tracksOf(s).length > 0;
  $('song').replaceChildren(
    h('header', { class: 'title' }, h('h2', {}, s.name), button('Delete', remove(s), 'link'),
      button(s.folder, showFolder(s), 'link folder')),
    status(s) || '', hasTracks ? garden(s) : '');
  observer.disconnect();
  if (hasTracks) observer.observe($('plant'));
  if (solo && !rowOf(solo)) {  // the instrumental gives up its row to the instruments
    player.pause();
    solo = null;
  }
  player.load(s, Object.keys(s.tracks).filter((key) => key !== 'instrumental' || !s.tracks.drums));
  showWhatIsHeard(s);
  if (isActive(s)) showProgress(s);
}

function drawPlant() {
  const s = currentSong(), canvas = $('plant');
  if (!s || !canvas) return;
  const top = canvas.getBoundingClientRect().top;
  const visible = tracksOf(s);
  const isHushed = (track) => {
    const children = visible.filter((t) => t.parent === track.key);
    return children.length ? children.every(isHushed) : !isHeard(track);
  };
  const nodes = visible.map((track) => {
    const { key, parent, row: hasRow, level = -24 } = track;
    const box = hasRow && rowOf(key).querySelector('.listen').getBoundingClientRect();
    return { key, parent, level, hushed: isHushed(track), y: hasRow ? box.top + box.height / 2 - top : null };
  });
  const root = plant(canvas, nodes, (parent) => fractionOf(s, stages.find((stage) => stage.source === parent)));
  $('root').style.top = `${root}px`;
}
const observer = new ResizeObserver(drawPlant);

function activity({ state, progress }) {
  if (state === 'waiting' || !progress) return 'Waiting: it starts when the song being split is done';
  if (progress.phase === 'loading') return `${progress.name}: loading the model`;
  if (progress.phase === 'downloading') return `Downloading the model, first time only: ${percent(progress.fraction)}`;
  return `${percent(progress.total)} of the song${progress.remaining === null ? '' : `, ${clock(progress.remaining)} left`}`;
}

function showProgress(s) {
  $('activity').textContent = activity(s);
  for (const stage of stagesOf(s)) {
    const amount = fractionOf(s, stage), node = document.querySelector(`.stage[data-stage=${stage.key}]`);
    node.querySelector('progress').value = amount;
    node.querySelector('output').textContent = percent(amount);
    for (const track of stage.tracks.map(rowOf).filter((r) => r?.classList.contains('growing'))) {
      track.style.setProperty('--growth', amount);
      track.querySelector('.amount').textContent = percent(amount);
    }
  }
  drawPlant();
}

// Transport

function showTransport() {
  const s = currentSong(), playing = player.playing;
  // While splitting, the finished tracks can be heard, but not the whole song yet.
  const available = Boolean(s && Object.keys(s.tracks).length && (solo || !isActive(s)));
  $('transport').hidden = !available;
  if (!available) return;
  $('play').classList.toggle('playing', playing);
  $('play').setAttribute('aria-label', playing ? 'Pause' : 'Play');
  $('root').classList.toggle('playing', playing && !solo);
  for (const node of document.querySelectorAll('.track')) node.classList.toggle('playing', playing && node.dataset.track === solo);
  $('now-playing').replaceChildren(bouquet(solo ? [[solo, s.tracks[solo]]] : mainTracks(s)),
    h('strong', {}, solo ? `Only ${CATALOG[solo].name.toLowerCase()}` : 'Everything'));
  $('duration').textContent = clock(s.duration);
  $('position').max = s.duration;
  move();
}

function move() {
  const s = currentSong(), playhead = $('playhead');
  if (!s || !playhead) return;
  const second = player.position, sound = document.querySelector('.track .sound');
  $('time').textContent = clock(second);
  $('position').value = second;
  $('play').classList.toggle('loading', player.loading);
  playhead.hidden = !second;
  playhead.style.left = `${sound.offsetLeft + sound.clientWidth * second / s.duration}px`;
  for (const node of document.querySelectorAll('.track:not(.muted)')) {
    node.style.setProperty('--beat', player.playing ? .78 + .42 * beat(s, node.dataset.track) : 1);
  }
  cancelAnimationFrame(frame);
  if (player.playing) frame = requestAnimationFrame(move);
}

/** A flower beats with its track; the open kit's, with the loudest of its pieces. */
const beat = (s, key) => Math.max(...sounding(s).filter((t) => lineage(t).includes(key)).map((t) => player.level(t.key)), 0);

const togglePlay = () => player.playing ? player.pause() : player.play();

// Saved songs

const mainTracks = (s) => Object.entries(s.tracks).filter(([key, { parent, level }]) =>
  !['instrumental', 'bleed'].includes(key) && parent !== 'drums' && level > SILENCE);

const bouquet = (tracks) => h('span', { class: 'bouquet' },
  tracks.map(([key, { shape }]) => h('span', { data: { track: key } }, flower(key, shape))));

function showLibrary() {
  const states = { waiting: 'Waiting', error: 'Did not finish', cancelled: 'Cancelled' };
  $('library').replaceChildren(
    ...[...uploads].map(([name, amount]) => h('div', { class: 'entry' }, h('strong', {}, name),
      h('small', {}, amount < 1 ? `Uploading ${percent(amount)}` : 'Reading the audio'), bar(amount, `Upload of ${name}`))),
    ...songs.map((s) => h('a', { class: 'entry', href: `#${encodeURIComponent(s.id)}`, 'aria-current': s.id === current && 'page' },
      bouquet(mainTracks(s)), h('strong', {}, s.name),
      h('small', {}, s.progress ? `${percent(s.progress.total)}, ${s.progress.name.toLowerCase()}` : states[s.state] ?? clock(s.duration)),
      isActive(s) && bar(s.progress?.total ?? 0, `Progress of ${s.name}`))));
}

// Adding songs

function ask(files) {
  toUpload = [...files];
  if (!toUpload.length) return;
  $('chosen').textContent = toUpload.map((file) => file.name).join(', ');
  $('ask').returnValue = '';
  $('ask').showModal();
}

const split = attempt(async (file, depth) => {
  uploads.set(file.name, 0);
  try {
    const added = await upload(file, depth, (amount) => { uploads.set(file.name, amount); showLibrary(); });
    choose(added.id);
  } finally {
    uploads.delete(file.name);
    await refresh();
  }
});

// Updates

const signature = (s) => JSON.stringify([s.id, s.state, s.depth, Object.keys(s.tracks), kitOpen(s)]);

async function refresh() {
  songs = await read(['songs']);
  if (!currentSong()) choose(songs[0]?.id ?? null);
  showLibrary();
  const s = currentSong();
  if ((s ? signature(s) : '') !== drawn) draw();
  else if (s && isActive(s)) showProgress(s);
}

async function watch() {
  await refresh().catch(notify);
  setTimeout(watch, songs.some(isActive) ? 700 : 3000);
}

$('play').append(playSign());
$('play').onclick = togglePlay;
$('position').oninput = (e) => player.seek(Number(e.target.value));
$('add').onclick = () => $('files').click();
$('files').onchange = (e) => { ask(e.target.files); e.target.value = ''; };
$('depths').append(...stages.map(({ key }) => h('label', {},
  h('input', { type: 'radio', name: 'depth', value: key, checked: key === 'instruments' }),
  h('strong', {}, OPTIONS[key][0]), h('small', {}, OPTIONS[key][1]))));
$('ask').onclose = () => {
  if ($('ask').returnValue !== 'split') return;
  const depth = new FormData($('ask').querySelector('form')).get('depth');
  toUpload.forEach((file) => split(file, depth));
};
addEventListener('hashchange', () => { choose(idInAddress()); showLibrary(); draw(); });
addEventListener('dragover', (e) => { e.preventDefault(); document.body.classList.add('dropping'); });
addEventListener('dragleave', (e) => { if (!e.relatedTarget) document.body.classList.remove('dropping'); });
addEventListener('drop', (e) => { e.preventDefault(); document.body.classList.remove('dropping'); ask(e.dataTransfer.files); });
addEventListener('keydown', (e) => {
  if (e.code !== 'Space' || $('transport').hidden || e.target.closest('button, a, dialog')) return;
  e.preventDefault();
  togglePlay();
});
watch();
