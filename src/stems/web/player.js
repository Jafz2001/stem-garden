// Plays every track at once. It asks for them in chunks and schedules them on the same audio clock,
// so they never drift and the whole song does not have to fit in memory.
import { sound } from './api.js';

const CHUNK = 5;      // seconds per chunk
const AHEAD = 2.5;    // how long before one ends the next is requested
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export class Player {
  #context; #outputs = new Map(); #sources = new Set(); #song; #sampleRate;
  #start = 0; #mark = 0; #run = 0; #samples = new Float32Array(1024);
  playing = false;

  constructor(sampleRate, { onChange, onError }) {
    this.#sampleRate = sampleRate;
    this.onChange = onChange;
    this.onError = onError;
  }

  get position() {
    if (!this.playing) return this.#mark;
    return Math.min(this.#song.duration, Math.max(this.#mark, this.#context.currentTime - this.#start));
  }

  /** `keys` are the tracks to load; `hear` decides which ones are heard. */
  load(song, keys) {
    if (this.#song?.id !== song.id) { this.pause(); this.#mark = 0; }
    const resume = this.playing;
    if (resume) this.pause();
    this.#song = song;
    this.#context ??= new AudioContext({ sampleRate: this.#sampleRate });
    this.#outputs.forEach(({ node, meter }) => { node.disconnect(); meter.disconnect(); });
    this.#outputs = new Map(keys.map((key) => {
      const node = this.#context.createGain(), meter = this.#context.createAnalyser();
      meter.fftSize = 1024;
      node.connect(meter).connect(this.#context.destination);
      return [key, { node, meter }];
    }));
    if (resume) this.play();
  }

  /** Leaves only these tracks sounding, with a soft step so that it does not click. */
  hear(keys) {
    for (const [key, { node }] of this.#outputs) {
      node.gain.setTargetAtTime(keys.includes(key) ? 1 : 0, this.#context.currentTime, .015);
    }
  }

  /** How loud a track is right now, 0 to 1. */
  level(key) {
    const output = this.#outputs.get(key);
    if (!output || !this.playing) return 0;
    output.meter.getFloatTimeDomainData(this.#samples);
    const power = this.#samples.reduce((sum, v) => sum + v * v, 0) / this.#samples.length;
    return Math.min(1, 1.6 * power ** .25);  // square root of the RMS: closer to how the ear judges it
  }

  async play() {
    if (this.playing || !this.#outputs.size) return;
    if (this.#mark >= this.#song.duration - .1) this.#mark = 0;
    this.playing = true;
    this.#start = Infinity;  // nothing sounds yet: the position stays at the mark
    this.onChange();
    const run = ++this.#run;
    try {
      await this.#context.resume();
      await this.#schedule(run);
    } catch (error) {
      if (run === this.#run) { this.pause(); this.onError(error); }
    }
  }

  async #schedule(run) {
    const count = CHUNK * this.#sampleRate, end = this.#song.duration;
    for (let second = this.#mark; second < end; second += CHUNK) {
      const start = Math.round(second * this.#sampleRate);
      const chunks = await Promise.all([...this.#outputs.keys()].map(async (key) =>
        [key, new Int16Array(await sound(['songs', this.#song.id, 'sound', key], { start, count }))]));
      if (run !== this.#run) return;
      const now = this.#context.currentTime + .05;
      if (this.#start + second < now || this.#start === Infinity) this.#start = now - second;
      for (const [key, samples] of chunks) if (samples.length) this.#scheduleChunk(key, samples, this.#start + second);
      while (this.position < second + CHUNK - AHEAD && this.position < end) {
        await wait(100);
        if (run !== this.#run) return;
      }
    }
    while (this.position < end) {
      await wait(50);
      if (run !== this.#run) return;
    }
    this.pause();
  }

  #scheduleChunk(key, samples, when) {
    const buffer = this.#context.createBuffer(2, samples.length / 2, this.#sampleRate);
    for (const channel of [0, 1]) {
      const data = buffer.getChannelData(channel);
      for (let i = 0; i < data.length; i++) data[i] = samples[2 * i + channel] / 32768;
    }
    const source = this.#context.createBufferSource();
    source.buffer = buffer;
    source.connect(this.#outputs.get(key).node);
    source.onended = () => this.#sources.delete(source);
    this.#sources.add(source);
    source.start(when);
  }

  pause() {
    if (!this.playing) return;
    this.#mark = this.position;
    this.playing = false;
    this.#run++;
    this.#sources.forEach((source) => source.stop());
    this.#sources.clear();
    this.onChange();
  }

  seek(second) {
    const resume = this.playing;
    this.pause();
    this.#mark = Math.min(this.#song.duration, Math.max(0, second));
    if (resume) this.play(); else this.onChange();
  }
}
