// Las formas: flores, ondas y tallos. Una flor es la canción dando la vuelta: cada pétalo mide
// lo fuerte que suena esa pista en ese tramo, partiendo desde arriba.
const PETALOS = { voz: 9, instrumental: 14, bateria: 12, bajo: 6, guitarra: 11, piano: 16, otros: 8, restos: 5,
  bombo: 5, caja: 7, toms: 6, hihat: 13, ride: 10, crash: 9 };

export const svg = (nombre, atributos = {}, hijos = []) => {
  const nodo = document.createElementNS('http://www.w3.org/2000/svg', nombre);
  for (const [clave, valor] of Object.entries(atributos)) nodo.setAttribute(clave, valor);
  nodo.append(...hijos);
  return nodo;
};

const alturas = (forma) => forma.match(/../g).map((par) => parseInt(par, 16) / 255);

/** Con `boton`, el centro muestra tocar o pausar. */
export function flor(clave, forma, boton = false) {
  const cuantos = PETALOS[clave], valores = alturas(forma), ancho = 118 / cuantos;
  const petalos = Array.from({ length: cuantos }, (_, i) => {
    const tramo = valores.slice(Math.floor(i * valores.length / cuantos), Math.floor((i + 1) * valores.length / cuantos));
    const largo = 20 + 28 * tramo.reduce((a, b) => a + b, 0) / tramo.length;
    return svg('path', { d: `M0 0C${-ancho} ${-largo * .45} ${-ancho * .8} ${-largo} 0 ${-largo}S${ancho} ${-largo * .45} 0 0`,
      transform: `rotate(${360 * i / cuantos})` });
  });
  return svg('svg', { class: 'flor', viewBox: '-50 -50 100 100', 'aria-hidden': 'true' },
    [svg('g', { class: 'petalos' }, petalos), svg('circle', { class: 'centro', r: boton ? 15 : 8 }), ...(boton ? [signo()] : [])]);
}

/** Tocar y pausar, uno encima del otro; el estilo muestra el que corresponde. */
function signo(escala = 1) {
  return svg('g', { class: 'signo', transform: `scale(${escala})` },
    [svg('path', { class: 'tocar', d: 'M-4-7L8 0L-4 7Z' }), svg('path', { class: 'pausar', d: 'M-6-6.5h4v13h-4zM2-6.5h4v13h-4z' })]);
}

export function botonDeSonido() {
  return svg('svg', { viewBox: '-24 -24 48 48', 'aria-hidden': 'true' }, [signo(1.35)]);
}

export function onda(forma, clase = '') {
  const barras = alturas(forma).map((v, i) => { const alto = Math.max(1.5, v * 48); return `M${i + .18} ${50 - alto}h.64v${alto * 2}h-.64z`; });
  return svg('svg', { class: `onda ${clase}`, viewBox: `0 0 ${barras.length} 100`, preserveAspectRatio: 'none', 'aria-hidden': 'true' },
    [svg('path', { d: barras.join('') })]);
}

const rama = ([x1, y1], [x2, y2]) => `M${x1} ${y1}C${(x1 + x2) / 2} ${y1} ${(x1 + x2) / 2} ${y2} ${x2} ${y2}`;

// Cada tallo se dibuja dos veces: el camino por crecer y lo que ya creció (--crecido, de 0 a 1).
function tallo(desde, hasta, grosor, crecido, callado = false) {
  const d = rama(desde, hasta);
  const vivo = svg('path', { d, class: `crecido${callado ? ' callado' : ''}`, pathLength: 1, 'stroke-width': grosor });
  vivo.style.setProperty('--crecido', crecido);
  return [svg('path', { d, class: 'camino' }), vivo];
}

const NUDOS = { null: .34, instrumental: .54, bateria: .82 };  // dónde se abre cada bifurcación, de 0 a 1

/** Dibuja la planta y devuelve la altura de la raíz. `nodos` son {clave, madre, y, nivel, callado}, con `y` nula si la
 *  pista no está a la vista; `crecido(madre)` dice de 0 a 1 cuánto han crecido las ramas que salen de `madre`. */
export function planta(lienzo, nodos, crecido) {
  const { width: ancho, height: alto } = lienzo.getBoundingClientRect();
  if (!nodos.length || !ancho) return 0;
  const ramasDe = (clave) => nodos.filter((n) => n.madre === clave);
  const altura = (n) => n.y ?? centro(ramasDe(n.clave));
  const centro = (lista) => lista.reduce((suma, n) => suma + altura(n), 0) / lista.length;
  const grosor = (nivel) => Math.min(11, Math.max(2.5, 13 + nivel / 4));
  const tronco = [ancho * NUDOS.null, centro(ramasDe(null))];
  const partes = tallo([0, tronco[1]], tronco, 13, 1);
  const ramificar = (clave, nudo) => {
    for (const n of ramasDe(clave)) {
      const final = [ancho, n.y], avance = crecido(clave);
      if (!ramasDe(n.clave).length) { partes.push(...tallo(nudo, final, clave === 'bateria' ? 3 : grosor(n.nivel), avance, n.callado)); continue; }
      const siguiente = [ancho * NUDOS[n.clave], altura(n)];
      partes.push(...tallo(nudo, siguiente, 8, avance, n.callado));
      if (n.y !== null) partes.push(...tallo(siguiente, final, grosor(n.nivel), avance, n.callado));
      ramificar(n.clave, siguiente);
    }
  };
  ramificar(null, tronco);
  lienzo.setAttribute('viewBox', `0 0 ${ancho} ${alto}`);
  lienzo.replaceChildren(...partes);
  return tronco[1];
}
