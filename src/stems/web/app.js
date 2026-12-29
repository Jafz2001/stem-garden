// Estado de la página y lo que se ve. El servidor manda; aquí solo vive lo que se está mirando y oyendo.
import { leer, mandar, subir } from './api.js';
import { botonDeSonido, flor, onda, planta, svg } from './dibujo.js';
import { barra, boton, h, porciento, reloj } from './html.js';
import { Reproductor } from './reproductor.js';

const $ = (id) => document.getElementById(id);
const SILENCIO = -60;  // dB: por debajo, la pista casi no suena en la canción
const OPCIONES = {
  voz: ['Voz e instrumental', 'Para karaoke o para sacar la voz.'],
  instrumentos: ['Cada instrumento', 'Voz, batería, bajo, guitarra, piano y otros.'],
  piezas: ['También la batería por piezas', 'Además bombo, caja, toms, hi-hat, ride y crash.'],
};
const AMPLIAR = { voz: ['instrumentos', 'Separar los instrumentos'], instrumentos: ['piezas', 'Separar la batería por piezas'] };

const { etapas, pistas: CATALOGO, frecuencia } = await leer(['inicio']);
const idDeLaDireccion = () => decodeURIComponent(location.hash.slice(1)) || null;
let canciones = [], porSubir = [], dibujada, ocultarAviso, cuadro;
let actual = idDeLaDireccion();
let sola = null;  // la pista que se oye sola; null = todas
const abiertas = new Set(), subidas = new Map();
const reproductor = new Reproductor(frecuencia, { alCambiar: mostrarTransporte, alFallar: avisar });

// Utilidades

const activa = (c) => c.estado === 'espera' || c.estado === 'separando';
const cancionActual = () => canciones.find((c) => c.id === actual);

function avisar({ message }) {
  $('aviso').textContent = message;
  $('aviso').hidden = false;
  clearTimeout(ocultarAviso);
  ocultarAviso = setTimeout(() => { $('aviso').hidden = true; }, 7000);
}

const intentar = (accion) => (...datos) => accion(...datos).catch(avisar);

// Qué pistas se ven y cuáles se oyen

const etapasDe = (c) => etapas.slice(0, etapas.findIndex((e) => e.clave === c.hasta) + 1);
const hecha = (c, etapa) => etapa.pistas.every((p) => p in c.pistas);
const bateriaAbierta = (c) => abiertas.has(c.id);

function fraccion(c, etapa) {
  if (hecha(c, etapa)) return 1;
  return c.avance?.etapa === etapa.clave && c.avance.fase === 'separando' ? c.avance.fraccion : 0;
}

/** Las pistas que tiene la canción o que está por tener, con `fila` si ocupan una. */
function pistasDe(c) {
  const claves = activa(c) ? new Set(etapasDe(c).flatMap((e) => e.pistas)) : new Set(Object.keys(c.pistas));
  return Object.keys(CATALOGO)
    .filter((p) => claves.has(p) && (CATALOGO[p].madre !== 'bateria' || bateriaAbierta(c)))
    .map((clave) => ({ clave, ...CATALOGO[clave], fila: clave !== 'instrumental' || !claves.has('bateria'), ...c.pistas[clave] }));
}

/** La pista y, si es una pieza, la batería: oír la batería abierta es oír todas sus piezas. */
const linaje = ({ clave, madre }) => madre === 'bateria' ? [clave, madre] : [clave];
const seOye = (pista) => !sola || linaje(pista).includes(sola);

/** Las que suman la canción sin repetir sonidos: con la batería abierta van sus piezas en vez de ella. */
const sonoras = (c) => pistasDe(c).filter(({ clave, fila }) => fila && clave in c.pistas && !(clave === 'bateria' && bateriaAbierta(c)));

function mostrarLoQueSeOye(c) {
  reproductor.oir(sonoras(c).filter(seOye).map((p) => p.clave));
  for (const pista of pistasDe(c).filter((p) => p.fila)) filaDe(pista.clave).classList.toggle('muda', !seOye(pista));
  dibujarPlanta();
  mostrarTransporte();
}

/** Toca una pista sola, o todo con `null`. Si ya sonaba eso, pausa; si sonaba otra cosa, sigue en el mismo segundo. */
function escuchar(c, clave) {
  if (reproductor.sonando && sola === clave) return reproductor.pausar();
  sola = clave;
  mostrarLoQueSeOye(c);
  reproductor.tocar();
}

function alternarPiezas(c) {
  if (!abiertas.delete(c.id)) abiertas.add(c.id);
  if (CATALOGO[sola]?.madre === 'bateria') sola = 'bateria';
  dibujar();
}

function elegir(id) {
  actual = id;
  sola = null;
  history.replaceState(null, '', id ? `#${encodeURIComponent(id)}` : ' ');
}

// La canción

const filaDe = (clave) => document.querySelector(`.pista[data-pista=${clave}]`);

function fila(c, { clave, nombre, madre, nivel, forma }) {
  const lista = forma !== undefined, oir = `Oír solo ${nombre}`;
  const clases = ['pista', madre === 'bateria' && 'pieza', !lista && 'creciendo'].filter(Boolean).join(' ');
  const saltar = ({ offsetX, currentTarget }) => reproductor.ir(c.duracion * offsetX / currentTarget.clientWidth);
  return h('li', { class: clases, datos: { pista: clave } },
    h('button', { type: 'button', class: 'escuchar', disabled: !lista, title: oir, 'aria-label': oir, onclick: () => escuchar(c, clave) },
      flor(clave, forma ?? c.forma, lista)),
    h('div', { class: 'nombre' }, h('strong', {}, nombre), nivel < SILENCIO && h('small', {}, 'Casi no suena aquí'),
      clave === 'bateria' && c.pistas.bombo && boton(bateriaAbierta(c) ? 'Juntar piezas' : 'Ver piezas', () => alternarPiezas(c), 'enlace')),
    lista ? h('div', { class: 'sonido', onclick: saltar }, onda(forma))
      : h('div', { class: 'sonido' }, onda(c.forma, 'fondo'), onda(c.forma, 'llena')),
    !lista && h('output', { class: 'cuanto' }));
}

function estado(c) {
  const pedir = (ruta, consulta) => intentar(async () => { await mandar('POST', ['canciones', c.id, ruta], consulta); await actualizar(); });
  if (activa(c)) {
    return h('section', { class: 'estado', 'aria-label': 'Avance' },
      h('p', { id: 'que-pasa', role: 'status' }), boton('Cancelar', pedir('cancelar')),
      h('div', { class: 'etapas' }, etapasDe(c).map((e) =>
        h('div', { class: 'etapa', datos: { etapa: e.clave } }, h('span', {}, e.nombre), h('output'), barra(0, e.nombre)))));
  }
  if (c.estado !== 'lista') {
    return h('section', { class: 'estado problema' },
      h('p', {}, c.estado === 'error' ? `No terminó: ${c.error}.` : 'La cancelaste antes de terminar.'),
      boton('Seguir separando', pedir('seguir', { hasta: c.hasta }), 'principal'));
  }
  const [hasta, texto] = AMPLIAR[c.hasta] ?? [];
  return hasta && h('section', { class: 'estado' }, boton(texto, pedir('seguir', { hasta })));
}

const borrar = (c) => intentar(async () => {
  if (!confirm(`¿Borrar «${c.nombre}» y todas sus pistas del disco?`)) return;
  reproductor.pausar();
  await mandar('DELETE', ['canciones', c.id]);
  elegir(null);
  await actualizar();
});

const abrirCarpeta = (c) => intentar(() => mandar('POST', ['canciones', c.id, 'carpeta']));

const vacia = () => h('section', { class: 'vacia' }, h('h2', {}, 'Suelta una canción aquí'),
  h('p', {}, 'Crece como una planta: de la canción salen la voz y los instrumentos, y cada uno abre su flor cuando está listo.'),
  boton('Elegir archivo', () => $('archivos').click(), 'principal'));

function jardin(c) {
  const raiz = h('button', { type: 'button', id: 'raiz', disabled: activa(c), title: 'Oír todo', 'aria-label': 'Oír todo', onclick: () => escuchar(c, null) },
    botonDeSonido());
  return h('div', { class: 'jardin' }, svg('svg', { id: 'planta' }), raiz,
    h('ol', {}, pistasDe(c).filter((p) => p.fila).map((p) => fila(c, p))), h('i', { id: 'aguja', hidden: true }));
}

function dibujar() {
  const c = cancionActual();
  dibujada = c ? firma(c) : '';
  if (!c) {
    $('cancion').replaceChildren(vacia());
    return mostrarTransporte();
  }
  if (activa(c) && c.hasta === 'piezas') abiertas.add(c.id);
  $('cancion').replaceChildren(
    h('header', { class: 'titulo' }, h('h2', {}, c.nombre), boton('Borrar', borrar(c), 'enlace'), boton(c.carpeta, abrirCarpeta(c), 'enlace carpeta')),
    estado(c) || '', jardin(c));
  observador.disconnect();
  observador.observe($('planta'));
  reproductor.cargar(c, Object.keys(c.pistas).filter((p) => p !== 'instrumental' || !c.pistas.bateria));
  mostrarLoQueSeOye(c);
  if (activa(c)) mostrarAvance(c);
}

function dibujarPlanta() {
  const c = cancionActual(), lienzo = $('planta');
  if (!c || !lienzo) return;
  const arriba = lienzo.getBoundingClientRect().top;
  const visibles = pistasDe(c), callada = (pista) => {
    const hijas = visibles.filter((p) => p.madre === pista.clave);
    return hijas.length ? hijas.every(callada) : !seOye(pista);
  };
  const nodos = visibles.map((pista) => {
    const { clave, madre, fila: visible, nivel = -24 } = pista;
    const caja = visible && filaDe(clave).querySelector('.escuchar').getBoundingClientRect();
    return { clave, madre, nivel, callado: callada(pista), y: visible ? caja.top + caja.height / 2 - arriba : null };
  });
  const raiz = planta(lienzo, nodos, (madre) => fraccion(c, etapas.find((e) => e.entrada === madre)));
  $('raiz').style.top = `${raiz}px`;
}
const observador = new ResizeObserver(dibujarPlanta);

function queHace({ estado, avance }) {
  if (estado === 'espera' || !avance) return 'En espera: parte cuando termine la canción que se está separando';
  if (avance.fase === 'cargando') return `${avance.nombre}: cargando el modelo`;
  if (avance.fase === 'bajando') return `Bajando el modelo, solo la primera vez: ${porciento(avance.fraccion)}`;
  return `${porciento(avance.total)} de la canción${avance.restante === null ? '' : `, quedan ${reloj(avance.restante)}`}`;
}

function mostrarAvance(c) {
  $('que-pasa').textContent = queHace(c);
  for (const etapa of etapasDe(c)) {
    const cuanto = fraccion(c, etapa), nodo = document.querySelector(`.etapa[data-etapa=${etapa.clave}]`);
    nodo.querySelector('progress').value = cuanto;
    nodo.querySelector('output').textContent = porciento(cuanto);
    for (const pista of etapa.pistas.map(filaDe).filter((p) => p?.classList.contains('creciendo'))) {
      pista.style.setProperty('--crecido', cuanto);
      pista.querySelector('.cuanto').textContent = porciento(cuanto);
    }
  }
  dibujarPlanta();
}

// Transporte

function mostrarTransporte() {
  const c = cancionActual(), sonando = reproductor.sonando;
  // Mientras se separa se pueden oír las pistas listas, pero todavía no el total.
  const hay = Boolean(c && Object.keys(c.pistas).length && (sola || !activa(c)));
  $('transporte').hidden = !hay;
  if (!hay) return;
  $('tocar').classList.toggle('sonando', sonando);
  $('tocar').setAttribute('aria-label', sonando ? 'Pausar' : 'Tocar');
  $('raiz').classList.toggle('sonando', sonando && !sola);
  for (const nodo of document.querySelectorAll('.pista')) nodo.classList.toggle('sonando', sonando && nodo.dataset.pista === sola);
  $('que-suena').replaceChildren(ramo(sola ? [[sola, c.pistas[sola]]] : principales(c)), h('strong', {}, sola ? `Solo ${CATALOGO[sola].nombre}` : 'Todo'));
  $('duracion').textContent = reloj(c.duracion);
  $('posicion').max = c.duracion;
  mover();
}

function mover() {
  const c = cancionActual(), aguja = $('aguja');
  if (!c || !aguja) return;
  const segundo = reproductor.posicion, sonido = document.querySelector('.pista .sonido');
  $('tiempo').textContent = reloj(segundo);
  $('posicion').value = segundo;
  aguja.hidden = !segundo;
  aguja.style.left = `${sonido.offsetLeft + sonido.clientWidth * segundo / c.duracion}px`;
  for (const nodo of document.querySelectorAll('.pista:not(.muda)')) {
    nodo.style.setProperty('--latido', reproductor.sonando ? .78 + .42 * latido(c, nodo.dataset.pista) : 1);
  }
  cancelAnimationFrame(cuadro);
  if (reproductor.sonando) cuadro = requestAnimationFrame(mover);
}

/** Una flor late con su pista; la de la batería abierta, con la más fuerte de sus piezas. */
const latido = (c, clave) => Math.max(...sonoras(c).filter((p) => linaje(p).includes(clave)).map((p) => reproductor.nivel(p.clave)), 0);

const alternarSonido = () => reproductor.sonando ? reproductor.pausar() : reproductor.tocar();

// Las canciones guardadas

const principales = (c) => Object.entries(c.pistas).filter(([clave, { madre, nivel }]) =>
  !['instrumental', 'restos'].includes(clave) && madre !== 'bateria' && nivel > SILENCIO);

const ramo = (flores) => h('span', { class: 'ramo' }, flores.map(([clave, { forma }]) => h('span', { datos: { pista: clave } }, flor(clave, forma))));

function mostrarRamos() {
  const estados = { espera: 'En espera', error: 'No terminó', cancelada: 'Cancelada' };
  $('ramos').replaceChildren(
    ...[...subidas].map(([nombre, cuanto]) => h('div', { class: 'entrada' }, h('strong', {}, nombre),
      h('small', {}, cuanto < 1 ? `Subiendo ${porciento(cuanto)}` : 'Leyendo el audio'), barra(cuanto, `Subida de ${nombre}`))),
    ...canciones.map((c) => h('a', { class: 'entrada', href: `#${encodeURIComponent(c.id)}`, 'aria-current': c.id === actual && 'page' },
      ramo(principales(c)), h('strong', {}, c.nombre),
      h('small', {}, c.avance ? `${porciento(c.avance.total)}, ${c.avance.nombre.toLowerCase()}` : estados[c.estado] ?? reloj(c.duracion)),
      activa(c) && barra(c.avance?.total ?? 0, `Avance de ${c.nombre}`))));
}

// Agregar

function preguntar(archivos) {
  porSubir = [...archivos];
  if (!porSubir.length) return;
  $('elegidas').textContent = porSubir.map((a) => a.name).join(', ');
  $('preguntar').returnValue = '';
  $('preguntar').showModal();
}

const separar = intentar(async (archivo, hasta) => {
  subidas.set(archivo.name, 0);
  try {
    const nueva = await subir(archivo, hasta, (cuanto) => { subidas.set(archivo.name, cuanto); mostrarRamos(); });
    elegir(nueva.id);
  } finally {
    subidas.delete(archivo.name);
    await actualizar();
  }
});

// Actualización

const firma = (c) => JSON.stringify([c.id, c.estado, c.hasta, Object.keys(c.pistas), bateriaAbierta(c)]);

async function actualizar() {
  canciones = await leer(['canciones']);
  if (!cancionActual()) elegir(canciones[0]?.id ?? null);
  mostrarRamos();
  const c = cancionActual();
  if ((c ? firma(c) : '') !== dibujada) dibujar();
  else if (c && activa(c)) mostrarAvance(c);
}

async function vigilar() {
  await actualizar().catch(avisar);
  setTimeout(vigilar, canciones.some(activa) ? 700 : 3000);
}

$('tocar').append(botonDeSonido());
$('tocar').onclick = alternarSonido;
$('posicion').oninput = (e) => reproductor.ir(Number(e.target.value));
$('agregar').onclick = () => $('archivos').click();
$('archivos').onchange = (e) => { preguntar(e.target.files); e.target.value = ''; };
$('profundidades').append(...etapas.map(({ clave }) => h('label', {},
  h('input', { type: 'radio', name: 'hasta', value: clave, checked: clave === 'instrumentos' }),
  h('strong', {}, OPCIONES[clave][0]), h('small', {}, OPCIONES[clave][1]))));
$('preguntar').onclose = () => {
  if ($('preguntar').returnValue !== 'separar') return;
  const hasta = new FormData($('preguntar').querySelector('form')).get('hasta');
  porSubir.forEach((archivo) => separar(archivo, hasta));
};
addEventListener('hashchange', () => { elegir(idDeLaDireccion()); mostrarRamos(); dibujar(); });
addEventListener('dragover', (e) => { e.preventDefault(); document.body.classList.add('soltar'); });
addEventListener('dragleave', (e) => { if (!e.relatedTarget) document.body.classList.remove('soltar'); });
addEventListener('drop', (e) => { e.preventDefault(); document.body.classList.remove('soltar'); preguntar(e.dataTransfer.files); });
addEventListener('keydown', (e) => {
  if (e.code !== 'Space' || $('transporte').hidden || e.target.closest('button, a, dialog')) return;
  e.preventDefault();
  alternarSonido();
});
vigilar();
