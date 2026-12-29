// Conversación con el servidor local.
const CERRADO = 'Stems está cerrado. Ábrelo de nuevo para seguir';

const url = (ruta, consulta = {}) => {
  const texto = new URLSearchParams(consulta).toString();
  return `/api/${ruta.map(encodeURIComponent).join('/')}${texto && '?' + texto}`;
};

async function pedir(ruta, consulta, opciones) {
  const respuesta = await fetch(url(ruta, consulta), opciones).catch(() => { throw new Error(CERRADO); });
  if (respuesta.ok) return respuesta;
  const { error } = await respuesta.json().catch(() => ({ error: `el servidor respondió ${respuesta.status}` }));
  throw new Error(error);
}

export const leer = async (ruta) => (await pedir(ruta)).json();

export const mandar = async (metodo, ruta, consulta) =>
  (await pedir(ruta, consulta, { method: metodo, headers: { 'X-Stems': '1' } })).json();

export const sonido = async (ruta, consulta) => (await pedir(ruta, consulta)).arrayBuffer();

// fetch no informa cuánto va subido; XMLHttpRequest sí.
export const subir = (archivo, hasta, alAvanzar) => new Promise((listo, falla) => {
  const pedido = new XMLHttpRequest();
  pedido.open('POST', url(['canciones'], { nombre: archivo.name, hasta }));
  pedido.setRequestHeader('X-Stems', '1');
  pedido.responseType = 'json';
  pedido.upload.onprogress = (e) => alAvanzar(e.loaded / e.total);
  pedido.onload = () => pedido.status === 200 ? listo(pedido.response) : falla(new Error(pedido.response?.error ?? 'no se pudo subir'));
  pedido.onerror = () => falla(new Error(CERRADO));
  pedido.send(archivo);
});
