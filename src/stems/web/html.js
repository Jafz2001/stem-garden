// Crear elementos y dar formato.
export function h(etiqueta, atributos = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(atributos)) {
    if (clave.startsWith('on')) nodo.addEventListener(clave.slice(2), valor);
    else if (clave === 'datos') Object.assign(nodo.dataset, valor);
    else if (valor === true) nodo.setAttribute(clave, '');
    else if (valor !== false && valor != null) nodo.setAttribute(clave, valor);
  }
  nodo.append(...hijos.flat().filter(Boolean));
  return nodo;
}

export const boton = (texto, onclick, clase = '') => h('button', { type: 'button', class: clase, onclick }, texto);

export const barra = (avance, nombre) => h('progress', { max: 1, value: avance, 'aria-label': nombre });

export const reloj = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

export const porciento = (f) => `${Math.floor(f * 100)} %`;
