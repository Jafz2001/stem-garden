// Page state and what is shown. The server is in charge; only what is being viewed and heard lives here.
import { read, send, upload } from './api.js';
import { flower, plant, playSign, svg, waveform } from './drawing.js';
import { bar, button, clock, h, percent } from './html.js';
import { Player } from './player.js';

const $ = (id) => document.getElementById(id);
const SILENCE = -60;  // dB: below this, the track is barely in the song
const OPTIONS = {  // what each part offers: when adding a song, and later on a finished one
  vocals: ['Vocals and instrumental', 'Split the vocals'],
  backing: ['Lead and backing vocals', 'Split lead and backing vocals'],
  choir: ['Voices of the choir', 'Split the choir'],
  instruments: ['Instruments', 'Split the instruments'],
  guitars: ['Guitars', 'Split the guitars'],
  sounds: ['Strings, synth, organ, wind', 'Split the other sounds'],
  drums: ['Drum kit', 'Split the drum kit'],
  percussion: ['Congas, tambourine, bells', 'Split the percussion'],
};
const INSIDE = {  // what each track opens into
  vocals: 'the voices', backing: 'the choir', drums: 'the kit', percussion: 'the percussion', guitar: 'the guitars', other: 'the sounds',
};
const THROUGH = ['instrumental', 'rhythm', 'cymbals', 'unbowed'];  // they give up their row to the tracks that come out of them
const IN_BLOOM = 'c4e8d0f4b8dcf0c8e4bcecd4f8c0e0d8';  // the shape of a flower that has no song yet

const { stages, tracks: CATALOG, sampleRate } = await read(['start']);
const idInAddress = () => decodeURIComponent(location.hash.slice(1)) || null;
const parts = Object.keys(OPTIONS).map((key) => {
  const own = stages.filter((stage) => stage.part === key);
  return { key, source: own[0].source, tracks: Object.keys(CATALOG).filter((track) => own.some((stage) => stage.tracks.includes(track))) };
});
let songs = [], toUpload = [], drawn, growing, hideNotice, frame;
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

const stagesOf = (s) => stages.filter(({ part, best }) => s.parts.includes(part) && (best ?? s.best) === s.best);
const isDone = (s, { tracks }) => tracks.every((key) => key in s.tracks);
const place = (s, key) => `${key} ${s.id}`;  // each song remembers what it has open
const isOpen = (s, key) => opened.has(place(s, key));

/** The track whose row opens into this one: for the kick, the drums. */
function holder(key) {
  const { parent } = CATALOG[key];
  return THROUGH.includes(parent) ? holder(parent) : parent;
}
/** The track and the ones that hold it, from the inside out. */
const lineage = (key) => key ? [key, ...lineage(holder(key))] : [];

function fractionOf(s, stage) {
  if (isDone(s, stage)) return 1;
  return s.progress?.stage === stage.key && s.progress.phase === 'splitting' ? s.progress.fraction : 0;
}

/** The tracks a song has or is about to have. */
const expected = (s) => new Set(isActive(s) ? stagesOf(s).flatMap((stage) => stage.tracks) : Object.keys(s.tracks));

const givesUp = (key, keys) => THROUGH.includes(key) && [...keys].some((other) => CATALOG[other].parent === key);

/** The ones in view; `row` tells whether they take one. */
function tracksOf(s) {
  const keys = expected(s);
  return Object.keys(CATALOG)
    .filter((key) => keys.has(key) && lineage(key).slice(1).every((open) => isOpen(s, open)))
    .map((key) => ({ key, ...CATALOG[key], row: !givesUp(key, keys), ...s.tracks[key] }));
}

const isHeard = ({ key }) => !solo || lineage(key).includes(solo);

/** The tracks that come out of this one, if they are all ready. */
function pieces(s, key) {
  const keys = expected(s), all = [...keys].filter((piece) => holder(piece) === key && !givesUp(piece, keys));
  return all.every((piece) => piece in s.tracks) ? all : [];
}

/** What sounds for a track: itself or, if it is open, its pieces. Never both, so that nothing is heard twice. */
function sounding(s, key) {
  const inside = isOpen(s, key) ? pieces(s, key) : [];
  return inside.length ? inside.flatMap((piece) => sounding(s, piece)) : [key];
}
const heard = (s) => solo ? sounding(s, solo)
  : tracksOf(s).filter(({ key, row }) => row && !holder(key) && key in s.tracks).flatMap(({ key }) => sounding(s, key));

function showWhatIsHeard(s) {
  player.hear(heard(s));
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

function togglePieces(s, key) {
  if (!opened.delete(place(s, key))) opened.add(place(s, key));
  if (lineage(solo).includes(key)) solo = key;
  draw();
}

function choose(id) {
  current = id;
  solo = null;
  history.replaceState(null, '', id ? `#${encodeURIComponent(id)}` : ' ');
}

// The song

const rowOf = (key) => document.querySelector(`.track[data-track=${key}]`);

function row(s, { key, name, level, shape }) {
  const ready = shape !== undefined, label = `Hear only ${name.toLowerCase()}`;
  const classes = ['track', holder(key) && 'piece', !ready && 'growing'].filter(Boolean).join(' ');
  const jump = ({ offsetX, currentTarget }) => player.seek(s.duration * offsetX / currentTarget.clientWidth);
  return h('li', { class: classes, data: { track: key } },
    h('button', { type: 'button', class: 'listen', disabled: !ready, title: label, 'aria-label': label, onclick: () => listen(s, key) },
      flower(key, shape ?? s.shape, ready)),
    h('div', { class: 'name' }, h('strong', {}, name), level < SILENCE && h('small', {}, 'Barely in this song'),
      pieces(s, key).length > 0 && button(`${isOpen(s, key) ? 'Close' : 'Open'} ${INSIDE[key]}`, () => togglePieces(s, key), 'link')),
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
      button('Keep splitting', request('resume', { parts: s.parts }), 'primary'));
  }
  const possible = parts.filter((part) => !isDone(s, part) && part.source in s.tracks);
  return possible.length && h('section', { class: 'status further' },
    possible.map(({ key }) => button(OPTIONS[key][1], request('resume', { parts: key }))));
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
  button('Choose a song', () => ask(), 'primary'));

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
  player.load(s, Object.keys(s.tracks).filter((key, _, keys) => !givesUp(key, keys)));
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

/** A flower beats with its track; an open one, with the loudest of its pieces. */
const beat = (s, key) => Math.max(...heard(s).filter((track) => lineage(track).includes(key)).map((track) => player.level(track)), 0);

const togglePlay = () => player.playing ? player.pause() : player.play();

// Saved songs

const mainTracks = (s) => Object.entries(s.tracks).filter(([key, { level }]) =>
  ![...THROUGH, 'bleed'].includes(key) && !holder(key) && level > SILENCE);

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

/** Opens the question, or updates it with the songs just chosen. */
function ask(files = []) {
  toUpload = [...files];
  const names = toUpload.map((file) => file.name).join(', ');
  $('seed').classList.toggle('planted', toUpload.length > 0);
  $('chosen').textContent = names || 'Drop a song here';
  $('hint').textContent = names ? 'Click to choose another' : 'or click to look for it on your computer';
  $('go').disabled = !toUpload.length;
  if ($('ask').open) return;
  $('ask').returnValue = '';
  $('ask').showModal();
}

/** Each part goes with the ones it comes from, and without them it goes too. */
function matchParts({ target }) {
  const box = (key) => $('parts').querySelector(`[value=${key}]`);
  for (const part of target.checked ? parts.toReversed() : parts) {
    const base = parts.find((other) => other.tracks.includes(part.source));
    if (!base) continue;
    if (target.checked && box(part.key).checked) box(base.key).checked = true;
    if (!target.checked && !box(base.key).checked) box(part.key).checked = false;
  }
  showChoice();
}

const boxes = () => [...$('parts').querySelectorAll('input:enabled')];
const allChosen = () => boxes().every((box) => box.checked);

function showChoice() {
  $('all').textContent = allChosen() ? 'Only the vocals' : 'Everything';
}

const bed = ({ key, source, tracks }) => h('label', {},
  h('input', { type: 'checkbox', name: 'parts', value: key, checked: true, disabled: !source }),  // the first is always needed
  h('strong', {}, OPTIONS[key][0]),
  h('span', { class: 'flowers' }, tracks.filter((track) => !['rhythm', 'cymbals', 'unbowed', 'bleed'].includes(track)).map((track) =>
    h('span', { data: { track } }, flower(track, IN_BLOOM), h('small', {}, CATALOG[track].name)))));

const split = attempt(async (file, chosen) => {
  uploads.set(file.name, 0);
  try {
    const added = await upload(file, chosen, (amount) => { uploads.set(file.name, amount); showLibrary(); });
    choose(added.id);
  } finally {
    uploads.delete(file.name);
    await refresh();
  }
});

// Updates

const signature = (s) => JSON.stringify([s.id, s.state, s.parts, Object.keys(s.tracks), s.progress?.stage]);

/** Keeps in view the branch being split. */
function openWhatGrows(s) {
  const stage = stages.find(({ key }) => key === s.progress?.stage), now = place(s, stage?.key);
  if (!stage || growing === now) return;
  growing = now;
  for (const key in INSIDE) opened.delete(place(s, key));
  for (const key of lineage(stage.tracks[0]).slice(1)) opened.add(place(s, key));
}

async function refresh() {
  songs = await read(['songs']);
  if (!currentSong()) choose(songs[0]?.id ?? null);
  showLibrary();
  const s = currentSong();
  if (s && isActive(s)) openWhatGrows(s);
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
$('add').onclick = () => ask();
$('seed').onclick = () => $('files').click();
$('files').onchange = (e) => { ask(e.target.files); e.target.value = ''; };
$('parts').append(...parts.map(bed));
$('quality').append(h('label', {},
  h('input', { type: 'checkbox', id: 'best' }),
  h('strong', {}, 'Best quality'),
  h('small', {}, 'Cleaner vocals, drums and bass. Takes about twice as long.'),
  h('span', { class: 'flowers' }, ['vocals', 'drums', 'bass'].map((track) => h('span', { data: { track } }, flower(track, IN_BLOOM))))));
$('settings').onclick = attempt(async () => {
  const { best, format, output } = await read(['settings']);
  $('best').checked = best;
  $('format').querySelector(`[value=${format}]`).checked = true;
  $('output').value = $('output').defaultValue = output;
  $('moved').hidden = true;
  $('problem').textContent = '';
  $('choices').showModal();
});
$('output').oninput = ({ target }) => { $('moved').hidden = target.value === target.defaultValue; };
$('leave').onclick = () => $('choices').close();
$('choices').onsubmit = async (e) => {
  e.preventDefault();
  try {
    await send('POST', ['settings'], {
      output: $('output').value,
      format: $('format').querySelector(':checked').value,
      ...($('best').checked && { best: true }),
    });
    $('choices').close();
    await refresh();
  } catch ({ message }) {
    $('problem').textContent = message;
  }
};
$('parts').onchange = matchParts;
$('all').onclick = () => {
  const everything = !allChosen();
  boxes().forEach((box) => { box.checked = everything; });
  showChoice();
};
showChoice();
$('ask').onclose = () => {
  if ($('ask').returnValue !== 'split') return;
  const chosen = [...$('parts').querySelectorAll(':checked')].map((box) => box.value);
  toUpload.forEach((file) => split(file, chosen));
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
