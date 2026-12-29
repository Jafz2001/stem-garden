// Toca todas las pistas a la vez. Las pide por tramos y las programa en el mismo reloj de audio,
// así no se desfasan ni hay que cargar la canción entera en memoria.
import { sonido } from './api.js';

const TRAMO = 5;          // segundos por tramo
const ANTICIPO = 2.5;     // cuánto antes de que termine uno se pide el siguiente
const esperar = (ms) => new Promise((listo) => setTimeout(listo, ms));

export class Reproductor {
  #contexto; #salidas = new Map(); #fuentes = new Set(); #cancion; #frecuencia; #inicio = 0; #marca = 0; #vuelta = 0; #onda = new Float32Array(1024);
  sonando = false;

  constructor(frecuencia, { alCambiar, alFallar }) {
    this.#frecuencia = frecuencia;
    this.alCambiar = alCambiar;
    this.alFallar = alFallar;
  }

  get posicion() {
    if (!this.sonando) return this.#marca;
    return Math.min(this.#cancion.duracion, Math.max(this.#marca, this.#contexto.currentTime - this.#inicio));
  }

  /** `claves` son las pistas que se cargan; lo que se oye lo decide `oir`. */
  cargar(cancion, claves) {
    if (this.#cancion?.id !== cancion.id) { this.pausar(); this.#marca = 0; }
    const sigue = this.sonando;
    if (sigue) this.pausar();
    this.#cancion = cancion;
    this.#contexto ??= new AudioContext({ sampleRate: this.#frecuencia });
    this.#salidas.forEach(({ nodo, medidor }) => { nodo.disconnect(); medidor.disconnect(); });
    this.#salidas = new Map(claves.map((clave) => {
      const nodo = this.#contexto.createGain(), medidor = this.#contexto.createAnalyser();
      medidor.fftSize = 1024;
      nodo.connect(medidor).connect(this.#contexto.destination);
      return [clave, { nodo, medidor }];
    }));
    if (sigue) this.tocar();
  }

  /** Deja sonando solo estas pistas, con un paso suave para que no chasquee. */
  oir(claves) {
    for (const [clave, { nodo }] of this.#salidas) nodo.gain.setTargetAtTime(claves.includes(clave) ? 1 : 0, this.#contexto.currentTime, .015);
  }

  /** Lo fuerte que suena una pista en este instante, de 0 a 1. */
  nivel(clave) {
    const salida = this.#salidas.get(clave);
    if (!salida || !this.sonando) return 0;
    salida.medidor.getFloatTimeDomainData(this.#onda);
    return Math.min(1, 1.6 * (this.#onda.reduce((suma, v) => suma + v * v, 0) / this.#onda.length) ** .25);  // raíz del RMS: se acerca más al oído
  }

  async tocar() {
    if (this.sonando || !this.#salidas.size) return;
    if (this.#marca >= this.#cancion.duracion - .1) this.#marca = 0;
    this.sonando = true;
    this.#inicio = Infinity;  // todavía no suena: la posición se queda en la marca
    this.alCambiar();
    const vuelta = ++this.#vuelta;
    try {
      await this.#contexto.resume();
      await this.#programar(vuelta);
    } catch (error) {
      if (vuelta === this.#vuelta) { this.pausar(); this.alFallar(error); }
    }
  }

  async #programar(vuelta) {
    const cuantos = TRAMO * this.#frecuencia, fin = this.#cancion.duracion;
    for (let segundo = this.#marca; segundo < fin; segundo += TRAMO) {
      const desde = Math.round(segundo * this.#frecuencia);
      const tramos = await Promise.all([...this.#salidas.keys()].map(async (clave) =>
        [clave, new Int16Array(await sonido(['canciones', this.#cancion.id, 'sonido', clave], { desde, cuantos }))]));
      if (vuelta !== this.#vuelta) return;
      const ahora = this.#contexto.currentTime + .05;
      if (this.#inicio + segundo < ahora || this.#inicio === Infinity) this.#inicio = ahora - segundo;
      for (const [clave, muestras] of tramos) if (muestras.length) this.#programarTramo(clave, muestras, this.#inicio + segundo);
      while (this.posicion < segundo + TRAMO - ANTICIPO && this.posicion < fin) {
        await esperar(100);
        if (vuelta !== this.#vuelta) return;
      }
    }
    while (this.posicion < fin) {
      await esperar(50);
      if (vuelta !== this.#vuelta) return;
    }
    this.pausar();
  }

  #programarTramo(clave, muestras, cuando) {
    const buffer = this.#contexto.createBuffer(2, muestras.length / 2, this.#frecuencia);
    for (const canal of [0, 1]) {
      const datos = buffer.getChannelData(canal);
      for (let i = 0; i < datos.length; i++) datos[i] = muestras[2 * i + canal] / 32768;
    }
    const fuente = this.#contexto.createBufferSource();
    fuente.buffer = buffer;
    fuente.connect(this.#salidas.get(clave).nodo);
    fuente.onended = () => this.#fuentes.delete(fuente);
    this.#fuentes.add(fuente);
    fuente.start(cuando);
  }

  pausar() {
    if (!this.sonando) return;
    this.#marca = this.posicion;
    this.sonando = false;
    this.#vuelta++;
    this.#fuentes.forEach((fuente) => fuente.stop());
    this.#fuentes.clear();
    this.alCambiar();
  }

  ir(segundo) {
    const sigue = this.sonando;
    this.pausar();
    this.#marca = Math.min(this.#cancion.duracion, Math.max(0, segundo));
    if (sigue) this.tocar(); else this.alCambiar();
  }
}
