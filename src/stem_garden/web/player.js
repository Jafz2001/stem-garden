// Plays every track at once on a single audio clock, so they never drift. The sound arrives in chunks, well ahead of time;
// if what is being heard has not arrived yet, the clock waits for it instead of running on in silence.
import { sound } from './api.js';

const CHUNK = 5;         // seconds per chunk
const AHEAD = 20;        // seconds kept ready
const TO_START = 2;      // seconds that must be ready before sounding
const TO_CONTINUE = .2;  // with less than this left, it waits
const DOWNLOADS = 5;     // at once: browsers allow six, and the page needs one

export class Player {
  #context; #song; #sampleRate; #timer;
  #tracks = new Map();  // key -> { gain, meter, chunks }; chunks: index -> AudioBuffer, or a ticket while it downloads
  #heard = []; #wanted = [];  // what sounds, and what was asked for: it takes over once it is ready
  #sources = new Set(); #downloads = 0; #samples = new Float32Array(1024);
  #mark = 0;            // where it stopped, in seconds of the song
  #start = null;        // when second 0 falls on the audio clock; null while nothing sounds
  playing = false;

  constructor(sampleRate, { onChange, onError }) {
    this.#sampleRate = sampleRate;
    this.onChange = onChange;
    this.onError = onError;
  }

  /** It should be playing, but the sound has not arrived yet. */
  get loading() { return this.playing && this.#start === null; }

  get position() {
    if (this.#start === null) return this.#mark;
    return Math.min(this.#song.duration, Math.max(this.#mark, this.#context.currentTime - this.#start));
  }

  /** `keys` are the tracks to have ready; `hear` decides which ones are heard. The ones already there keep sounding. */
  load(song, keys) {
    if (this.#song?.id !== song.id) {
      this.pause();
      this.#mark = 0;
      this.#keep([]);
    }
    this.#song = song;
    this.#context ??= new AudioContext({ sampleRate: this.#sampleRate });
    this.#keep(keys);
    for (const key of keys) if (!this.#tracks.has(key)) this.#tracks.set(key, this.#newTrack());
  }

  #keep(keys) {
    for (const [key, { gain, meter }] of this.#tracks) {
      if (keys.includes(key)) continue;
      gain.disconnect();
      meter.disconnect();
      this.#tracks.delete(key);
    }
  }

  #newTrack() {
    const gain = this.#context.createGain(), meter = this.#context.createAnalyser();
    gain.gain.value = 0;
    meter.fftSize = this.#samples.length;
    gain.connect(meter).connect(this.#context.destination);
    return { gain, meter, chunks: new Map() };
  }

  /** Leaves only these tracks sounding. What was already sounding goes on until they are ready. */
  hear(keys) {
    this.#wanted = keys;
    this.#tick();
  }

  #switch() {
    this.#heard = this.#wanted;
    for (const [key, { gain }] of this.#tracks) {  // with a soft step, so that it does not click
      gain.gain.setTargetAtTime(this.#heard.includes(key) ? 1 : 0, this.#context.currentTime, .015);
    }
  }

  /** How loud a track is right now, 0 to 1. */
  level(key) {
    const track = this.#tracks.get(key);
    if (!track || this.#start === null) return 0;
    track.meter.getFloatTimeDomainData(this.#samples);
    const power = this.#samples.reduce((sum, v) => sum + v * v, 0) / this.#samples.length;
    return Math.min(1, 1.6 * power ** .25);  // square root of the RMS: closer to how the ear judges it
  }

  play() {
    if (this.playing || !this.#tracks.size) return;
    if (this.#mark >= this.#song.duration - .1) this.#mark = 0;
    this.playing = true;
    this.#context.resume();
    this.#timer = setInterval(() => this.#tick(), 100);
    this.#tick();
    this.onChange();
  }

  pause() {
    if (!this.playing) return;
    this.#hold();
    this.playing = false;
    clearInterval(this.#timer);
    this.onChange();
  }

  seek(second) {
    this.#hold();
    this.#mark = Math.min(this.#song.duration, Math.max(0, second));
    this.#tick();
    this.onChange();
  }

  #tick() {
    if (!this.playing) return;
    if (this.position >= this.#song.duration) return this.pause();
    if (this.#heard !== this.#wanted && (this.#start === null || this.#isReady(this.#wanted, TO_CONTINUE))) this.#switch();
    if (this.#start === null) {
      if (this.#isReady(this.#heard, TO_START)) this.#begin();
    } else if (!this.#isReady(this.#heard, TO_CONTINUE)) this.#hold();
    this.#download();
  }

  /** The chunks that cover the next `seconds`, from the current position. */
  #chunksFor(seconds) {
    const first = Math.floor(this.position / CHUNK);
    const last = Math.floor(Math.min(this.position + seconds, this.#song.duration - .001) / CHUNK);
    return Array.from({ length: last - first + 1 }, (_, i) => first + i);
  }

  #isReady(keys, seconds) {
    const chunks = this.#chunksFor(seconds);
    return keys.every((key) => chunks.every((i) => this.#tracks.get(key)?.chunks.get(i) instanceof AudioBuffer));
  }

  #begin() {
    // On an exact sample, so that each chunk joins the next without a gap.
    this.#start = Math.round((this.#context.currentTime + .05 - this.#mark) * this.#sampleRate) / this.#sampleRate;
    for (const track of this.#tracks.values()) {
      for (const [i, chunk] of track.chunks) if (chunk instanceof AudioBuffer) this.#schedule(track, i, chunk);
    }
  }

  #hold() {
    this.#mark = this.position;
    this.#start = null;
    this.#sources.forEach((source) => source.stop());
    this.#sources.clear();
  }

  #schedule(track, i, buffer) {
    const offset = Math.max(0, this.position - i * CHUNK);
    if (offset >= buffer.duration) return;
    const source = this.#context.createBufferSource();
    source.buffer = buffer;
    source.connect(track.gain);
    source.onended = () => this.#sources.delete(source);
    this.#sources.add(source);
    source.start(this.#start + i * CHUNK + offset, offset);
  }

  /** Asks for the nearest missing chunks and forgets the ones left behind. What was asked for goes one chunk ahead of the rest. */
  #download() {
    const chunks = this.#chunksFor(AHEAD), missing = [];
    for (const [key, track] of this.#tracks) {
      for (const i of track.chunks.keys()) if (!chunks.includes(i)) track.chunks.delete(i);
      for (const i of chunks) if (!track.chunks.has(i)) missing.push({ key, track, i, turn: this.#wanted.includes(key) ? i : i + 1 });
    }
    missing.sort((a, b) => a.turn - b.turn);
    missing.slice(0, DOWNLOADS - this.#downloads).forEach((chunk) => this.#fetch(chunk));
  }

  async #fetch({ key, track, i }) {
    const ticket = {}, count = CHUNK * this.#sampleRate;
    track.chunks.set(i, ticket);
    this.#downloads++;
    try {
      const buffer = await this.#context.decodeAudioData(
        await sound(['songs', this.#song.id, 'sound', key], { start: i * count, count }));
      if (track.chunks.get(i) !== ticket) return;  // no longer needed
      track.chunks.set(i, buffer);
      if (this.#start !== null) this.#schedule(track, i, buffer);
    } catch (error) {
      if (track.chunks.get(i) !== ticket) return;
      track.chunks.delete(i);
      this.pause();
      this.onError(error);
    } finally {
      this.#downloads--;
      this.#tick();
    }
  }
}
